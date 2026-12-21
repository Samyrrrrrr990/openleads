"""
Start from your website: read what you sell, say who buys it, find them.

``openleads customers acme.com`` reads your homepage (and the pricing, industries or
customers pages it links to), names up to three kinds of buyer, and turns each into a
search OpenLeads already runs well ("dentists in Austin", "AI startup founders").

Every buyer comes with the words on your site that point to it, copied exactly. With
a model connected (:mod:`openleads.ai`) the model reads the site, but an answer whose
quote isn't on the page is dropped, so it can't invent a market you never mentioned.
Without a model the built-in rules read it.

Nothing runs until :func:`find` is called; nothing is sent, ever. :func:`draft`
queues emails for your approval, about the product your site describes.
"""
from __future__ import annotations

import html as ihtml
import re
import time
from dataclasses import asdict, dataclass, field

MAX_AUDIENCES = 3
MAX_TEXT = 12_000           # characters of page text kept for reading
MAX_EXTRA_PAGES = 2         # pricing / industries / customers pages, beyond the homepage
MIN_QUOTE = 12              # a model's quote shorter than this proves nothing
LIST_PREFIX = "Customers for "
LIKE_PREFIX = "Like "


@dataclass
class Audience:
    who: str                         # "dentists"
    search: str                      # "dentists in Austin": what `find` runs
    quote: str                       # the words on your site behind it, verbatim
    local: bool = False              # local businesses: the search needs a place
    needs_place: bool = False        # local, and no place known yet

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass
class Site:
    domain: str
    name: str = ""
    description: str = ""
    title: str = ""
    headings: list = field(default_factory=list)
    lines: list = field(default_factory=list)      # visible text, one block per line
    pages: list = field(default_factory=list)      # URLs read
    city: str = ""                                 # from the site's own address
    industry: str = ""                             # from its schema.org type, if any
    error: str = ""

    @property
    def text(self) -> str:
        return "\n".join([self.title, self.description, *self.headings, *self.lines])


@dataclass
class CustomerPlan:
    domain: str
    name: str = ""
    product: str = ""                # what the site sells, in its own words
    pitch: str = ""                  # what the emails would be about
    audiences: list = field(default_factory=list)
    by: str = "rules"                # "rules" or the model's label
    place: str = ""
    notes: list = field(default_factory=list)
    pages: list = field(default_factory=list)
    error: str = ""
    kind: str = "customers"          # "customers": who buys from it; "lookalike": more like it

    def runnable(self) -> list:
        return [a for a in self.audiences if not a.needs_place]

    def to_dict(self) -> dict:
        out = asdict(self)
        out["audiences"] = [a.to_dict() for a in self.audiences]
        return out


# --- reading the site ------------------------------------------------------------ #
_DROP_RE = re.compile(r"<(script|style|noscript|svg|template|iframe)\b[^>]*>.*?</\1\s*>",
                      re.I | re.S)
_CHROME_RE = re.compile(r"<(nav|footer)\b[^>]*>.*?</\1\s*>", re.I | re.S)
_BLOCK_RE = re.compile(r"</?(?:p|div|section|article|header|main|aside|li|ul|ol|tr|td|th|"
                       r"h[1-6]|br|blockquote|figcaption|dd|dt|button|a)\b[^>]*>", re.I)
_TAG_RE = re.compile(r"<[^>]+>")
_HEAD_RE = re.compile(r"<h([1-3])\b[^>]*>(.*?)</h\1\s*>", re.I | re.S)
_HREF_RE = re.compile(r"""<a\b[^>]*?href\s*=\s*["']([^"'#?]+)""", re.I)
_EXTRA_PAGE_RE = re.compile(r"^/(?:[a-z]{2}(?:-[a-z]{2})?/)?(?:industries|industry|solutions|"
                            r"use-?cases|customers|who-?we-?serve|for-[a-z-]+|pricing|"
                            r"about(?:-us)?)(?:/[\w-]*)?/?$", re.I)
_WS_RE = re.compile(r"[ \t\r\f\v ]+")


def clean_domain(text: str) -> str:
    """``https://www.Acme.com/pricing`` → ``acme.com``."""
    d = (text or "").strip().lower()
    d = re.sub(r"^[a-z][a-z0-9+.-]*://", "", d)
    d = d.split("/", 1)[0].split("?", 1)[0].split("#", 1)[0].split("@")[-1]
    d = d.split(":", 1)[0].strip(".")
    return d[4:] if d.startswith("www.") else d


def _plain(fragment: str) -> str:
    return _WS_RE.sub(" ", ihtml.unescape(_TAG_RE.sub(" ", fragment or ""))).strip()


