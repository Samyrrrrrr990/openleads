"""
``git log`` for a company: what changed on its website, from the Internet Archive.

``openleads log linear.app`` reads archived copies of a company's homepage and pricing
page, takes the same few facts from each one (the headline, the prices shown, the tools
the page loads, the customers it names) and lists what changed, newest first. Every
entry links the archived page that shows it, so anyone can check it.

What keeps it honest:

* A date is "seen by": the first archived copy that shows the change, with the last copy
  that didn't. When those are far apart, copies in between are read to narrow it down.
* A value that appears once and goes straight back (an A/B test, a half-loaded page) is
  not a change, and neither is a copy that couldn't be read.
* Prices are the amounts printed on the page. Copies in another currency (the archive
  crawls from several countries) are never compared with each other.

An archived page never changes, so what was read from it is kept for good: a second run
only asks for the list of copies.
"""
from __future__ import annotations

import html as ihtml
import json
import re
from collections import Counter
from dataclasses import asdict, dataclass, field
from datetime import datetime
from urllib.parse import quote

from openleads.customers import clean_domain

CDX = ("https://web.archive.org/cdx/search/cdx?url={url}&output=json"
       "&fl=timestamp,original,digest&filter=statuscode:200&filter=mimetype:text/html"
       "&collapse=timestamp:6")
RAW = "https://web.archive.org/web/{ts}id_/{url}"      # the page as it was, no toolbar
SHOW = "https://web.archive.org/web/{ts}/{url}"        # the same copy, for a person

FACTS_V = {"home": 4, "pricing": 5}    # raise one when what is read from that page changes
SHOTS = 7                    # copies read per page before narrowing dates
PROBES = 5                   # extra copies read to narrow dates
WORKERS = 5                  # at once; the Archive is a charity, not a CDN
TIMEOUT = 25
WIDE = 45                    # days between "before" and "seen by" worth narrowing
MAX_LINES = 40
KINDS = ("pricing", "headline", "customers", "stack")
PRICING_PATHS = ("pricing", "plans")
# What a site is built with changes in every redesign and means little to a reader;
# the tools a company buys (chat, analytics, CRM, payments) are the news.
PLUMBING = {"JavaScript framework", "JavaScript library", "UI framework", "CDN", "Fonts",
            "Hosting", "Tag manager", "Video", "Maps", "Security"}


@dataclass
class Shot:
    """One archived copy of one page, and the facts read from it."""
    page: str                # "home" | "pricing"
    ts: str                  # 20230117232341
    url: str
    headline: str = ""
    prices: dict = field(default_factory=dict)     # {"$": [0, 8, 14]}
    plans: dict = field(default_factory=dict)      # {"Business": "$14"}, as first shown
    stack: list = field(default_factory=list)
    customers: list = field(default_factory=list)
    ok: bool = True

    @property
    def link(self) -> str:
        return SHOW.format(ts=self.ts, url=self.url)


@dataclass
class Change:
    kind: str
    by: str                  # 2023-01-17: the first copy that shows it
    after: str               # 2022-11-02: the last copy that didn't
    text: str
    now: object = None
    was: object = None
    added: list = field(default_factory=list)
    removed: list = field(default_factory=list)
    evidence: str = ""
    before: str = ""

    def to_dict(self) -> dict:
        return {k: v for k, v in asdict(self).items() if v not in (None, [], "")}


@dataclass
class Timeline:
    site: str
    changes: list = field(default_factory=list)
    shots: int = 0
    copies: int = 0          # how many the Archive has (about one a month per page)
    unread: int = 0
    first: str = ""
    last: str = ""
    today: dict = field(default_factory=dict)      # the newest copy's facts
    error: str = ""
    partial: str = ""

    def to_dict(self) -> dict:
        return {**asdict(self), "changes": [c.to_dict() for c in self.changes]}


def day(ts: str) -> str:
    return f"{ts[:4]}-{ts[4:6]}-{ts[6:8]}"


