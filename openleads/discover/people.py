"""
People discovery — find the humans behind a company domain, for free.

Company sites routinely publish their team on ``/team``, ``/about``, ``/leadership``
and friends. We fetch those pages (concurrently, short timeout, cached) and pull out
``(name, title)`` pairs three ways, most reliable first:

1. **JSON-LD** ``Person`` objects (``@type: Person`` with ``name`` / ``jobTitle``) —
   structured and unambiguous.
2. **Adjacent text** — a person-looking name line followed closely by a title line
   ("Jane Smith" then "Chief Executive Officer").
3. **Inline "Name — Title"** — a single line joining the two with a dash/comma.

The parsing (``extract_people``) is pure so it unit-tests offline; only
``find_people`` touches the network. Discovered people are fed back into the email
waterfall (name + domain → verified address), which is how a bare company domain
turns into real, contactable decision-makers.
"""
from __future__ import annotations

import html as ihtml
import json
import re
from functools import lru_cache
from pathlib import Path

from openleads._concurrency import BudgetExhausted, ordered_map
from openleads._http import get_text

# Pages most likely to list the team. Ordered by yield; fetched concurrently.
TEAM_PATHS = ("/team", "/about", "/about-us", "/leadership", "/our-team",
              "/people", "/company/team", "/company", "/our-people", "/staff",
              "/management", "/founders")

# Title must contain one of these to be accepted as a real role (keeps "Jane Smith
# / New York" from being read as a person+title pair).
ROLE_WORDS = (
    "founder", "co-founder", "cofounder", "ceo", "cto", "coo", "cfo", "cmo", "cpo",
    "president", "owner", "principal", "partner", "director", "manager", "head",
    "chief", "vp", "vice president", "lead", "engineer", "developer", "designer",
    "marketing", "sales", "operations", "product", "growth", "people", "talent",
    "recruit", "account", "success", "strategy", "counsel", "attorney", "lawyer",
    "physician", "doctor", "dentist", "nurse", "consultant", "analyst", "architect",
    "scientist", "officer", "executive", "specialist", "coordinator", "advisor",
)

_NON_PERSON = {
    "team", "about", "our", "the", "company", "contact", "careers", "home", "menu",
    "services", "products", "solutions", "blog", "news", "press", "privacy", "terms",
    "cookie", "login", "sign", "search", "follow", "subscribe", "copyright", "rights",
    "reserved", "all", "view", "read", "more", "learn", "get", "started", "demo",
    "inc", "llc", "ltd", "group", "agency", "studio", "labs", "ventures", "capital",
    # section / service phrases that show up title-cased and look name-shaped
    "web", "copy", "content", "design", "digital", "social", "media", "seo", "ppc",
    "email", "brand", "branding", "creative", "strategy", "work", "case", "studies",
    "portfolio", "pricing", "faq", "support", "marketing", "sales", "development",
    "consulting", "management", "client", "clients", "partners", "partner", "career",
    "join", "us", "we", "your", "free", "book", "call", "quote", "service", "product",
    "solution", "resources", "resource", "events", "event", "webinar", "ebook",
    "newsletter", "testimonials", "reviews", "gallery", "shop", "store", "cart",
}

# Words that show up title-cased in page headings, footers and cards but are never
# part of a human name ("Refund Policy", "Featured Article", "HSBC North America").
_HEADING_WORDS = {
    "policy", "policies", "refund", "refunds", "shipping", "returns", "featured",
    "article", "articles", "post", "posts", "page", "pages", "story", "stories",
    "insights", "guide", "guides", "report", "reports", "update", "updates", "latest",
    "recent", "popular", "trending", "related", "category", "categories", "tag", "tags",
    "north", "south", "east", "central", "america", "american", "americas",
    "europe", "asia", "africa", "global", "international", "national", "worldwide",
    "united", "states", "kingdom", "county", "city", "street", "avenue", "road",
    "suite", "floor", "office", "offices", "location", "locations", "headquarters",
    "hours", "open", "closed", "today", "monday", "tuesday", "wednesday", "thursday",
    "friday", "saturday", "sunday", "january", "february", "march", "april", "may",
    "june", "july", "august", "september", "october", "november", "december",
    "google", "facebook", "instagram", "linkedin", "twitter", "youtube", "tiktok",
    "yelp", "maps", "map", "directions", "phone", "fax", "address", "website",
    "online", "mobile", "app", "apps", "software", "platform", "cloud",
    "data", "analytics", "insurance", "health", "dental", "medical", "care",
    "clinic", "center", "centre", "hospital", "bank", "banking", "financial",
    "finance", "capital", "fund", "funds", "investment", "investments", "holdings",
    "partners", "associates", "corporation", "corp", "co", "company", "companies",
    "services", "service", "solutions", "systems", "technologies", "technology",
    "industries", "foundation", "institute", "university",
    "college", "school", "academy", "program", "programs", "project", "projects",
    "award", "awards", "winner", "best", "top", "new", "next", "previous", "back",
    "home", "welcome", "hello", "thanks", "thank", "you", "meet", "our", "my",
    "peaks", "valley", "beach", "lake", "island",
    "terms", "conditions", "accessibility", "sitemap", "disclaimer", "legal",
    "notice", "cookies", "settings", "preferences", "account", "sign", "log",
    "download", "watch", "listen", "play", "share", "print", "email", "message",
    "inquiry", "request", "schedule", "appointment", "booking", "reservation",
}