def visible_lines(page: str) -> list:
    """The page's readable text, one block per line (pure)."""
    body = _DROP_RE.sub(" ", page or "")
    body = _CHROME_RE.sub(" ", body)
    body = _BLOCK_RE.sub("\n", body)
    out, seen = [], set()
    for raw in _plain_lines(body):
        line = raw.strip(" -|·•")
        key = line.lower()
        if len(line) < 3 or key in seen:
            continue
        seen.add(key)
        out.append(line[:300])
    return out


def _plain_lines(body: str) -> list:
    text = ihtml.unescape(_TAG_RE.sub(" ", body))
    return [_WS_RE.sub(" ", ln).strip() for ln in text.split("\n")]


def headings(page: str) -> list:
    out = []
    for _, inner in _HEAD_RE.findall(_DROP_RE.sub(" ", page or "")):
        h = _plain(inner)
        if h and h.lower() not in (x.lower() for x in out):
            out.append(h[:200])
    return out[:20]


def extra_pages(page: str, domain: str) -> list:
    """Same-site links worth reading for who it's for: industries, customers, pricing."""
    out = []
    for href in _HREF_RE.findall(page or ""):
        href = href.strip()
        if href.startswith("//"):
            href = "https:" + href
        if href.startswith("/"):
            url = f"https://{domain}{href}"
        elif href.lower().startswith(("http://", "https://")):
            if clean_domain(href) != domain:
                continue
            url = href
        else:
            continue
        rest = url.split("://", 1)[1]
        path = "/" + rest.split("/", 1)[1] if "/" in rest else "/"
        if _EXTRA_PAGE_RE.match(path):
            url = url.rstrip("/")
            if url not in out:
                out.append(url)
    # Who-it's-for pages first, pricing and about last.
    out.sort(key=lambda u: 1 if re.search(r"/(?:pricing|about)", u, re.I) else 0)
    return out[:MAX_EXTRA_PAGES]


def brand(name: str, domain: str = "") -> str:
    """"Housecall Pro - The #1 all-in-one solution for..." -> "Housecall Pro"."""
    name = " ".join((name or "").split())
    parts = [p.strip() for p in re.split(r"\s[|\-\u2013\u2014:\u00b7]\s", name) if p.strip()]
    if len(parts) < 2 or len(name) <= 30:
        return name
    stem = re.sub(r"[^a-z0-9]", "", domain.split(".")[0].lower())
    for p in parts:
        flat = re.sub(r"[^a-z0-9]", "", p.lower())
        if stem and flat and (flat in stem or stem in flat):
            return p
    return min(parts, key=len) if len(parts[0]) > 40 else parts[0]


_STATES = ("AL|AK|AZ|AR|CA|CO|CT|DE|DC|FL|GA|HI|ID|IL|IN|IA|KS|KY|LA|ME|MD|MA|MI|MN|MS|MO|"
           "MT|NE|NV|NH|NJ|NM|NY|NC|ND|OH|OK|OR|PA|RI|SC|SD|TN|TX|UT|VT|VA|WA|WV|WI|WY|"
           "Alabama|Arizona|California|Colorado|Florida|Georgia|Illinois|Massachusetts|"
           "Michigan|Minnesota|Missouri|Nevada|New Jersey|New York|North Carolina|Ohio|"
           "Oregon|Pennsylvania|Tennessee|Texas|Utah|Virginia|Washington|Wisconsin")
_CITY_RE = re.compile(r"\b(?:in|based in|located in|serving|near)\s+((?:[A-Z][a-z]+\.?\s){0,2}"
                      r"[A-Z][a-z]+),\s*(?:" + _STATES + r")\b")


def city_in_text(*texts: str) -> str:
    """"Yoga classes in Austin, TX" -> "Austin": the city a site names for itself."""
    for text in texts:
        m = _CITY_RE.search(text or "")
        if m:
            return m.group(1)
    return ""


def parse_site(domain: str, pages: dict) -> Site:
    """A :class:`Site` from ``{url: html}``, the homepage first (pure)."""
    from openleads.insights.company import parse_profile
    urls = list(pages)
    if not urls:
        return Site(domain, error="homepage unreachable")
    home = pages[urls[0]] or ""
    prof = parse_profile(home, domain)
    title_m = re.search(r"<title[^>]*>(.*?)</title>", home, re.I | re.S)
    site = Site(domain, name=brand(prof.get("name") or "", domain), description=prof.get("description") or "",
                title=_plain(title_m.group(1)) if title_m else "", pages=urls,
                city=(prof.get("address") or {}).get("city", ""),
                industry=prof.get("industry") or "")
    used = 0
    for url in urls:
        page = pages[url] or ""
        for h in headings(page):
            if h.lower() not in (x.lower() for x in site.headings):
                site.headings.append(h)
        for line in visible_lines(page):
            if used >= MAX_TEXT:
                break
            site.lines.append(line)
            used += len(line) + 1
    site.city = site.city or city_in_text(site.title, site.description, *site.headings[:8])
    return site