def _days(a: str, b: str) -> int:
    try:
        return abs((datetime.strptime(b[:8], "%Y%m%d") - datetime.strptime(a[:8], "%Y%m%d")).days)
    except ValueError:
        return 0


# --- facts from one page (all pure) --------------------------------------------------------- #

_DROP = re.compile(r"<(script|style|noscript|template|svg)\b[^>]*>.*?</\1\s*>", re.I | re.S)
_COMMENT = re.compile(r"<!--.*?-->", re.S)
_BLOCK = re.compile(r"</?(?:p|div|li|ul|ol|h[1-6]|section|article|header|footer|main|table|tr|td|th|"
                    r"br|button|nav|aside|form|dl|dt|dd)\b", re.I)
# A tag, reading quoted attributes as a unit: some pages have a ">" inside one.
_TAG = re.compile(r"""</?[a-z](?:[^"'<>]|"[^"]{0,5000}"|'[^']{0,5000}')*>|<[^>]*>""", re.I)
_H1 = re.compile(r"<h1\b[^>]*>(.*?)</h1\s*>", re.I | re.S)
_TITLE = re.compile(r"<title[^>]*>(.*?)</title\s*>", re.I | re.S)
_DEAD = re.compile(r"^(?:just a moment|attention required|access denied|(?:error )?40[34]\b|page not found|"
                   r"not found|forbidden|are you a robot|one moment|domain (?:for sale|parked)|"
                   r"this domain|coming soon|maintenance)", re.I)
_PRICE = re.compile(r"(?<![\w.,])(US\$|[$€£])\s?(\d{1,3}(?:,\d{3})+|\d{1,5})(\.\d{1,2})?(?![\d,]*\d)"
                    r"(\s?(?:[kmb]\b|bn\b|million|billion|thousand|\+))?", re.I)
_UNIT = re.compile(r"(?:/|\bper\b|\ba\b|\beach\b|\bevery\b)\s*(?:\w+\s*/?\s*){0,2}?"
                   r"(?:mo|month|yr|year|user|seat|member|editor|agent|person|contact|host|site|"
                   r"project|workspace|license|unit|request|credit|gb|day|week)s?\b|"
                   r"\b(?:monthly|yearly|annually|billed)\b", re.I)
_CSS = re.compile(r"[{;]\s*[\w-]+\s*:[^;{}]+[;}]")       # a style rule left in the text
_PLAN = re.compile(r"^[A-Z][A-Za-z+]*(?: [A-Z0-9+][A-Za-z0-9+]*){0,2}$")
_NOT_PLAN = re.compile(r"\b(?:monthly|yearly|annual\w*|billed|billing|save|popular|recommended|get|start\w*|"
                       r"try|buy|contact|sign|from|only|price|pricing|plans?|compare|month|year|new|best|"
                       r"current|includes?|everything|all|learn|choose|select|subscribe|upgrade)\b", re.I)
_NOT_PRICE = re.compile(r"\b(?:save|off|discount|spend\w*|at least|minimum|threshold|invoiced?|credits?|exceed\w*|more than|less than|raised|funding|worth|revenue|refund|saved|savings|"
                        r"valuation|grant|donat\w*|coupon|bonus|roi|in credits?)\b", re.I)


def _text(fragment: str) -> str:
    return " ".join(ihtml.unescape(_TAG.sub(" ", _COMMENT.sub("", fragment or ""))).split())


def _lines(page: str) -> list:
    """The page's text, one block element per line (pure)."""
    body = _COMMENT.sub("", _DROP.sub(" ", page or ""))
    body = _TAG.sub(lambda m: "\n" if _BLOCK.match(m.group(0)) else " ", body)
    out = (" ".join(ihtml.unescape(raw).split()) for raw in body.split("\n"))
    return [x for x in out if x and len(x) <= 600 and not _CSS.search(x)]