# A capitalised word of letters (any script: "Jakubův", "Łukasz", "O'Brien").
_WORD = r"[^\W\d_][^\W\d_'’.-]*(?:['’.-][^\W\d_]+)*\.?"
_NAME_RE = re.compile(rf"{_WORD}(?:\s+{_WORD}){{1,3}}")
# "Jane Smith — CEO" / "Jane Smith, Head of Growth" / "Jane Smith - Founder"
_INLINE_RE = re.compile(
    r"([A-Z][a-zA-Z'’.-]+(?:\s+[A-Z][a-zA-Z'’.-]+){1,3})\s*[—–\-,|:]\s*([A-Za-z][A-Za-z /&]+)")


_HONORIFICS = {"dr", "dr.", "mr", "mr.", "mrs", "mrs.", "ms", "ms.", "prof", "prof."}


@lru_cache(maxsize=1)
def given_names() -> frozenset:
    """Common first names (public-domain SSA data + an international supplement)."""
    path = Path(__file__).with_name("given_names.txt")
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except OSError:
        return frozenset()
    from openleads.emails.permute import ascii_fold
    return frozenset(ascii_fold(ln.strip()) for ln in lines
                     if ln.strip() and not ln.startswith("#"))


def is_given_name(token: str) -> bool:
    """True if ``token`` is a known first name (case-insensitive; "Ji-Hoon" → "ji")."""
    from openleads.emails.permute import ascii_fold
    names = given_names()
    tok = ascii_fold(token).strip(".'’-")
    return tok in names or any(p in names for p in re.split(r"[-’']", tok) if len(p) >= 2)


def looks_like_person_name(text: str, strict: bool = False) -> bool:
    """Heuristic: a 2–4 word capitalized human name, not a nav label or org.

    ``strict`` additionally requires the first name to be a known given name. Use it
    for names scraped from free page text, where headings ("Refund Policy") and org
    names ("HSBC North America") otherwise slip through. Structured sources
    (JSON-LD ``Person``, GitHub, YC) can use the lenient default.
    """
    text = (text or "").strip()
    if not _NAME_RE.fullmatch(text):
        return False
    toks = text.split()
    if not all(t[0].isupper() for t in toks):
        return False
    if toks and toks[0].lower() in _HONORIFICS:
        toks = toks[1:]
    if not (2 <= len(toks) <= 4):
        return False
    low = {t.lower().strip(".'’-") for t in toks}
    if low & (_NON_PERSON | _HEADING_WORDS):
        return False
    if text.isupper():
        return False
    # Acronym tokens (HSBC, IBM, USA) mean an organisation, not a person.
    if any(len(t) >= 2 and t.isupper() and "." not in t for t in toks):
        return False
    if strict and not is_given_name(toks[0]):
        return False
    return True


_ROLE_RE = re.compile(r"\b(?:" + "|".join(re.escape(w) for w in ROLE_WORDS) + r")s?\b", re.I)


_DATEISH_RE = re.compile(r"\b(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\.? \d{1,2}\b"
                         r"|\b\d{4}\b|[•·|]", re.I)


def _is_title(text: str) -> bool:
    """A short line that names a role as a whole word ("Head of Growth", not "Header").

    Sentences ("economic growth ensues when people…"), bylines ("CEO • Apr 29") and
    long blurbs are not titles, even when they contain a role word.
    """
    text = (text or "").strip()
    if not (0 < len(text) <= 60 and len(text.split()) <= 8):
        return False
    first = next((c for c in text if c.isalpha()), "")
    if not first or first.islower():
        return False
    if _DATEISH_RE.search(text) or text.endswith((".", "!", "?", '"', "”")):
        return False
    return bool(_ROLE_RE.search(text))


def _clean_title(text: str) -> str:
    t = re.sub(r"\s+", " ", (text or "").strip(" ,—–-|:\t"))
    return t[:80]


def _from_jsonld(html_text: str) -> list[dict]:
    """Pull Person objects out of any JSON-LD blocks."""
    out: list[dict] = []
    for m in re.finditer(
            r'<script[^>]+type=["\']application/ld\+json["\'][^>]*>(.*?)</script>',
            html_text or "", re.I | re.S):
        raw = m.group(1).strip()
        try:
            data = json.loads(raw)
        except Exception:
            continue
        _walk_jsonld(data, out)
    return out