def read_site(domain: str, cache=None, timeout: int = 10) -> Site:
    """Fetch the homepage and up to two pages it links to about who it's for."""
    from openleads._http import get_text
    domain = clean_domain(domain)
    if not domain or "." not in domain:
        return Site(domain, error="that doesn't look like a website")
    pages: dict = {}
    for url in (f"https://{domain}", f"https://www.{domain}"):
        page = get_text(url, timeout=timeout, cache=cache, ttl_ns="dataset")
        if page:
            pages[url] = page
            break
    if not pages:
        return Site(domain, error=f"couldn't read https://{domain}")
    for url in extra_pages(next(iter(pages.values())), domain):
        page = get_text(url, timeout=timeout, cache=cache, ttl_ns="dataset")
        if page:
            pages[url] = page
    return parse_site(domain, pages)


# --- the rules: who a site says it's for ----------------------------------------------- #
# (who, search, local, patterns). Patterns are regex fragments matched on word starts.
AUDIENCES = (
    ("dentists", "dentists", True, (r"dentist", r"dental", r"orthodont")),
    ("medical clinics", "medical clinics", True,
     (r"clinics?\b", r"medical practice", r"physicians?\b", r"doctors'? offices?")),
    ("veterinarians", "veterinarians", True, (r"veterinar", r"vet clinic", r"animal hospital")),
    ("law firms", "law firms", True, (r"law firm", r"attorneys?\b", r"lawyers?\b",
                                      r"legal practice")),
    ("accountants", "accountants", True, (r"accountants?\b", r"accounting firm", r"bookkeep",
                                          r"cpa firm", r"cpas\b")),
    ("insurance agencies", "insurance agencies", True, (r"insurance agen", r"insurance broker")),
    ("real estate agents", "real estate agents", True,
     (r"real estate\b(?! law| attorney| lawyer)", r"realtors?\b", r"estate agents?\b", r"brokerages?\b",
      r"property manag")),
    ("architects", "architects", True, (r"architects?\b", r"architecture firm")),
    ("gyms", "gyms", True, (r"gyms?\b", r"fitness studio", r"crossfit", r"yoga studio",
                            r"pilates studio", r"boutique fitness")),
    ("salons", "hair salons", True, (r"salons?\b", r"barber", r"barbershop", r"med ?spas?\b",
                                     r"beauty business")),
    ("restaurants", "restaurants", True, (r"restaurants?\b", r"caf[eé]s\b", r"coffee shops?\b",
                                          r"bakeries\b", r"bars and restaurants")),
    ("hotels", "hotels", True, (r"hotels?\b", r"hostels?\b", r"boutique hotel",
                                r"bed and breakfast")),
    ("auto repair shops", "auto repair shops", True,
     (r"auto repair", r"auto shops?\b", r"body shops?\b", r"car dealer", r"dealerships?\b",
      r"mechanics?\b")),
    # One trade, named with a cue ("Electrical Contractor Software"), beats "contractors".
    ("HVAC companies", "HVAC companies", True,
     (r"hvac\b", r"heating (?:and|&) (?:air|cooling)\b", r"air conditioning (?:compan|business|contractor)",
      r"air conditioning (?:and|&) (?:heating|repair)\b", r"ac repair\b")),
    ("plumbers", "plumbers", True, (r"plumbers?\b", r"plumbing (?:compan|business|contractor)",
                                    r"plumbing services?\b")),
    ("electricians", "electricians", True,
     (r"electricians?\b", r"electrical (?:contractors?|compan|business|services?\b)")),
    ("roofers", "roofers", True, (r"roofers?\b", r"roofing (?:compan|business|contractor|services?\b)")),
    ("landscapers", "landscapers", True,
     (r"landscapers?\b", r"landscaping (?:compan|business|services?\b)",
      r"lawn ?care (?:compan|business)")),
    ("contractors", "contractors", True,
     (r"contractors?\b", r"home services?\b", r"trades ?(?:people|businesses)", r"the trades\b")),
    ("marketing agencies", "marketing agencies", True,
     (r"marketing agenc", r"digital agenc", r"creative agenc", r"agencies\b", r"web design")),
    ("consultants", "consulting firms", True, (r"consulting firms?\b", r"consultanc",
                                               r"consultants\b")),
    ("recruiting agencies", "recruiting agencies", True,
     (r"recruit(?:ing|ment) agenc", r"staffing (?:agenc|firm)", r"recruiters\b")),
    ("retail stores", "retail stores", True, (r"retail(?:ers)?\b", r"boutiques\b",
                                              r"shop owners?\b", r"store owners?\b")),
    ("schools", "schools", True, (r"schools\b", r"tutoring", r"academ(?:y|ies)\b")),
    ("nonprofits", "nonprofits", True, (r"non-?profits?\b", r"charit(?:y|ies)\b", r"\bngos?\b")),
    ("software companies", "software companies", True,
     (r"software compan", r"saas compan", r"b2b saas", r"software teams?\b")),
    ("AI startup founders", "AI startup founders", False,
     (r"ai startups?\b", r"ai compan", r"ai teams?\b", r"llm apps?\b", r"ai engineers?\b",
      r"ai agents?\b")),
    ("fintech founders", "fintech founders", False, (r"fintechs?\b", r"neobank",
                                                     r"payments compan")),
    ("startup founders", "startup founders", False, (r"startups?\b", r"founders\b",
                                                     r"early-?stage")),
    ("developers", "developers", False,
     (r"developers?\b", r"engineering teams?\b", r"engineers\b", r"devs\b",
      r"open[- ]source maintainers?")),
    ("researchers", "machine learning researchers", False,
     (r"researchers?\b", r"research labs?\b", r"academic", r"universit(?:y|ies)\b")),
)
_LANGS = ("python", "rust", "golang", "typescript", "javascript", "ruby", "java",
          "kotlin", "swift", "elixir", "php", "c\\+\\+", "scala")
