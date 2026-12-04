"""
Who a company names as its customers, on its own website.

``openleads customers-of competitor.com`` reads the homepage, and the customers page it
links to, for the companies it shows off: logo walls ("Trusted by ..."), case studies
(``/customers/acme``) and testimonials ("Mario P. - Mario's AC & Heating").

Every name says where it was found. A name gets a website only when the case study
links to it, the logo links to it, or that website's own title says the name; nothing
is guessed. Investor, press and integration logos are left out: a strip that follows
"Backed by", "As seen in" or "Integrates with" isn't a list of customers.
"""
from __future__ import annotations

import html as ihtml
import re
from dataclasses import asdict, dataclass, field

from openleads.customers import brand, clean_domain, visible_lines

LIST_PREFIX = "Named by "
MAX_NAMES = 60
MAX_STORIES = 24            # case-study pages read for a name's website
MAX_TITLE_CHECKS = 20       # "<name>.com" homepages checked for the name in the title
FETCH_WAIT = 20             # seconds the case-study pages, and then the title checks, get
MIN_RUN = 5                 # logos in a row, with no text between, that make a logo wall
MIN_CUED_RUN = 2            # ... or fewer, when a "Trusted by" line comes just before


@dataclass
class Named:
    name: str
    domain: str = ""
    found: str = ""          # "case study" | "logo" | "testimonial"
    source: str = ""         # the page it was found on (the case study for case studies)
    context: str = ""        # the line above a logo wall, e.g. "Trusted by 30,000+ brands"
    domain_from: str = ""    # "case study link" | "logo link" | "its own site's title"

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass
class NamedResult:
    site: str
    names: list = field(default_factory=list)
    pages: list = field(default_factory=list)
    error: str = ""

    def to_dict(self) -> dict:
        return {"site": self.site, "names": [n.to_dict() for n in self.names],
                "pages": self.pages, "error": self.error}


# --- names ------------------------------------------------------------------------------ #

_DROP_RE = re.compile(r"<(script|style|noscript|template)\b[^>]*>.*?</\1\s*>", re.I | re.S)
_SVG_RE = re.compile(r"<svg\b([^>]*)>(.*?)</svg\s*>", re.I | re.S)
_SVG_TITLE_RE = re.compile(r"<title[^>]*>([^<]{1,80})</title>", re.I)
_EVENT_RE = re.compile(
    r"<a\b(?P<a>[^>]*)>|</a\s*>|<img\b(?P<img>[^>]*)>|<svg\b(?P<svg>[^>]*)>|"
    r"<[a-z][\w-]*\b(?P<role>[^>]*\brole\s*=\s*[\"']img[\"'][^>]*)>|(?<=>)(?P<text>[^<]+)", re.I)
_ATTR = r"""\b{}\s*=\s*(?:"([^"]*)"|'([^']*)')"""
_CUE_RE = re.compile(
    r"\b(?:trusted|used|loved|relied on|chosen)\s+by\b|\bpowering\b|"
    r"\bteams at\b|\b(?:companies|brands|businesses|teams|customers)\s+(?:like|such as|include)\b|"
    r"\bour customers\b|\bcustomers include\b|\bjoin\s+(?:over\s+)?[\d,.]+\s*[km+]*|"
    r"\b[\d,.]+\s*[km]?\+?\s+(?:companies|teams|businesses|brands|customers|organi[sz]ations)\b",
    re.I)
_NOT_CUSTOMERS_RE = re.compile(
    r"\b(?:backed by|investors?|funded by|as seen (?:in|on)|featured (?:in|on)|in the press|"
    r"press|integrat\w*|works with|connects? (?:to|with)|partners?|certified|awards?|"
    r"compliance|security|available on|download)\b", re.I)
