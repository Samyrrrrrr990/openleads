"""
Stack-change signals: a company in your workspace added or removed a tool on its site.

Each check fetches the homepage fresh, detects the technologies on it
(:mod:`openleads.insights.techstack`), and compares them with what the workspace
holds. The first look only records a baseline. A page that can't be fetched, or that
shows no technology at all (a bot wall, a maintenance page), is never read as
"removed everything".
"""
from __future__ import annotations

import time

from openleads import signals
from openleads._concurrency import ordered_map
from openleads.insights import techstack
from openleads.schema import tech_column
from openleads.workspace import activity

WORKERS = 6


def diff(old, new) -> tuple:
    """``(added, removed)``, each sorted."""
    o, n = set(old or ()), set(new or ())
    return sorted(n - o), sorted(o - n)


def _join(names: list) -> str:
    return names[0] if len(names) == 1 else ", ".join(names[:-1]) + " and " + names[-1]


def title(added: list, removed: list) -> str:
    parts = []
    if added:
        parts.append("added " + _join(added))
    if removed:
        parts.append("removed " + _join(removed))
    text = ", ".join(parts)
    return text[:1].upper() + text[1:]


def _fetch(url: str) -> str | None:
    from openleads._http import get_text
    return get_text(url, timeout=10, retries=0)        # fresh, never from the cache


def check(db, fetch=None, domains=None) -> dict:
    """Re-check the homepages of workspace companies (all, or ``domains``)."""
    fetch = fetch or _fetch
    if domains:
        marks = ",".join("?" for _ in domains)
        rows = db.query(f"SELECT domain, name, website, technologies FROM accounts "
                        f"WHERE domain IN ({marks})", tuple(domains))
    else:
        rows = db.query("SELECT domain, name, website, technologies FROM accounts "
                        "ORDER BY domain")

    def look(row):
        url = (row.get("website") or "").strip() or f"https://{row['domain']}"
        try:
            html = fetch(url)
        except Exception:  # noqa: BLE001 (one bad site never stops the run)
            html = None
        return row, url, html

    out = {"checked": 0, "signals": 0, "unreachable": 0}
    for row, url, html in ordered_map(look, rows, WORKERS):
        out["checked"] += 1
        if html is None:
            out["unreachable"] += 1
            continue
        now = sorted(set(techstack.names(html)))
        if not now:
            continue
        before = [t for t in (row.get("technologies") or "").split("|") if t]
        db.execute("UPDATE accounts SET technologies=?, updated=? WHERE domain=?",
                   (tech_column(now), time.time(), row["domain"]))
        if not before:
            continue                                        # the first look: a baseline
        added, removed = diff(before, now)
        if not (added or removed):
            continue
        text = title(added, removed)
        sig = {"kind": "stack", "key": f"stack:{row['domain']}:{'|'.join(now)}",
               "domain": row["domain"], "name": row.get("name") or row["domain"],
               "title": text, "detail": {"added": added, "removed": removed},
               "evidence": url}
        if signals.record(db, sig):
            out["signals"] += 1
            activity.log(db, "account", row["domain"], "signal", text,
                         {"added": added, "removed": removed, "evidence": url})
    return out