# "for X", "built for X", "trusted by 2,000 X", "helps independent X": X is who it's for.
# Up to four words (adjectives, numbers) may sit between the cue and the buyer.
_CUE_RE = re.compile(
    r"\b(?:for|built for|made for|designed for|trusted by|loved by|used by|helps?|helping|"
    r"serving|serves|empowers?|join(?:ing)?|we work with|works with|"
    r"perfect for|ideal for|tailored (?:for|to))(?:\s+[\w,&'.+/-]+){0,4}?\s+$", re.I)
_CUE_WINDOW = 64             # characters after a cue the audience may start within
_FOR_SELF = re.compile(r"\b(?:we are|we're|i am|i'm|our|kind of|type of)\s+(?:a|an|the)?\s*$",
                       re.I)
# "the real estate CRM", "salon software", "restaurant POS": a product named for them.
_PRODUCT_AFTER = re.compile(
    r"^[\w&'-]*\s+(?:\w+\s+)?(?:software|crm|pos|point of sale|platform|app|apps|"
    r"management|booking|scheduling|practice management|website builder|operating system)\b",
    re.I)
# "everything your studio or gym needs": the reader owns one.
_YOUR = re.compile(r"\byour\s+(?:[\w-]+\s+(?:or|and|&)\s+)?(?:[\w-]+\s+)?$", re.I)
MIN_SCORE = 4


def _pattern(frag: str) -> re.Pattern:
    return re.compile(r"(?<![a-z])" + frag, re.I)


_COMPILED = [(who, search, local, [_pattern(p) for p in pats])
             for who, search, local, pats in AUDIENCES]


def _score(site: Site) -> list:
    """``[(score, who, search, local, quote)]``, best first."""
    head = "\n".join([site.title, site.description, *site.headings])
    lines = [site.title, site.description, *site.headings, *site.lines]
    found = []
    for who, search, local, pats in _COMPILED:
        score, best, best_w = 0, "", -1
        body_hits = 0
        for line in lines:
            if not line:
                continue
            for pat in pats:
                for m in pat.finditer(line):
                    w = 1
                    before = line[max(0, m.start() - _CUE_WINDOW):m.start()]
                    if _FOR_SELF.search(before):
                        w = 0                       # "we're a marketing agency": you, not them
                    elif _CUE_RE.search(before):
                        w = 5
                    elif _PRODUCT_AFTER.match(line[m.start():]) or _YOUR.search(before):
                        w = 5
                    if w > best_w:
                        best, best_w = _sentence_at(line, m.start()), w
                    if w == 5:
                        score += 5
                    elif w:
                        body_hits += 1
        if best_w < 0:
            continue
        in_head = any(p.search(head) for p in pats)
        score += (2 if in_head else 0) + min(body_hits, 3)
        found.append((score, who, search, local, best))
    found.sort(key=lambda t: -t[0])
    return found


def _language(site: Site) -> str:
    text = site.text.lower()
    best, n = "", 0
    for lang in _LANGS:
        c = len(re.findall(r"(?<![a-z])" + lang + r"(?![a-z])", text))
        if c > n:
            best, n = lang, c
    best = {"golang": "go", "c\\+\\+": "c++"}.get(best, best)
    return best if n >= 2 else ""