_JUNK_RE = re.compile(
    r"\b(?:image|icon|photo|picture|background|headshot|avatar|portrait|screenshot|interface|"
    r"features?|decorative|hero|play|video|banner|illustration|graphic|arrow|close|menu|"
    r"button|rating|stars?|award|badge|app store|google play|capterra|g2|software advice|"
    r"trustpilot|gartner|forrester|shortlist|front runner|easiest|winter|spring|summer|fall|"
    r"open|navigation|search|previous|next|chevron|placeholder|thumbnail|default|"
    r"partner|testimonial|quote|case study)\b|"
    r"\.(?:png|jpe?g|svg|webp|gif|avif)\b|\b(?:19|20)\d\d\b", re.I)
_LOGO_WORD_RE = re.compile(r"\s*(?:[-|:]\s*)?\b(?:company\s+|customer\s+|brand\s+)?logo(?:type)?\b\s*$",
                           re.I)
_TESTIMONIAL_RE = re.compile(
    r"^[A-Z][\w'’.-]*(?:\s+[A-Z][\w'’.-]*){0,2}\s+[—–-]\s+(.{3,60})$")
_STORY_RE = re.compile(
    r"^/(?:[a-z]{2}(?:-[a-z]{2})?/)?(?:customers?|case-stud(?:y|ies)|customer-stor(?:y|ies)|"
    r"success-stor(?:y|ies)|stories|clients?)/([a-z0-9][a-z0-9-]{1,60})/?$", re.I)
_INDEX_RE = re.compile(
    r"^/(?:[a-z]{2}(?:-[a-z]{2})?/)?(?:customers?|case-stud(?:y|ies)|customer-stor(?:y|ies)|"
    r"success-stor(?:y|ies)|clients?)/?$", re.I)
_NOT_SLUG = {"page", "category", "categories", "tag", "tags", "industry", "industries", "all",
             "search", "feed", "rss", "login", "signin", "support", "help", "contact",
             "stories", "customers", "case-studies", "featured", "latest", "enterprise",
             "startups", "small-business", "smb", "mid-market", "resources", "reviews",
             # industry filters on a customers page, not customers
             "saas", "ai", "fintech", "consumer", "hardware", "healthcare", "health",
             "education", "edtech", "ecommerce", "e-commerce", "retail", "finance",
             "financial-services", "media", "gaming", "government", "public-sector",
             "nonprofit", "nonprofits", "travel", "b2b", "b2c", "startup", "agency",
             "agencies", "marketplace", "marketplaces", "logistics", "manufacturing",
             "real-estate", "insurance", "security", "devtools", "developer-tools", "crypto",
             "web3", "legal", "hospitality", "telecom", "energy", "automotive",
             "construction", "food", "fitness", "beauty", "wellness", "technology", "tech",
             "software", "banking", "fintech-and-banking", "healthtech", "proptech"}
_HREF_RE = re.compile(r"""<a\b[^>]*?href\s*=\s*["']([^"'#?]+)""", re.I)


def _attr(tag: str, name: str) -> str:
    m = re.search(_ATTR.format(name), tag or "", re.I)
    return ihtml.unescape((m.group(1) if m.group(1) is not None else m.group(2)) if m else "").strip()


def _key(text: str) -> str:
    return re.sub(r"[^a-z0-9]", "", (text or "").lower())


def clean_name(label: str, own: str = "") -> str:
    """A logo's alt text or label as a company name, or "" when it isn't one (pure)."""
    name = " ".join(ihtml.unescape(label or "").split())
    name = _LOGO_WORD_RE.sub("", name).strip(" -|:,.")
    if not (2 <= len(name) <= 40) or len(name.split()) > 5:
        return ""
    if not re.match(r"[A-Za-z0-9]", name) or not re.search(r"[A-Za-z]", name):
        return ""
    if _JUNK_RE.search(name) or (own and _key(name) in {_key(own), _key(own.split(".")[0])}):
        return ""
    return name


def _flatten_svgs(page: str) -> str:
    """Each ``<svg>`` as an empty tag that keeps its label or ``<title>``."""
    def one(m):
        attrs, inner = m.group(1), m.group(2)
        if not re.search(r"\baria-label\s*=", attrs, re.I):
            t = _SVG_TITLE_RE.search(inner)
            if t:
                attrs += f' aria-label="{ihtml.escape(t.group(1).strip(), quote=True)}"'
        return f"<svg{attrs}>"
    return _SVG_RE.sub(one, page)


