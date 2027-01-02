"""
Shipping signals: a company in your workspace publishes a changelog or release notes.

A company's changelog URL comes only from a link on its own homepage, never guessed
from its name: ``/changelog``, ``/releases``, ``/release-notes`` or
``changelog.<domain>``. Then:

1. if the page is or links to an RSS/Atom feed, read the feed; otherwise read the
   page's headings that carry dates;
2. the first look records what's already there (a baseline);
3. later looks turn new entries into one signal per company, linked to the entry.

Scheduled runs look at a few companies an hour, least recently checked first, each
about once a week.
"""
from __future__ import annotations

import re
import time
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from html.parser import HTMLParser
from urllib.parse import urljoin, urlparse

from openleads import signals
from openleads.workspace import activity

URL_KEY = "changelog_url:"
STATE = "changelog:"
EVERY = 7 * 86400
REMEMBER = 30 * 86400        # how long a homepage's changelog link is trusted
RECENT = 30 * 86400
FUTURE_SKEW = 2 * 86400
BUDGET = 25                  # companies per run
KEEP = 400
SHOWN = 5

_ASSET_EXT = (".png", ".jpg", ".jpeg", ".gif", ".svg", ".webp", ".ico", ".pdf", ".zip", ".css", ".js")
_STRONG_PATH = re.compile(r"^/?(?:changelog|release[-_]?notes|releases|whats[-_]?new|what[-_]?is[-_]?new)(?:/|$)", re.IGNORECASE)
_UPDATES_PATH = re.compile(r"^/?(?:updates|product[-_]?updates)(?:/|$)", re.IGNORECASE)
_STRONG_TEXT = re.compile(r"\b(?:changelog|release\s+notes|releases|what'?s\s+new)\b", re.IGNORECASE)
_UPDATES_TEXT = re.compile(r"\b(?:product\s+updates|updates)\b", re.IGNORECASE)
_GENERIC_HEADING = frozenset({"changelog", "release notes", "releases", "what's new", "whats new", "updates", "product updates"})

_MONTHS = {
    "jan": 1, "january": 1, "feb": 2, "february": 2, "mar": 3, "march": 3,
    "apr": 4, "april": 4, "may": 5, "jun": 6, "june": 6, "jul": 7, "july": 7,
    "aug": 8, "august": 8, "sep": 9, "sept": 9, "september": 9,
    "oct": 10, "october": 10, "nov": 11, "november": 11, "dec": 12, "december": 12,
}
_ISO_DATE = re.compile(r"\b(20\d{2})[-/](\d{1,2})[-/](\d{1,2})(?!\d)")
_MDY_DATE = re.compile(r"\b([A-Za-z]{3,9})\s+(\d{1,2})(?:st|nd|rd|th)?,?\s+(20\d{2})\b")
_DMY_DATE = re.compile(r"\b(\d{1,2})(?:st|nd|rd|th)?\s+([A-Za-z]{3,9}),?\s+(20\d{2})\b")
_DATE_SEP = re.compile(r"^[\s\-–—:|·•]+|[\s\-–—:|·•]+$")


def _strip_www(host: str) -> str:
    return host[4:] if host.startswith("www.") else host


def _on_domain(url: str, domain: str) -> bool:
    host = _strip_www((urlparse(url or "").hostname or "").lower())
    domain = _strip_www((domain or "").lower().strip("."))
    return bool(host and domain) and (host == domain or host.endswith("." + domain))


def _parse_date(text: str) -> tuple[str, str]:
    """Return ``(YYYY-MM-DD, matched_substring)`` from ``text``, or ``("", "")``."""
    s = " ".join((text or "").split())
    m = _ISO_DATE.search(s)
    if m:
        y, mo, d = int(m.group(1)), int(m.group(2)), int(m.group(3))
        if 1 <= mo <= 12 and 1 <= d <= 31:
            return f"{y:04d}-{mo:02d}-{d:02d}", m.group(0)
    m = _MDY_DATE.search(s)
    if m and m.group(1).lower() in _MONTHS:
        mo, d, y = _MONTHS[m.group(1).lower()], int(m.group(2)), int(m.group(3))
        if 1 <= d <= 31:
            return f"{y:04d}-{mo:02d}-{d:02d}", m.group(0)
    m = _DMY_DATE.search(s)
    if m and m.group(2).lower() in _MONTHS:
        d, mo, y = int(m.group(1)), _MONTHS[m.group(2).lower()], int(m.group(3))
        if 1 <= d <= 31:
            return f"{y:04d}-{mo:02d}-{d:02d}", m.group(0)
    return "", ""