_SENTENCE_END = re.compile(r"(?<=[a-z0-9)%])[.!?](?=\s+[A-Z0-9\"\u201c(]|\s*$)")


def _sentences(text: str) -> list:
    """``[(start, end)]`` of each sentence in ``text``, its end mark included."""
    spans, start = [], 0
    for m in _SENTENCE_END.finditer(text):
        spans.append((start, m.end()))
        start = m.end()
    if text[start:].strip():
        spans.append((start, len(text)))
    return spans


def _sentence_at(line: str, pos: int) -> str:
    """The sentence of ``line`` around ``pos``: the quote, without the call to action after it."""
    for start, end in _sentences(line):
        if start <= pos < end:
            return line[start:end].strip()
    return line


def _quote(line: str, limit: int = 160) -> str:
    line = " ".join((line or "").split())
    return line if len(line) <= limit else line[:limit - 1].rsplit(" ", 1)[0] + "…"


_TRADES = {"HVAC companies", "plumbers", "electricians", "roofers", "landscapers"}


def rule_audiences(site: Site) -> list:
    picks = []
    taken: set = set()
    scored = _score(site)
    trades = any(score >= MIN_SCORE and who in _TRADES for score, who, *_ in scored)
    for score, who, search, local, line in scored:
        if score < MIN_SCORE or len(picks) >= MAX_AUDIENCES:
            continue
        if who == "startup founders" and taken & {"AI startup founders", "fintech founders"}:
            continue
        if who == "contractors" and trades:
            continue                                 # a named trade is the better search
        if who == "developers":
            lang = _language(site)
            if lang:
                who = search = f"{lang} developers" if lang != "c#" else "C# developers"
        if site.industry and who.split()[0].lower() in site.industry.lower():
            continue                                 # the site's own kind of business
        taken.add(who)
        picks.append(Audience(who=who, search=search, quote=_quote(line), local=local))
    return picks


def _product_line(site: Site) -> str:
    for text in (site.description, site.headings[0] if site.headings else "", site.title):
        text = " ".join((text or "").split())
        if len(text) >= 12:
            kept = ""
            for start, end in _sentences(text):
                more = (kept + " " + text[start:end].strip()).strip()
                if kept and len(more) > 200:
                    break
                kept = more
            return _quote(kept, 200)
    return ""


def _pitch(site: Site) -> str:
    """What the emails would say you offer: the site's own first sentence, whole."""
    for text in (site.description, site.headings[0] if site.headings else ""):
        text = " ".join((text or "").split())
        if len(text) < 12:
            continue
        first = re.split(r"(?<=[a-z0-9)])[.!?](?:\s|$)", text, maxsplit=1)[0].strip(" .")
        if len(first) > 160:
            cut = first[:150].rfind(", ")
            first = first[:cut] if cut > 40 else first[:150].rsplit(" ", 1)[0]
        return first.rstrip(" ,;:-") + "."
    return ""


# --- the model -------------------------------------------------------------------- #
_MODEL_SYSTEM = (
    "You read a company's website and say who buys from it, for OpenLeads, a lead finder "
    "that searches public data. Answer with ONE JSON object:\n"
    '{"product": what the company sells, under 15 words,\n'
    ' "pitch": one plain sentence for a cold email saying what you offer and to whom, in '
    'the "we" voice, under 25 words, only facts from the text ("We make online booking '
    'software for dental clinics."),\n'
    ' "audiences": [ up to 3, best first:\n'
    '   {"who": the buyers, a short plural noun ("dentists"),\n'
    '    "search": what to search for, in one of these shapes: "<kind of local business>" '
    '(dentists, law firms, gyms, marketing agencies, restaurants...), "<field> founders" '
    '(AI startup founders, fintech founders), "<language> developers", "<field> researchers", '
    '"<industry> companies",\n'
    '    "local": true if they are local businesses that need a city,\n'
    '    "quote": words copied EXACTLY from the website text that show these buyers are '
    "who it's for, 4 to 25 words}]}\n"
    "Only name buyers the text supports. Never invent a quote: one that isn't in the text "
    "is thrown away. Don't include the place in search; it's added later.")


def _norm(text: str) -> str:
    text = ihtml.unescape(text or "").lower()
    text = re.sub(r"[‘’“”\"'`]", "", text)
    return re.sub(r"[^a-z0-9&+#]+", " ", text).strip()


def grounded(quote: str, site: Site) -> bool:
    """True if ``quote`` is really on the site (case, quotes and punctuation aside)."""
    q = _norm(quote)
    return len(q) >= MIN_QUOTE and q in _norm(site.text)


