"""
The Commons: an open dataset of company email formats.

A row says a domain uses a format such as ``{first}.{last}``, how many different
people it was seen for, and who reported it. No names and no addresses, ever, and
never a domain where fewer than three different people were seen, so a format can't
single anyone out. Free-mail domains are never included.

    openleads commons export      what this install would share (nothing is sent)
    openleads commons pull        download the dataset; it fills gaps in your own
    openleads commons status      what you have

The dataset is ``commons/formats.csv`` in the OpenLeads repository: plain text,
diffable, forkable. The nightly benchmark adds what it sees. Sharing from installs
comes later, once it can be done without revealing which companies someone looked at
(see docs/commons.md).
"""
from __future__ import annotations

import csv
import io
import re
import time
import urllib.request

from openleads import settings
from openleads.emails.permute import PATTERN_TEMPLATES, is_free_provider

MIN_PEOPLE = 3
SETTING = "commons_url"
PULLED = "commons_pulled"
AUTO = "commons_auto"
TRIED = "commons_tried"
WEEK = 7 * 86400
AUTO_TIMEOUT = 4
DEFAULT_URL = ("https://raw.githubusercontent.com/Samyrrrrrr990/openleads/main/"
               "commons/formats.csv")
HEADER = ("domain", "format", "people", "sources", "updated")
TIMEOUT = 20
MAX_BYTES = 64 * 1024 * 1024
_DOMAIN_RE = re.compile(r"^(?=.{4,253}$)([a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,63}$")
_SOURCE_RE = re.compile(r"^[a-z0-9][a-z0-9 ._-]{0,40}$")


def valid(domain: str, fmt: str, people) -> bool:
    """A row the Commons will hold: a real domain, a known format, three people."""
    try:
        n = int(people)
    except (TypeError, ValueError):
        return False
    d = (domain or "").strip().lower()
    return (bool(_DOMAIN_RE.match(d)) and not is_free_provider(d)
            and fmt in PATTERN_TEMPLATES and n >= MIN_PEOPLE)


# --- what this install would share --------------------------------------------------- #
def _seen(db) -> list:
    return db.query("SELECT domain, pattern, COUNT(DISTINCT who) AS people FROM pattern_seen "
                    "GROUP BY domain, pattern ORDER BY domain, people DESC, pattern")


def export(db) -> list:
    """The rows this install could share: formats seen for three or more different
    people at a company domain. Read-only; nothing leaves the machine."""
    return [{"domain": r["domain"], "format": r["pattern"], "people": int(r["people"])}
            for r in _seen(db) if valid(r["domain"], r["pattern"], r["people"])]


def export_summary(db) -> dict:
    rows = [r for r in _seen(db) if not is_free_provider(r["domain"])]
    domains = {r["domain"] for r in rows}
    shareable = {r["domain"] for r in rows if valid(r["domain"], r["pattern"], r["people"])}
    return {"domains": len(domains), "shareable": len(shareable),
            "too_few_people": len(domains - shareable)}


# --- the dataset file ----------------------------------------------------------------- #
def read(text: str) -> tuple:
    """``(rows, skipped)`` from a dataset CSV. Rows that break the rules are skipped."""
    rows, skipped = [], 0
    for r in csv.DictReader(io.StringIO(text)):
        d = (r.get("domain") or "").strip().lower()
        f = (r.get("format") or "").strip()
        if valid(d, f, r.get("people")):
            rows.append({"domain": d, "format": f, "people": int(r["people"]),
                         "sources": (r.get("sources") or "").strip(),
                         "updated": (r.get("updated") or "").strip()})
        else:
            skipped += 1
    return rows, skipped


