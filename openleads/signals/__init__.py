"""
Signals: public, checkable change events, each delivered with its evidence.

A list tells you who exists; a signal tells you who just changed. Every signal
carries the page or record it came from, the same way every email carries its label,
so you can check it before you act on it.

    openleads signals                            what changed recently
    openleads signals stack                      re-check your companies' websites
    openleads signals openings "gyms in Austin"  places new on the map this week

Two kinds today: ``stack`` (a company in your workspace added or removed a tool on its
website) and ``opening`` (a business newly added to OpenStreetMap). Each lives in its
own module with a ``check`` function, so more can be added the way sources are.
"""
from __future__ import annotations

import json
import time

KINDS = {"stack": "Stack change", "opening": "New on the map", "hiring": "Hiring",
         "launch": "New site", "building": "Building",
         "news": "On Hacker News", "shipping": "Shipped", "customer": "New customer"}


def record(db, sig: dict, ts: float | None = None) -> bool:
    """Store one signal. False if its ``key`` was already recorded (no duplicate)."""
    cur = db.execute(
        "INSERT OR IGNORE INTO signals (kind, key, domain, name, title, detail, evidence, ts) "
        "VALUES (?,?,?,?,?,?,?,?)",
        (sig["kind"], sig["key"], sig.get("domain") or "", sig.get("name") or "",
         sig["title"], json.dumps(sig.get("detail") or {}), sig.get("evidence") or "",
         time.time() if ts is None else ts))
    return bool(cur.rowcount)


def _row(r: dict) -> dict:
    try:
        detail = json.loads(r.get("detail") or "{}")
    except ValueError:
        detail = {}
    return {**r, "detail": detail, "seen": bool(r.get("seen")),
            "label": KINDS.get(r["kind"], r["kind"].title())}


def recent(db, limit: int = 50, kind: str = "") -> list:
    """Newest first."""
    where, params = ("WHERE kind=?", (kind,)) if kind else ("", ())
    rows = db.query(f"SELECT * FROM signals {where} ORDER BY ts DESC, id DESC LIMIT ?",
                    (*params, max(1, min(int(limit), 500))))
    return [_row(r) for r in rows]


def for_domain(db, domain: str, limit: int = 10) -> list:
    """One company's signals, newest first."""
    rows = db.query("SELECT * FROM signals WHERE domain=? ORDER BY ts DESC, id DESC LIMIT ?",
                    ((domain or "").lower(), max(1, min(int(limit), 200))))
    return [_row(r) for r in rows]


def unseen(db) -> int:
    return int(db.scalar("SELECT COUNT(*) FROM signals WHERE seen=0", default=0) or 0)


def mark_seen(db) -> int:
    return db.execute("UPDATE signals SET seen=1 WHERE seen=0").rowcount