def _clean_model(raw: dict, site: Site) -> tuple:
    """``(product, pitch, [Audience], dropped)`` from the model's answer."""
    product = " ".join(str(raw.get("product") or "").split())[:160]
    pitch = " ".join(str(raw.get("pitch") or "").split())[:220]
    if pitch and pitch[-1] not in ".!?":
        pitch += "."
    out, dropped = [], 0
    for a in raw.get("audiences") or []:
        if not isinstance(a, dict) or len(out) >= MAX_AUDIENCES:
            continue
        who = " ".join(str(a.get("who") or "").split())[:60]
        search = " ".join(str(a.get("search") or "").split())[:80]
        quote = " ".join(str(a.get("quote") or "").split())
        if not who or not search:
            continue
        if not grounded(quote, site):
            dropped += 1
            continue
        search = re.sub(r"\s+in\s+[A-Z][\w .,'-]*$", "", search).strip()
        if who.lower() in (x.who.lower() for x in out):
            continue
        out.append(Audience(who=who, search=search, quote=_quote(quote),
                            local=bool(a.get("local"))))
    return product, pitch, out, dropped


def _model_read(site: Site):
    """``(product, pitch, audiences, label, dropped)``, or None without a usable model."""
    from openleads import ai
    m = ai.resolve()
    if m is None:
        return None
    page = "\n".join([f"Website: {site.domain}", f"Title: {site.title}",
                      f"Description: {site.description}", "", *site.headings, "",
                      *site.lines])[:MAX_TEXT]
    try:
        raw = ai.parse_json(ai.chat([{"role": "system", "content": _MODEL_SYSTEM},
                                     {"role": "user", "content": page}], m,
                                    max_tokens=700, temperature=0, timeout=ai.SHORT_JOB))
    except ai.AIError:
        return None
    if not isinstance(raw, dict):
        return None
    product, pitch, auds, dropped = _clean_model(raw, site)
    label = f"{m.provider}:{m.model}" if m.model else m.provider
    return product, pitch, auds, label, dropped


# --- the plan ------------------------------------------------------------------- #
def _placed(auds: list, place: str) -> list:
    for a in auds:
        if a.local:
            if place:
                a.search = f"{a.search} in {place}"
            else:
                a.needs_place = True
    return auds


_SOFTWARE_RE = re.compile(r"\b(?:software|saas|platform|crm|api|sdk|all-in-one|"
                          r"(?:web|mobile|desktop|booking|scheduling)\s+app)\b", re.I)


def sells_anywhere(site: Site) -> bool:
    """True for software and platforms: the address on the site is an office, and says
    nothing about where its customers are. (An agency or a shop does sell near home.)"""
    return site.industry == "Software" or bool(
        _SOFTWARE_RE.search(" ".join([site.title, site.description, *site.headings[:3]])))


def plan_from_site(site: Site, place: str = "", use_model: bool = True) -> CustomerPlan:
    """Who buys from ``site``, as searches. Never runs anything."""
    plan = CustomerPlan(domain=site.domain, name=site.name, pages=list(site.pages))
    if site.error:
        plan.error = site.error
        return plan
    home = "" if sells_anywhere(site) else site.city
    place = " ".join((place or "").split()) or home
    plan.place = place
    read = _model_read(site) if use_model else None
    if read and read[2]:
        product, pitch, auds, label, dropped = read
        plan.product, plan.pitch, plan.by = product or _product_line(site), pitch, label
        plan.audiences = auds
        if dropped:
            plan.notes.append(f"Dropped {dropped} of the model's answers: their quotes "
                              "aren't on your site.")
    else:
        if read is not None:
            plan.notes.append("The model's answer couldn't be checked against your site, "
                              "so the built-in rules read it.")
        plan.product = _product_line(site)
        plan.audiences = rule_audiences(site)
    plan.pitch = plan.pitch or _pitch(site)
    _placed(plan.audiences, place)
    if home and place == home and any(a.local for a in plan.audiences):
        plan.notes.insert(0, f"Searching near {home}, the city on your site. "
                             "Use --in to pick another place.")
    if not plan.audiences:
        plan.notes.append("Your site doesn't say who it's for in words the rules know. "
                          "Connect a model (openleads setup ai), or search directly: "
                          'openleads find "dentists in Austin".')
    elif any(a.needs_place for a in plan.audiences):
        plan.notes.append("Local businesses need a place: add --in \"Austin\" "
                          "(or any city or country).")
    return plan


def set_place(p: CustomerPlan, place: str) -> CustomerPlan:
    """Put ``place`` on the local searches that still need one."""
    place = " ".join((place or "").split())
    if not place:
        return p
    for a in p.audiences:
        if a.local and a.needs_place:
            a.search, a.needs_place = f"{a.search} in {place}", False
    p.place = place
    p.notes = [n for n in p.notes if not n.startswith("Local businesses need a place")]
    return p