def _once(text: str) -> str:
    """An animated headline is often in the page two or three times; say it once."""
    words = text.split()
    for part in range(2, len(words) // 2 + 1):
        if words[part:2 * part] == words[:part]:
            return " ".join(words[:part])
    return text


def headline(page: str) -> str:
    """The page's main heading, or its title when the heading is missing."""
    m = _H1.search(_DROP.sub(" ", page or ""))
    text = _once(_text(m.group(1))) if m else ""
    if len(text) < 8 or len(text.split()) < 2:
        t = _TITLE.search(page or "")
        text = _text(t.group(1)) if t else text
    return re.sub(r"\s+([.,!?;:])", r"\1", text)[:160]


def _amount(sign: str, value) -> str:
    return f"{sign}{value:,.2f}" if isinstance(value, float) else f"{sign}{value:,}"


def _plan_name(line: str, start: int, before: list) -> str:
    """The plan a price belongs to: the words in front of it, or a line just above."""
    for text in [line[:start], *reversed(before[-2:])]:
        text = text.strip(" :-\u2013\u2014")
        if _PLAN.match(text) and not _NOT_PLAN.search(text):
            return text
        if text and text is not line[:start] and len(text) < 30:
            break
    return ""


def pricing(page: str) -> tuple:
    """``({"$": [0, 8, 14]}, {"Business": "$14"})``: the amounts the page shows as prices,
    and the ones printed next to a plan's name. An amount counts when it stands on its
    own, or is followed by "per month", "/user" and the like; "$2B raised" and "save
    $200" don't."""
    out: dict = {}
    plans: dict = {}
    before: list = []
    for line in _lines(page):
        for m in _PRICE.finditer(line):
            if m.group(4):
                continue
            near = line[max(0, m.start() - 28):m.end() + 28]
            after = line[m.end():m.end() + 40]
            if _NOT_PRICE.search(near) or not (len(line) <= 24 or _UNIT.search(after)):
                continue
            value = float(m.group(2).replace(",", "") + (m.group(3) or ""))
            sign = "$" if m.group(1).upper() == "US$" else m.group(1)
            value = int(value) if value == int(value) else value
            out.setdefault(sign, set()).add(value)
            name = _plan_name(line, m.start(), before)
            if name and name not in plans:
                plans[name] = _amount(sign, value)
        before = (before + [line])[-3:]
    return {sign: sorted(v) for sign, v in out.items() if any(v) and len(v) <= 14}, plans


def facts(page: str, kind: str, domain: str) -> dict:
    """What one copy says; ``{"ok": False}`` for a copy that isn't the site itself."""
    from openleads.insights import techstack
    from openleads.named import logo_names
    text = page or ""
    title = _TITLE.search(text)
    if len(text) < 400 or (title and _DEAD.search(_text(title.group(1)))):
        return {"ok": False}
    if kind == "pricing":
        amounts, plans = pricing(text)
        return {"ok": True, "prices": amounts, "plans": plans}
    return {"ok": True, "headline": headline(text),
            "stack": [t["name"] for t in techstack.detect(text) if t["category"] not in PLUMBING],
            "customers": [n for n, _, _ in logo_names(text, domain)]}


# --- what changed (all pure) ------------------------------------------------------------------ #

def _norm(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", str(text).lower()).strip()


def _runs(seq: list, same) -> list:
    """``[(shot, value)]`` as runs of one value, without the ones that flicker back."""
    runs: list = []
    for shot, value in seq:
        if runs and same(runs[-1][-1][1], value):
            runs[-1].append((shot, value))
        else:
            runs.append([(shot, value)])
    i = 1
    while i < len(runs) - 1:
        if len(runs[i]) == 1 and same(runs[i - 1][-1][1], runs[i + 1][0][1]):
            runs[i - 1:i + 2] = [runs[i - 1] + runs[i + 1]]
            i = max(1, i - 1)
        else:
            i += 1
    return runs


def money(sign: str, values: list) -> str:
    return ", ".join(_amount(sign, v) for v in values)


def plan_moves(was: dict, now: dict, shown: str = "") -> list:
    """``["Business $12 to $14"]`` for plans named on both copies, in the same currency.
    A "Free" plan with a price is a misread number, so that plan is never quoted. Nor is one
    whose old price is still among the prices ``shown`` now: that's more likely another plan
    with a similar name ("Copilot" at $10 and at $100) than a rise."""
    still = shown.split(", ")
    return [f"{name} {was[name]} to {now[name]}" for name in now
            if name in was and _norm(name) != "free" and was[name] not in (now[name], *still) and was[name][:1] == now[name][:1]]


def _paid(values: list) -> list:
    """Prices without the 0: "Free" is written so many ways that it comes and goes."""
    return [v for v in values if v]


def price_text(sign: str, was: list, now: list) -> str:
    """A short list as it is; a long one (usage pricing) as what came and went."""
    if max(len(was), len(now)) > 4 and set(_paid(was)) & set(_paid(now)):
        new, gone = ([v for v in _paid(a) if v not in b] for a, b in ((now, was), (was, now)))
        return "; ".join(f"{word} {money(sign, vs)}" for word, vs in (("added", new), ("removed", gone)) if vs)
    return money(sign, now)


def _bare(text: str, url: str) -> bool:
    """A title that only repeats the site's name ("Figma", "Welcome to figma.com")."""
    domain = re.sub(r"^\w+://(www\.)?", "", url).split("/")[0].split(":")[0]
    said = re.sub(r"^(welcome to|home|login|log in|sign in)\b\s*|\s*\b(home|login|log in|sign in)$", "", _norm(text)).strip()
    return said in ("", _norm(domain), _norm(domain.split(".")[0]))


def _scalar(kind: str, seq: list, same, say) -> list:
    out = []
    runs = _runs(seq, same)
    for a, b in zip(runs, runs[1:]):
        (old, was), (new, now) = a[-1], b[0]
        out.append(Change(kind=kind, by=day(new.ts), after=day(old.ts), text=say(was, now),
                          now=now, was=was, evidence=new.link, before=old.link))
    return out


def _sets(kind: str, shots: list, get) -> list:
    """Things that came and went. Coming takes two copies in a row (or the newest one);
    going always takes two, since one copy without a logo may just not have loaded it."""
    seq = [(s, {_norm(x): x for x in get(s)}) for s in shots]
    names: dict = {}
    for _, have in seq:
        for k, v in have.items():
            names.setdefault(k, v)
    out: dict = {}
    for k, label in names.items():
        here = [k in have for _, have in seq]
        state = here[0]
        for i in range(1, len(seq)):
            last = i == len(seq) - 1
            if here[i] == state or (last and not here[i]) or (not last and here[i + 1] != here[i]):
                continue
            state = here[i]
            c = out.setdefault(i, Change(kind=kind, by=day(seq[i][0].ts), after=day(seq[i - 1][0].ts),
                                         text="", evidence=seq[i][0].link, before=seq[i - 1][0].link))
            (c.added if state else c.removed).append(label)
    for c in out.values():
        c.text = "; ".join(p for p in (
            "added " + listed(c.added) if c.added else "",
            "removed " + listed(c.removed) if c.removed else "") if p)
    return [out[i] for i in sorted(out)]


def listed(names: list, limit: int = 5) -> str:
    more = len(names) - limit
    return ", ".join(names[:limit]) + (f" and {more} more" if more > 0 else "")


def changes(shots: list, kinds=KINDS) -> list:
    """Every change across ``shots``, newest first."""
    shots = sorted((s for s in shots if s.ok), key=lambda s: s.ts)
    home = [s for s in shots if s.page == "home"]
    out = []
    if "headline" in kinds:
        out += _scalar("headline", [(s, s.headline) for s in home if s.headline and not _bare(s.headline, s.url)],
                       lambda a, b: _norm(a) == _norm(b), lambda was, now: f'"{now}"')
    priced = [s for s in shots if s.page == "pricing" and s.prices]
    if "pricing" in kinds and priced:
        sign = Counter(sign for s in priced for sign in s.prices).most_common(1)[0][0]
        out += _scalar("pricing", [(s, s.prices[sign]) for s in priced if sign in s.prices],
                       lambda a, b: _paid(a) == _paid(b), lambda was, now: money(sign, now))
        by_link = {s.link: s.plans for s in priced}
        for c in out:
            if c.kind == "pricing":
                short = price_text(sign, c.was, c.now)
                c.now, c.was = money(sign, c.now), money(sign, c.was)
                moves = plan_moves(by_link.get(c.before, {}), by_link.get(c.evidence, {}), c.now)
                c.text = "; ".join(moves) or short
    if "stack" in kinds and len(home) > 1:
        own = {_norm(p) for p in re.sub(r"^\w+://(www\.)?", "", home[0].url).split("/")[0].split(".")}
        out += _sets("stack", home, lambda s: [x for x in s.stack if _norm(x) not in own])
    if "customers" in kinds:
        walls = [s for s in home if s.customers]
        out += _sets("customers", walls, lambda s: s.customers) if len(walls) > 1 else []
    return sorted(out, key=lambda c: (c.by, -KINDS.index(c.kind)), reverse=True)


def spread(captures: list, n: int) -> list:
    """``n`` captures spaced evenly in time, always with the first and the last."""
    if len(captures) <= n:
        return list(captures)
    stamps = [datetime.strptime(c[0][:8], "%Y%m%d").toordinal() for c in captures]
    lo, hi = stamps[0], stamps[-1]
    picked = {min(range(len(stamps)), key=lambda i: abs(stamps[i] - (lo + (hi - lo) * k / (n - 1))))
              for k in range(n)}
    return [captures[i] for i in sorted(picked)]


def between(captures: list, change: Change, seen: set):
    """The unread capture nearest the middle of a change's window, or None."""
    a, b = change.after.replace("-", ""), change.by.replace("-", "")
    inside = [c for c in captures if a < c[0][:8] < b and c[0] not in seen]
    if not inside or _days(a, b) < WIDE:
        return None
    return min(inside, key=lambda c: abs(_days(a, c[0]) - _days(a, b) / 2))


# --- reading the archive ----------------------------------------------------------------------- #

def _captures(url: str, since: str, cache) -> list | None:
    """``[(timestamp, original)]``, about one a month; None when the index didn't answer."""
    from openleads._http import get_json
    rows = get_json(CDX.format(url=quote(url, safe="/")), timeout=TIMEOUT, cache=cache, ttl_ns="dataset")
    if rows is None:
        return None
    out, last = [], ""
    for ts, original, digest in (r for r in rows[1:] if len(r) == 3):
        if ts[:4] >= since[:4] and ts[:len(since)] >= since and digest != last:
            out.append((ts, original))
        last = digest
    return out


def _key(page: str, capture) -> str:
    return f"{FACTS_V[page]}:{page}:{capture[0]}:{capture[1]}"


def _shot(page: str, capture, domain: str, cache) -> Shot | None:
    from openleads._http import get_text
    ts, url = capture
    key = _key(page, capture)
    got = cache.get("archive", key) if cache is not None else None
    if got is None:
        if cache is not None and cache.get("archive-miss", key):
            return None                       # it didn't load a few minutes ago; don't wait again
        text = get_text(RAW.format(ts=ts, url=url), headers={"Accept-Encoding": "gzip"},
                        timeout=TIMEOUT, retries=1, validate=None)
        if text is None:
            if cache is not None:
                cache.set("archive-miss", key, 1)
            return None
        got = facts(text, page, domain)
        if cache is not None:
            cache.set("archive", key, got)
    return Shot(page=page, ts=ts, url=url, **got)


def read(site: str, cache=None, since: str = "", kinds=KINDS, shots: int = SHOTS,
         probes: int = PROBES, progress=None) -> Timeline:
    """The timeline of ``site``. ``progress(done, total)`` is called as copies are read."""
    from openleads._concurrency import gather, ordered_map
    domain = clean_domain(site)
    line = Timeline(site=domain)
    if "." not in domain:
        line.error = f"{site} doesn't look like a website"
        return line
    since = re.sub(r"\D", "", since or "")
    asks = []
    if set(kinds) & {"headline", "stack", "customers"}:
        asks.append(("home", f"{domain}/"))
    if "pricing" in kinds:
        asks += [("pricing", f"{domain}/{p}") for p in PRICING_PATHS]
    found = gather([lambda u=u: _captures(u, since, cache) for _, u in asks])
    if all(f is None for f in found):
        line.error = "the Internet Archive didn't answer; try again in a minute"
        return line
    pages: dict = {}
    for (page, _), caps in zip(asks, found):
        if caps and len(caps) > len(pages.get(page, [])):
            pages[page] = caps                        # /pricing or /plans, whichever has more
    if not pages:
        line.error = f"the Internet Archive has no copies of {domain}" + (
            f" since {since[:4]}" if since else "")
        return line

    got: dict = {}
    seen: set = set()
    total = [0]

    def fetch(jobs: list) -> None:
        total[0] += len(jobs)
        seen.update((page, c[0]) for page, c in jobs)
        for job, shot in zip(jobs, ordered_map(lambda j: _shot(j[0], j[1], domain, cache), jobs, WORKERS)):
            if shot is None:
                line.unread += 1
            else:
                got[(job[0], job[1][0])] = shot
            if progress:
                progress(len(got) + line.unread, total[0])

    line.copies = sum(len(c) for c in pages.values())
    # Copies read on an earlier run cost nothing, so every run adds to the last one.
    for page, caps in pages.items():
        for c in caps:
            if cache is not None and cache.get("archive", _key(page, c)) is not None:
                got[(page, c[0])] = _shot(page, c, domain, cache)
                seen.add((page, c[0]))
    fetch([(page, c) for page, caps in pages.items() for c in spread(caps, max(2, shots))
           if (page, c[0]) not in seen])
    left = max(0, probes)
    while left > 0:
        jobs: list = []
        for ch in changes(got.values(), [k for k in kinds if k in ("pricing", "headline")]):
            page = "pricing" if ch.kind == "pricing" else "home"
            taken = {ts for p, ts in seen if p == page} | {c[0] for p, c in jobs if p == page}
            mid = between(pages.get(page, []), ch, taken)
            if mid and len(jobs) < min(left, WORKERS):
                jobs.append((page, mid))
        if not jobs:
            break
        left -= len(jobs)
        fetch(jobs)

    good = sorted((s for s in got.values() if s.ok), key=lambda s: s.ts)
    line.shots = len(good)
    if not good:
        line.error = f"none of the archived copies of {domain} could be read"
        return line
    if line.unread:
        line.partial = (f"{line.unread} archived cop{'y' if line.unread == 1 else 'ies'} didn't load; "
                        "run it again in an hour to fill the gaps (what was read is kept)")
    line.first, line.last = day(good[0].ts), day(good[-1].ts)
    line.changes = changes(good, kinds)
    home = [s for s in good if s.page == "home"]
    priced = [s for s in good if s.page == "pricing" and s.prices]
    if home:
        line.today = {"headline": home[-1].headline, "stack": home[-1].stack,
                      "customers": home[-1].customers, "as_of": day(home[-1].ts)}
    if priced:
        sign, values = next(iter(priced[-1].prices.items()))
        line.today["pricing"] = money(sign, values)
    return line


def dumps(line: Timeline) -> str:
    return json.dumps(line.to_dict(), ensure_ascii=False, indent=2)