def _walk_jsonld(node, out: list[dict], depth: int = 0) -> None:
    if depth > 6:
        return
    if isinstance(node, list):
        for n in node:
            _walk_jsonld(n, out, depth + 1)
        return
    if not isinstance(node, dict):
        return
    typ = node.get("@type")
    types = typ if isinstance(typ, list) else [typ]
    if "Person" in types:
        name = (node.get("name") or "").strip()
        title = (node.get("jobTitle") or node.get("description") or "").strip()
        if name and looks_like_person_name(name):
            out.append({"name": name, "title": _clean_title(title) or "Team member"})
    for v in node.values():
        if isinstance(v, (list, dict)):
            _walk_jsonld(v, out, depth + 1)


def _visible_lines(html_text: str) -> list[str]:
    """Strip scripts/styles/tags → a list of non-empty visible text lines."""
    t = re.sub(r"<(script|style)[^>]*>.*?</\1>", " ", html_text or "", flags=re.I | re.S)
    # Turn block-ish tags into line breaks so names/titles separate cleanly.
    t = re.sub(r"<\s*(br|/p|/div|/li|/h[1-6]|/span|/td|/a)\s*>", "\n", t, flags=re.I)
    t = re.sub(r"<[^>]+>", "\n", t)
    t = ihtml.unescape(t)
    lines = [re.sub(r"\s+", " ", ln).strip() for ln in t.split("\n")]
    return [ln for ln in lines if ln]


# Section headings. People listed under an investor or advisor heading belong to other
# companies ("Guillermo Rauch, Vercel Founder" on a startup's /about), so they're
# skipped until a heading brings the page back to its own people.
_OUTSIDE_RE = re.compile(r"\b(?:investors?|backers?|backed by|funded by|supported by|angels?|"
                         r"advis[eo]rs?|advisory board|board of directors|board members?|"
                         r"mentors?|customers|clients|testimonials?)\b", re.I)
_OWN_RE = re.compile(r"\b(?:team|leadership|people|founders?|founding|staff|management|"
                     r"employees|executives?|meet (?:us|the)|who we are|our crew)\b", re.I)


def _outside_flags(lines: list[str]) -> list[bool]:
    """For each line: is it inside an investor/advisor section? A heading is a short
    line (five words at most) with no sentence punctuation, and not the line right
    after a person's name, which is their title ("Infinitus Founder")."""
    out, outside, after_name = [], False, False
    for ln in lines:
        heading = (not after_name and len(ln.split()) <= 5
                   and not re.search(r"[.!?,:;]$|\d", ln))
        after_name = looks_like_person_name(ln, strict=True)
        if heading and _OUTSIDE_RE.search(ln):
            outside = True
        elif heading and _OWN_RE.search(ln):
            outside = False
        out.append(outside)
    return out


def extract_people(html_text: str, limit: int = 40) -> list[dict]:
    """Extract ``[{name, title}]`` from a team/about page (pure / network-free)."""
    people: list[dict] = []
    seen: set[str] = set()

    def add(name: str, title: str, strict: bool = True) -> None:
        name = re.sub(r"\s+", " ", name).strip()
        key = name.lower()
        if not name or key in seen or not looks_like_person_name(name, strict=strict):
            return
        seen.add(key)
        title = _clean_title(title)
        if title.lower() == key or (looks_like_person_name(title, strict=True)
                                    and not _is_title(title)):
            title = ""          # the "title" line was just the name again
        people.append({"name": name, "title": title or "Team member"})

    for p in _from_jsonld(html_text):
        add(p["name"], p["title"], strict=False)   # structured data: trust the type

    lines = _visible_lines(html_text)
    outside = _outside_flags(lines)
    # Inline "Name — Title" on a single line.
    for i, ln in enumerate(lines):
        if outside[i]:
            continue
        for m in _INLINE_RE.finditer(ln):
            if _is_title(m.group(2)):
                add(m.group(1), m.group(2))
    # Adjacent lines: a name line followed within 2 lines by a title line.
    for i, ln in enumerate(lines):
        if not outside[i] and looks_like_person_name(ln, strict=True):
            for j in range(i + 1, min(i + 3, len(lines))):
                if _is_title(lines[j]):
                    add(ln, lines[j])
                    break
    return people[:limit]


def find_people(domain: str, cache=None, timeout: int = 8, limit: int = 25) -> list[dict]:
    """Discover real people (name + title) for a company ``domain`` from its site."""
    if not domain:
        return []

    def fetch(path: str) -> str | None:
        return get_text(f"https://{domain}{path}", timeout=timeout,
                        cache=cache, ttl_ns="dataset")

    found: list[dict] = []
    seen: set[str] = set()
    pages = ordered_map(fetch, TEAM_PATHS, min(6, len(TEAM_PATHS)))
    try:
        for text in pages:
            if not text:
                continue
            for person in extract_people(text):
                key = person["name"].lower()
                if key not in seen:
                    seen.add(key)
                    found.append(person)
            if len(found) >= limit:
                break
    except BudgetExhausted:
        pass                      # out of time: keep the people already found
    finally:
        pages.close()             # cancels the remaining paths; never waits on them
    return found[:limit]