def plan(domain: str, place: str = "", use_model: bool = True, cache=None) -> CustomerPlan:
    """Read ``domain`` and return its :class:`CustomerPlan`."""
    return plan_from_site(read_site(domain, cache=cache), place=place, use_model=use_model)


# --- more like this one ---------------------------------------------------------- #
# A schema.org type on the site says outright what kind of business it is.
_INDUSTRY_WHO = {
    "Dental": "dentists", "Medical practice": "medical clinics", "Veterinary": "veterinarians",
    "Legal services": "law firms", "Accounting": "accountants",
    "Insurance": "insurance agencies", "Real estate": "real estate agents",
    "Food & beverage": "restaurants", "Fitness": "gyms", "Beauty & wellness": "salons",
    "Automotive": "auto repair shops", "Hospitality": "hotels",
    "Construction & trades": "contractors", "Education": "schools",
    "Staffing & recruiting": "recruiting agencies", "Nonprofit": "nonprofits",
    "Software": "software companies", "Retail": "retail stores",
}


_NOT_YOUR = re.compile(r"(?:n['\u2019]t|\bnot)\s+your\s+(?:[\w-]+\s+)?$", re.I)   # "isn't your average gym"
LIKE_MIN_SCORE = 3             # one line of its description is enough to say what it is
# People, not a kind of business: "more like linear.app" isn't "AI startup founders".
_PEOPLE = {"AI startup founders", "fintech founders", "startup founders", "developers",
           "researchers"}


def what_it_is(site: Site):
    """``(Audience, score)`` for the kind of business ``site`` itself is, or ``None``.

    The opposite of :func:`rule_audiences`: "software for dentists" is who a site
    serves, so it doesn't count here; "Family dentistry in Austin" does."""
    blocks = [(site.title, 4), (site.description, 3)] + [(h, 2) for h in site.headings[:12]] \
        + [(ln, 1) for ln in site.lines[:200]]
    scored = []
    for who, search, local, pats in _COMPILED:
        score, quote, quote_w, body, serves = 0, "", 0, 0, 0
        for text, w in blocks:
            if not text:
                continue
            for pat in pats:
                m = pat.search(text)
                if not m:
                    continue
                before = text[max(0, m.start() - _CUE_WINDOW):m.start()]
                if _CUE_RE.search(before) or (_YOUR.search(before) and not
                                              _NOT_YOUR.search(before)) or \
                        _PRODUCT_AFTER.match(text[m.start():]):
                    serves += w                       # who it serves, not what it is
                    break
                if w == 1:
                    body += 1
                else:
                    score += w
                if w > quote_w:
                    quote, quote_w = _sentence_at(text, m.start()), w
                break
        score += min(body, 4)
        if _INDUSTRY_WHO.get(site.industry) == who:
            score += 6
            quote = quote or site.title or site.description
        # Talking about dentists as who it serves at least as much as calling itself one
        # means it sells to dentists: "online booking for dental practices".
        if score and serves < score:
            scored.append((score, who, search, local, quote))
    scored.sort(key=lambda t: -t[0])
    best = [t for t in scored if t[0] >= LIKE_MIN_SCORE and t[1] not in _PEOPLE]
    if not best:
        return None
    top = best[0]
    if top[1] == "contractors":                       # a named trade is the better search
        top = next((t for t in best if t[1] in _TRADES), top)
    score, who, search, local, quote = top
    return Audience(who=who, search=search, quote=_quote(quote or site.title), local=local), score


def lookalike_plan(site: Site, place: str = "") -> CustomerPlan:
    """More businesses like ``site``: what it is and where, as one search."""
    plan = CustomerPlan(domain=site.domain, name=site.name, pages=list(site.pages),
                        kind="lookalike")
    if site.error:
        plan.error = site.error
        return plan
    plan.product = _product_line(site)
    place = " ".join((place or "").split()) or site.city
    plan.place = place
    found = what_it_is(site)
    if not found:
        plan.notes.append(f"Couldn't tell what kind of business {site.domain} is from its "
                          "site. Describe it instead: openleads find \"dentists in Austin\".")
        return plan
    plan.audiences = _placed([found[0]], place)
    if site.city and place == site.city and found[0].local:
        plan.notes.append(f"Searching near {site.city}, the city on its site. Use --in "
                          "to look somewhere else.")
    if found[0].needs_place:
        plan.notes.append("Local businesses need a place: add --in \"Austin\" (or any city "
                          "or country).")
    return plan


def lookalike(domain: str, place: str = "", cache=None) -> CustomerPlan:
    """Read ``domain`` (one of your best customers) and plan a search for more like it."""
    return lookalike_plan(read_site(domain, cache=cache), place=place)