def _parse_feed_date(raw: str) -> str:
    raw = (raw or "").strip()
    if not raw:
        return ""
    ymd, _ = _parse_date(raw)
    if ymd:
        return ymd
    try:
        dt = parsedate_to_datetime(raw)
        return dt.astimezone(timezone.utc).strftime("%Y-%m-%d")
    except (TypeError, ValueError, IndexError):
        return ""


def _ts(ymd: str) -> float:
    try:
        return datetime.strptime(ymd, "%Y-%m-%d").replace(tzinfo=timezone.utc).timestamp()
    except (TypeError, ValueError):
        return 0.0


def _short(text: str, n: int = 80) -> str:
    text = " ".join((text or "").split())
    return text if len(text) <= n else text[: n - 1].rsplit(" ", 1)[0] + "..."


class _LinkCollector(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.anchors: list[tuple[str, str]] = []
        self.feeds: list[str] = []
        self._href: str | None = None
        self._buf: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        attr = {k.lower(): (v or "") for k, v in attrs}
        t = tag.lower()
        if t == "a" and attr.get("href"):
            self._href = attr["href"]
            self._buf = []
        elif t == "link" and attr.get("href"):
            rel = attr.get("rel", "").lower().split()
            typ = attr.get("type", "").lower()
            if "alternate" in rel and ("rss" in typ or "atom" in typ or "xml" in typ):
                self.feeds.append(attr["href"])

    def handle_data(self, data: str) -> None:
        if self._href is not None:
            self._buf.append(data)

    def handle_endtag(self, tag: str) -> None:
        if tag.lower() == "a" and self._href is not None:
            self.anchors.append((self._href, " ".join("".join(self._buf).split())))
            self._href = None
            self._buf = []


def find_changelog(html: str, base_url: str) -> str:
    """Best changelog/release-notes link on ``base_url``'s own domain, or ``""``."""
    domain = _strip_www((urlparse(base_url).hostname or "").lower())
    if not domain or not html:
        return ""
    p = _LinkCollector()
    p.feed(html)
    best_url, best_score = "", 0
    for href, text in p.anchors:
        url = urljoin(base_url, href.strip()).split("#", 1)[0]
        parsed = urlparse(url)
        if parsed.scheme not in ("http", "https") or not _on_domain(url, domain):
            continue
        path = (parsed.path or "/").lower()
        if path.endswith(_ASSET_EXT):
            continue
        host = _strip_www((parsed.hostname or "").lower())
        sub = host[: -len(domain) - 1] if host.endswith("." + domain) else ""
        score = 0
        if sub in ("changelog", "releases", "updates"):
            score += 6
        if _STRONG_PATH.search(path):
            score += 5
        elif _UPDATES_PATH.search(path):
            score += 2
        if _STRONG_TEXT.search(text):
            score += 3
        elif _UPDATES_TEXT.search(text):
            score += 1
        if score > best_score:
            best_score, best_url = score, url
    return best_url


def find_feed(html: str, base_url: str) -> str:
    """First RSS/Atom ``<link rel="alternate">`` URL on ``html``, or ``""``."""
    if not html:
        return ""
    p = _LinkCollector()
    p.feed(html)
    for href in p.feeds:
        url = urljoin(base_url, href.strip()).split("#", 1)[0]
        if urlparse(url).scheme in ("http", "https"):
            return url
    return ""


def _localname(tag: str) -> str:
    return tag.rsplit("}", 1)[-1].lower()


def _looks_like_feed(text: str) -> bool:
    head = (text or "").lstrip()[:400].lower()
    return head.startswith("<?xml") or "<rss" in head or "<feed" in head


def parse_feed(xml_text: str, base_url: str = "") -> list[dict]:
    """Parse an RSS or Atom feed into ``[{id, title, url, date}]``."""
    try:
        root = ET.fromstring((xml_text or "").strip())
    except ET.ParseError:
        return []
    out: list[dict] = []
    seen_ids: set[str] = set()
    for node in root.iter():
        if _localname(node.tag) not in ("item", "entry"):
            continue
        entry_title = link = guid = date = ""
        for child in node:
            tag = _localname(child.tag)
            if tag == "title" and child.text and not entry_title:
                entry_title = " ".join(child.text.split())
            elif tag == "link":
                href = (child.attrib.get("href") or "").strip()
                rel = (child.attrib.get("rel") or "alternate").lower()
                if href and (not link or rel == "alternate"):
                    link = href
                elif child.text and not link:
                    link = child.text.strip()
            elif tag in ("guid", "id") and child.text and not guid:
                guid = child.text.strip()
            elif tag in ("pubdate", "published", "updated", "date") and child.text and not date:
                date = _parse_feed_date(child.text)
        if not entry_title:
            continue
        url = urljoin(base_url, link) if link and base_url else (link or base_url)
        eid = guid or url or f"{date}:{entry_title.lower()}"
        if eid in seen_ids:
            continue
        seen_ids.add(eid)
        out.append({"id": eid, "title": entry_title, "url": url, "date": date})
    return out


class _ChangelogHTMLParser(HTMLParser):
    _SKIP = frozenset({"script", "style", "nav", "footer"})
    _HEADINGS = frozenset({"h1", "h2", "h3", "h4"})

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.tokens: list[tuple] = []
        self._skip_depth = 0
        self._h_tag: str | None = None
        self._h_id: str = ""
        self._h_href: str = ""
        self._h_buf: list[str] = []
        self._time_dt: str | None = None
        self._time_buf: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        t = tag.lower()
        if t in self._SKIP:
            self._skip_depth += 1
            return
        if self._skip_depth:
            return
        attr = {k.lower(): (v or "") for k, v in attrs}
        if t in self._HEADINGS and self._h_tag is None:
            self._h_tag = t
            self._h_id = attr.get("id", "").strip()
            self._h_href = ""
            self._h_buf = []
        elif t == "a" and self._h_tag is not None and attr.get("href") and not self._h_href:
            self._h_href = attr["href"].strip()
        elif t == "time" and self._time_dt is None:
            self._time_dt = attr.get("datetime", "").strip()
            self._time_buf = []

    def handle_data(self, data: str) -> None:
        if self._skip_depth:
            return
        if self._h_tag is not None:
            self._h_buf.append(data)
        if self._time_dt is not None:
            self._time_buf.append(data)
        elif self._h_tag is None:
            ymd, _ = _parse_date(data)
            if ymd:
                self.tokens.append(("date", ymd))

    def handle_endtag(self, tag: str) -> None:
        t = tag.lower()
        if t in self._SKIP and self._skip_depth:
            self._skip_depth -= 1
            return
        if self._skip_depth:
            return
        if t == "time" and self._time_dt is not None:
            ymd, _ = _parse_date(self._time_dt)
            if not ymd:
                ymd, _ = _parse_date(" ".join("".join(self._time_buf).split()))
            if ymd:
                self.tokens.append(("date", ymd))
            self._time_dt = None
            self._time_buf = []
        elif t == self._h_tag:
            text = " ".join("".join(self._h_buf).split())
            if text:
                self.tokens.append(("heading", text, self._h_href, self._h_id))
            self._h_tag = None


def parse_html_entries(html: str, base_url: str = "") -> list[dict]:
    """Extract dated headings from a changelog HTML page as ``[{id, title, url, date}]``."""
    if not html:
        return []
    p = _ChangelogHTMLParser()
    p.feed(html)
    tokens = p.tokens
    out: list[dict] = []
    seen_ids: set[str] = set()
    base_clean = base_url.split("#", 1)[0]
    for i, tok in enumerate(tokens):
        if tok[0] != "heading":
            continue
        _, text, href, tag_id = tok
        if text.lower() in _GENERIC_HEADING:
            continue
        ymd, matched = _parse_date(text)
        clean_title = text
        if ymd and matched:
            stripped = _DATE_SEP.sub("", text.replace(matched, "", 1)).strip()
            if stripped:
                clean_title = stripped
        if not ymd and i > 0 and tokens[i - 1][0] == "date":
            ymd = tokens[i - 1][1]
        if not ymd:
            for j in range(i + 1, min(i + 3, len(tokens))):
                if tokens[j][0] == "heading":
                    break
                if tokens[j][0] == "date":
                    ymd = tokens[j][1]
                    break
        if not ymd:
            continue
        if href:
            url = urljoin(base_url, href) if base_url else href
        elif tag_id and base_clean:
            url = f"{base_clean}#{tag_id}"
        else:
            url = base_url
        eid = f"{ymd}:{clean_title.lower()}"
        if eid in seen_ids:
            continue
        seen_ids.add(eid)
        out.append({"id": eid, "title": clean_title, "url": url, "date": ymd})
    return out


def title(new: list) -> str:
    """``Shipped: Version 2.0`` or ``Shipped 3 updates: Version 2.0 and 2 more``."""
    if len(new) == 1:
        return f"Shipped: {_short(new[0]['title'], 70)}"
    first = _short(new[0]["title"], 50)
    rest = len(new) - 1
    if rest == 1:
        second = _short(new[1]["title"], 40)
        return f"Shipped 2 updates: {first} and {second}"
    return f"Shipped {len(new)} updates: {first} and {rest} more"


def _fetch_text(url: str) -> str | None:
    from openleads._http import get_text
    return get_text(url, timeout=10, retries=0)


def _due(db, rows: list, now: float) -> list:
    looked = []
    for r in rows:
        st = db.kv_get(STATE + r["domain"])
        last = float(st.get("ts") or 0) if isinstance(st, dict) else 0.0
        if now - last >= EVERY:
            looked.append((last, r["domain"], r))
    return [r for _, _, r in sorted(looked, key=lambda x: (x[0], x[1]))]


def _changelog_url(db, row: dict, fetch_text, now: float) -> str | None:
    """The changelog URL the homepage links to; ``None`` when the homepage didn't answer."""
    domain = row["domain"]
    cached = db.kv_get(URL_KEY + domain)
    if isinstance(cached, dict) and now - float(cached.get("ts") or 0) < REMEMBER:
        return cached.get("url") or ""
    url = (row.get("website") or "").strip() or f"https://{domain}"
    html = fetch_text(url)
    if html is None:
        return None
    found = find_changelog(html, url)
    db.kv_set(URL_KEY + domain, {"url": found, "ts": now})
    return found


def _read_entries(changelog_url: str, page: str, fetch_text) -> tuple[list[dict], int]:
    """Read entries from ``page`` (RSS/Atom if it is or links one, else dated headings)."""
    queries = 0
    if _looks_like_feed(page):
        entries = parse_feed(page, changelog_url)
        if entries:
            return entries, queries
    feed_url = find_feed(page, changelog_url)
    if feed_url:
        feed_xml = fetch_text(feed_url)
        queries += 1
        if feed_xml:
            entries = parse_feed(feed_xml, feed_url)
            if entries:
                return entries, queries
    return parse_html_entries(page, changelog_url), queries


def check(db, fetch_text=None, domains=None, now: float | None = None,
          budget: int | None = None) -> dict:
    """Look for new changelog/release-notes entries at workspace companies."""
    fetch_text = fetch_text or _fetch_text
    now = time.time() if now is None else now
    budget = budget or BUDGET
    if domains:
        marks = ",".join("?" for _ in domains)
        rows = db.query(f"SELECT domain, name, website FROM accounts WHERE domain IN ({marks}) "
                        "ORDER BY domain", tuple(d.lower() for d in domains))
    else:
        rows = _due(db, db.query("SELECT domain, name, website FROM accounts "
                                 "WHERE domain != ''"), now)
    out = {"checked": 0, "baseline": 0, "no_changelog": 0, "unreachable": 0,
           "signals": 0, "queries": 0}
    for row in rows:
        if out["queries"] >= budget:
            break
        domain = row["domain"].lower()
        changelog_url = _changelog_url(db, row, fetch_text, now)
        if changelog_url is None:
            out["unreachable"] += 1
            continue
        st = db.kv_get(STATE + domain)
        st = st if isinstance(st, dict) else {}
        if not changelog_url:
            out["no_changelog"] += 1
            db.kv_set(STATE + domain, {**st, "ts": now})
            continue
        page = fetch_text(changelog_url)
        out["queries"] += 1
        if page is None:
            out["unreachable"] += 1
            continue
        entries, extra_q = _read_entries(changelog_url, page, fetch_text)
        out["queries"] += extra_q
        ids = {e["id"] for e in entries}
        first = "ids" not in st
        known = set(st.get("ids") or [])
        db.kv_set(STATE + domain, {"url": changelog_url,
                                   "ids": sorted(known | ids)[-KEEP:] if not first else sorted(ids)[-KEEP:],
                                   "ts": now})
        out["checked"] += 1
        if first:
            out["baseline"] += 1
            continue
        new = [e for e in entries if e["id"] not in known
               and (not e["date"] or -FUTURE_SKEW <= now - _ts(e["date"]) < RECENT)]
        if not new:
            continue
        new.sort(key=lambda e: e["date"] or "", reverse=True)
        name = row.get("name") or domain
        text = title(new)
        detail = {"changelog_url": changelog_url, "count": len(new),
                  "entries": [{"title": e["title"], "url": e["url"], "date": e["date"]}
                              for e in new[:SHOWN]]}
        sig = {"kind": "shipping",
               "key": f"shipping:{domain}:{','.join(e['id'] for e in new)[:200]}",
               "domain": domain, "name": name, "title": text, "detail": detail,
               "evidence": new[0]["url"] or changelog_url}
        if signals.record(db, sig, ts=now):
            out["signals"] += 1
            activity.log(db, "account", domain, "signal", text, {"evidence": sig["evidence"]})
    return out