def logo_names(page: str, own: str = "") -> list:
    """``[(name, context, href)]`` from logo walls on one page (pure).

    A wall is a row of labeled logos with no text between them: five or more, or two or
    more right after a "Trusted by" style line. A row after "Backed by", "As seen in" or
    "Integrates with" is skipped."""
    body = _flatten_svgs(_DROP_RE.sub(" ", page or ""))
    out, run, recent, link = [], [], [], ""

    def close():
        if not run:
            return
        # The nearest line that says what the row is decides: "Trusted by" further up
        # doesn't make a row after "Backed by" customers.
        context = ""
        for text in reversed(recent[-3:]):
            if _NOT_CUSTOMERS_RE.search(text):
                return
            if _CUE_RE.search(text):
                context = text
                break
        if len(run) >= MIN_RUN or (context and len(run) >= MIN_CUED_RUN):
            out.extend((n, context[:120], h) for n, h in run)

    for m in _EVENT_RE.finditer(body):
        if m.group("text") is not None:
            text = " ".join(ihtml.unescape(m.group("text")).split())
            if len(text) > 2:
                close()
                run = []
                recent = (recent + [text])[-6:]
            continue
        tag = m.group(0)
        if tag.lower().startswith("</a"):
            link = ""
            continue
        if m.group("a") is not None:
            link = _attr(m.group("a"), "href")
            continue
        attrs = m.group("img") or m.group("svg") or m.group("role") or ""
        label = _attr(attrs, "alt") if m.group("img") is not None else _attr(attrs, "aria-label")
        name = clean_name(label, own)
        if name and _key(name) not in {_key(n) for n, _ in run}:
            run.append((name, link))
    close()
    seen, uniq = set(), []
    for name, context, href in out:
        if _key(name) not in seen:
            seen.add(_key(name))
            uniq.append((name, context, href))
    return uniq


def testimonial_names(page: str, own: str = "") -> list:
    """Companies from testimonial photos labeled "Mario P. - Mario's AC & Heating" (pure)."""
    out = []
    for alt in re.findall(r"""<img\b[^>]*?\balt\s*=\s*["']([^"']{6,120})["']""", page or "", re.I):
        m = _TESTIMONIAL_RE.match(" ".join(ihtml.unescape(alt).split()))
        if m:
            name = clean_name(m.group(1), own)
            if name and name not in out:
                out.append(name)
    return out


def _path(url: str, domain: str) -> str:
    """The same-site path of a link, or "" for another site (pure)."""
    url = url.strip()
    if url.startswith("//"):
        url = "https:" + url
    if url.startswith("/"):
        return url
    if url.lower().startswith(("http://", "https://")) and clean_domain(url) == domain:
        rest = url.split("://", 1)[1]
        return "/" + rest.split("/", 1)[1] if "/" in rest else "/"
    return ""


def story_links(page: str, domain: str) -> list:
    """``[(url, slug)]`` for case studies the page links to (pure)."""
    out = []
    for href in _HREF_RE.findall(page or ""):
        path = _path(href, domain)
        m = _STORY_RE.match(path) if path else None
        if not m:
            continue
        slug = m.group(1).lower()
        if slug in _NOT_SLUG or slug.isdigit() or slug.count("-") > 3:
            continue
        url = f"https://{domain}{path.rstrip('/')}"
        if url not in (u for u, _ in out):
            out.append((url, slug))
    return out


def index_page(page: str, domain: str) -> str:
    """The site's customers page, if the homepage links to one (pure)."""
    for href in _HREF_RE.findall(page or ""):
        path = _path(href, domain)
        if path and _INDEX_RE.match(path):
            return f"https://{domain}{path.rstrip('/')}"
    return ""