# --- running it ------------------------------------------------------------------- #
def list_name(domain: str, kind: str = "customers") -> str:
    return f"{LIKE_PREFIX if kind == 'lookalike' else LIST_PREFIX}{domain}"


def plan_list(p: CustomerPlan) -> str:
    """The list a plan's people are saved to."""
    return list_name(p.domain, p.kind)


def find(p: CustomerPlan, count: int = 10, *, verified_only: bool = True, budget: int = 60,
         cache=None, db=None, on_progress=None, save: bool = True) -> dict:
    """Run each audience's search; save everyone to the list "Customers for <domain>".

    Returns ``{"leads": [Lead], "by_audience": {who: n}, "saved": {...} or None}``.
    People at your own domain are left out."""
    from openleads.engine import build_leads
    from openleads.intent import build_query
    leads, seen, by = [], set(), {}
    for a in p.runnable():
        if on_progress:
            on_progress("audience", a)
        # A lookalike search can find the customer itself, which is left out: ask for one more.
        want = count + (1 if p.kind == "lookalike" else 0)
        q = build_query(a.search, count=want, verified_only=verified_only, budget=budget)
        got = build_leads(q, cache=cache, db=db,
                          on_progress=(lambda k, v: on_progress(k, v)) if on_progress else
                          (lambda k, v: None))
        n = 0
        for ld in got:
            if n >= count:
                break
            email = (ld.email or "").lower()
            if not email or email in seen or email.endswith("@" + p.domain) or \
                    email.endswith("." + p.domain):
                continue
            seen.add(email)
            leads.append(ld)
            n += 1
        by[a.who] = n
    saved = None
    if save and db is not None and leads:
        saved = _save(db, leads, plan_list(p))
    return {"leads": leads, "by_audience": by, "saved": saved}


def _save(db, leads, name: str) -> dict:
    from openleads.workspace import lists, scoring
    emails, new = [], 0
    for ld in leads:
        new += bool(db.upsert_lead(ld.to_dict()))
        emails.append(ld.email.lower())
    scoring.rescore(db, emails)
    lst = lists.ensure(db, name, "people")
    lists.add(db, lst["id"], emails)
    return {"list": lst["name"], "saved": len(emails), "new": new}


def draft(p: CustomerPlan, db, limit: int = 25, now: float | None = None) -> dict:
    """Queue a first email for each person on the plan's list, about ``p.pitch``.

    They wait in the approval queue (``openleads today``); nothing sends from here.
    Anyone opted out, already talking to you or emailed in the last two weeks is
    skipped, and so is anyone with an email already waiting."""
    from openleads.automate.workflow.runtime import lead_dict
    from openleads.models import Draft
    from openleads.signals.act import _skip
    from openleads.workspace import drafts, lists
    from openleads.writing import write_email
    now = time.time() if now is None else now
    out = {"queued": [], "already": 0, "skipped": 0, "message": ""}
    lst = lists.by_name(db, plan_list(p), "people")
    if not lst:
        out["message"] = "Nobody saved for these customers yet. Find them first."
        return out
    from openleads import settings
    # Your own pitch (openleads setup) wins; the site's one-liner is the fallback. A
    # lookalike's site is your customer's, so its one-liner is never your pitch.
    pitch = (settings.get("sender_context") or "").strip() or (
        p.pitch if p.kind == "customers" else "")
    if not pitch:
        out["message"] = ("Say what you offer first (openleads setup), so the emails are "
                          "about you, then run it again with --write.")
        return out
    waiting = {r["email"] for r in db.query("SELECT email FROM drafts WHERE status='waiting'")}
    for ref in lists.members(db, lst["id"]):
        if len(out["queued"]) >= max(1, int(limit)):
            break
        email = str(ref or "").lower()
        person = db.get_lead(email) if "@" in email else None
        if not person:
            continue
        if email in waiting:
            out["already"] += 1
            continue
        if _skip(db, person, now):
            out["skipped"] += 1
            continue
        lead = lead_dict({k: v for k, v in person.items() if k != "data"})
        d = write_email(lead, settings={"sender_context": pitch} if pitch else None)
        row = drafts.enqueue(db, Draft(email=email, subject=d.subject, body=d.body,
                                       quality=d.quality or {}),
                             "ask", {"campaign": plan_list(p), "step": 1})
        waiting.add(email)
        out["queued"].append({"id": row["id"], "email": email})
    n = len(out["queued"])
    out["message"] = (f"{n} {'email is' if n == 1 else 'emails are'} waiting for your "
                      "approval: openleads today" if n else
                      "No new emails: everyone was skipped or already has one waiting.")
    return out