def merge(path: str, rows: list, source: str, today: str | None = None) -> dict:
    """Merge ``rows`` from ``source`` into the dataset CSV at ``path`` (created if
    missing). A known row keeps the higher people count and gains the source."""
    today = today or time.strftime("%Y-%m-%d", time.gmtime())
    source = source.strip().lower()
    if not _SOURCE_RE.match(source):
        raise ValueError("a source is a short name, e.g. benchmark")
    try:
        with open(path, encoding="utf-8") as f:
            existing, _ = read(f.read())
    except FileNotFoundError:
        existing = []
    table = {(r["domain"], r["format"]): r for r in existing}
    added = updated = 0
    for r in rows:
        d, fmt = str(r.get("domain") or "").strip().lower(), str(r.get("format") or "")
        if not valid(d, fmt, r.get("people")):
            continue
        n = int(r["people"])
        cur = table.get((d, fmt))
        if cur is None:
            table[(d, fmt)] = {"domain": d, "format": fmt, "people": n, "sources": source,
                               "updated": today}
            added += 1
            continue
        srcs = sorted({s for s in cur["sources"].split(" ") if s} | {source})
        if n > cur["people"] or " ".join(srcs) != cur["sources"]:
            cur.update(people=max(n, cur["people"]), sources=" ".join(srcs), updated=today)
            updated += 1
    with open(path, "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(HEADER)
        for key in sorted(table):
            r = table[key]
            w.writerow([r["domain"], r["format"], r["people"], r["sources"], r["updated"]])
    return {"rows": len(table), "added": added, "updated": updated}


# --- pulling --------------------------------------------------------------------------- #
def url() -> str:
    return str(settings.get(SETTING) or "").strip() or DEFAULT_URL


def _fetch(address: str, timeout: float) -> str:
    from openleads._http import USER_AGENT
    if not address.startswith("https://"):
        with open(address, encoding="utf-8") as f:            # a local copy
            return f.read(MAX_BYTES)
    req = urllib.request.Request(address, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read(MAX_BYTES).decode("utf-8", "replace")


def pull(db, address: str | None = None, timeout: float = TIMEOUT) -> dict:
    """Download the dataset and replace the local copy. On any failure the local copy
    stays as it was and the error is raised."""
    address = address or url()
    rows, skipped = read(_fetch(address, timeout))
    with db._lock:
        conn = db._conn
        conn.execute("DELETE FROM commons_formats")
        conn.executemany("INSERT OR REPLACE INTO commons_formats (domain, pattern, people, "
                         "sources, updated) VALUES (?,?,?,?,?)",
                         [(r["domain"], r["format"], r["people"], r["sources"], r["updated"])
                          for r in rows])
        conn.commit()
    db.kv_set(PULLED, time.strftime("%Y-%m-%d %H:%M"))
    return {"formats": len(rows), "skipped": skipped, "url": address}


def refresh_if_stale(db, now: float | None = None) -> dict | None:
    """Pull once a week when a search starts (``commons_auto``). Quiet and quick: a
    failure keeps what was there and waits another week to try again."""
    if db is None or not settings.get(AUTO):
        return None
    now = time.time() if now is None else now
    try:
        if now - float(db.kv_get(TRIED, 0) or 0) < WEEK:
            return None
        db.kv_set(TRIED, now)
        return pull(db, timeout=AUTO_TIMEOUT)
    except Exception:  # noqa: BLE001 (offline, a bad file, an old workspace: search anyway)
        return None


def formats_for(db, domain: str) -> list:
    """Commons formats for ``domain``, most-seen first (empty before a pull)."""
    rows = db.query("SELECT pattern FROM commons_formats WHERE domain=? "
                    "ORDER BY people DESC, pattern", ((domain or "").lower().strip(),))
    return [r["pattern"] for r in rows]


def status(db) -> dict:
    return {"formats": db.scalar("SELECT COUNT(*) FROM commons_formats", default=0),
            "domains": db.scalar("SELECT COUNT(DISTINCT domain) FROM commons_formats",
                                 default=0),
            "pulled": str(db.kv_get(PULLED, "") or ""), "url": url()}