def name_in_text(slug: str, lines: list) -> str:
    """The way a page writes a slug: "researchgate" -> "ResearchGate" (pure)."""
    want = _key(slug)
    counts: dict = {}
    for line in lines:
        words = re.findall(r"[A-Za-z0-9][\w&.'’-]*", line)
        for i in range(len(words)):
            for n in (1, 2, 3):
                if i + n > len(words):
                    break
                phrase = " ".join(words[i:i + n]).strip(".'’")
                if _key(phrase) == want:
                    counts[phrase] = counts.get(phrase, 0) + 1
    if not counts:
        return ""
    # "ResearchGate" over "researchgate" (a URL in the text), then the commonest.
    return max(counts, key=lambda p: (p != p.lower(), counts[p], sum(c.isupper() for c in p)))


def linked_domain(name: str, page: str, own: str) -> str:
    """A link on the page to the named company's own site (pure)."""
    want = _key(name)
    if len(want) < 3:
        return ""
    for href in _HREF_RE.findall(page or ""):
        if not href.lower().startswith(("http://", "https://", "//")):
            continue
        d = clean_domain(href)
        if not d or d == own or d.endswith("." + own):
            continue
        stem = _key(d.split(".")[0])
        if stem and (stem == want or (len(stem) >= 4 and (want.startswith(stem) or stem.startswith(want)))):
            return d
    return ""


_WORDS: set | None = None


def _dictionary() -> set:
    """The system word list, when there is one (macOS and most Linux have it)."""
    global _WORDS
    if _WORDS is None:
        try:
            with open("/usr/share/dict/words", encoding="utf-8", errors="ignore") as f:
                _WORDS = {w.strip().lower() for w in f if w.strip()}
        except OSError:
            _WORDS = set()
    return _WORDS


def distinctive(name: str, words: set | None = None) -> bool:
    """A name that ``<name>.com`` can be checked for: two or three words, or one long
    word that isn't in the dictionary. "Oscar", "Boom" or "October" alone could be
    anyone's site (pure when ``words`` is given)."""
    parts = name.split()
    if 2 <= len(parts) <= 3:
        return True
    if len(parts) != 1 or len(_key(name)) < 5:
        return False
    words = _dictionary() if words is None else words
    return name.lower() not in words if words else len(_key(name)) >= 9


def title_says(name: str, page: str) -> bool:
    """Whether a homepage's ``<title>`` starts with the name or has it as one of its
    parts ("Eyelash Extensions | The Lash Lounge") (pure)."""
    m = re.search(r"<title[^>]*>(.*?)</title>", page or "", re.I | re.S)
    if not m:
        return False
    title, want = ihtml.unescape(m.group(1)), _key(name)
    return _key(title).startswith(want) or any(
        _key(part) == want for part in re.split(r"\s[|\-\u2013\u2014:\u00b7\\/]\s", title))


def slug_name(slug: str) -> str:
    """"retention-com" -> "Retention.com", "dental-intelligence" -> "Dental Intelligence"."""
    words = slug.split("-")
    tld = words.pop() if len(words) > 1 and words[-1] in {"com", "io", "ai", "co", "app"} else ""
    name = " ".join(w.capitalize() for w in words)
    return f"{name}.{tld}" if tld else name


# --- reading a site ----------------------------------------------------------------------- #

def _fetch(cache, timeout):
    from openleads._http import get_text

    def fetch(url):
        return get_text(url, timeout=timeout, cache=cache, ttl_ns="dataset", retries=0)
    return fetch


def _fetch_all(fetch, urls: list, wait: float = FETCH_WAIT) -> list:
    """Fetch at once, waiting ``wait`` seconds in all: a site whose DNS hangs comes
    back as "" instead of holding up the rest."""
    from concurrent.futures import wait as wait_for

    from openleads._concurrency import Pool, submit
    if not urls:
        return []
    pool = Pool(8, name="openleads-named")
    futs = [submit(pool, fetch, u) for u in urls]
    wait_for(futs, timeout=wait)
    pool.shutdown(wait=False)
    out = []
    for f in futs:
        try:
            out.append((f.result(timeout=0) or "") if f.done() else "")
        except Exception:  # noqa: BLE001 - a page that failed is a page not read
            out.append("")
    return out


def read(domain: str, cache=None, timeout: int = 10, fetch=None, check_titles: bool = True) -> NamedResult:
    """The customers ``domain`` names on its homepage and customers page."""
    fetch = fetch or _fetch(cache, timeout)
    domain = clean_domain(domain)
    res = NamedResult(domain)
    if not domain or "." not in domain:
        res.error = "that doesn't look like a website"
        return res
    home, home_url = "", ""
    for url in (f"https://{domain}", f"https://www.{domain}"):
        home = fetch(url) or ""
        if home:
            home_url = url
            break
    if not home:
        res.error = f"couldn't read https://{domain}"
        return res
    from openleads.insights.company import parse_profile
    own = brand(parse_profile(home, domain).get("name") or "", domain) or domain
    pages = {home_url: home}
    index = index_page(home, domain)
    if index:
        page = fetch(index) or ""
        if page:
            pages[index] = page
    res.pages = list(pages)

    names: dict = {}

    def add(n: Named):
        k = _key(n.name)
        if not k or k in {_key(own), _key(domain.split(".")[0])}:
            return
        if k in names:                    # a logo that also has a case study: keep both
            e = names[k]
            if n.found == "case study" and e.found != "case study":
                e.found, e.source = "case study", n.source
            if n.domain and not e.domain:
                e.domain, e.domain_from = n.domain, n.domain_from
        elif len(names) < MAX_NAMES:
            names[k] = n

    for url, page in pages.items():
        for name, context, href in logo_names(page, own):
            d = ""
            if href.lower().startswith(("http://", "https://", "//")):
                d = linked_domain(name, f'<a href="{href}">', domain)
            add(Named(name, d, "logo", url, context, "logo link" if d else ""))
        for name in testimonial_names(page, own):
            add(Named(name, "", "testimonial", url))

    stories = []
    for url, page in pages.items():
        for s_url, slug in story_links(page, domain):
            if s_url not in (u for u, _ in stories):
                stories.append((s_url, slug))
    story_pages = _fetch_all(fetch, [u for u, _ in stories[:MAX_STORIES]])
    for i, (s_url, slug) in enumerate(stories):
        page = (story_pages[i] or "") if i < len(story_pages) else ""
        lines = visible_lines(page) if page else []
        name = name_in_text(slug, lines) or slug_name(slug)
        d = linked_domain(name, page or "", domain) if page else ""
        add(Named(name, d, "case study", s_url, "", "case study link" if d else ""))
    res.names = list(names.values())
    from openleads.emails.permute import is_probable_domain
    for n in res.names:                   # "Crypto.com", "Frame.io": the name is the site
        as_domain = n.name.lower()
        if not n.domain and "." in as_domain and " " not in as_domain \
                and is_probable_domain(as_domain):
            n.domain, n.domain_from = as_domain, "its name"
    if check_titles:
        todo = [n for n in res.names if not n.domain and distinctive(n.name)][:MAX_TITLE_CHECKS]
        homes = _fetch_all(fetch, [f"https://{_key(n.name)}.com" for n in todo])
        for n, page in zip(todo, homes):
            if page and title_says(n.name, page):
                n.domain, n.domain_from = f"{_key(n.name)}.com", "its own site's title"
    return res


def list_name(domain: str) -> str:
    return LIST_PREFIX + clean_domain(domain)


def save(res: NamedResult, db) -> dict:
    """The named companies that have a website, as companies on a list, each with a note
    saying where it was named."""
    from openleads.workspace import companies, lists, notes
    have = [n for n in res.names if n.domain]
    if not have:
        return {"list": "", "saved": 0, "new": 0}
    new = 0
    for n in have:
        if not companies.get(db, n.domain):
            try:
                companies.create(db, n.domain, n.name)
                new += 1
            except ValueError:
                continue
        where = n.source + (f' (under "{n.context}")' if n.context else "")
        notes.add(db, "company", n.domain, f"Named as a customer by {res.site}: {n.found} at {where}")
    lst = lists.ensure(db, list_name(res.site), "companies")
    lists.add(db, lst["id"], [n.domain for n in have])
    return {"list": lst["name"], "saved": len(have), "new": new}
