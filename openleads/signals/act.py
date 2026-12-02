"""
Act on a signal: draft emails to the people you've saved at that company.

    openleads signals draft 12         three emails about signal 12, waiting in Today

Each email is written with the signal as its reason to write ("Saw you're hiring for
Account Executive"), the same fields a workflow's Signal trigger passes on, and waits
in Today's approval queue. Nothing is sent from here. People who opted out, bounced,
are already talking to you, were emailed in the last two weeks or already have an
email waiting are left out, so clicking twice never queues twice.
"""
from __future__ import annotations

import json
import time

LIMIT = 3
RECENT = 14 * 86400
_GONE = ("replied", "bounced", "unsubscribed", "do_not_contact")
_TALKING = ("replied", "interested", "meeting", "customer", "not_interested",
            "do_not_contact", "bad_data")


def _signal(db, signal_id) -> dict:
    try:
        row = db.query_one("SELECT * FROM signals WHERE id=?", (int(signal_id),))
    except (TypeError, ValueError):
        row = None
    if not row:
        raise ValueError(f"no signal {signal_id}: see openleads signals")
    try:
        row["detail"] = json.loads(row.get("detail") or "{}")
    except ValueError:
        row["detail"] = {}
    return row


def _ref(row: dict) -> dict:
    try:
        ref = json.loads(row.get("ref") or "{}")
    except ValueError:
        return {}
    return ref if isinstance(ref, dict) else {}


def waiting_by_signal(db) -> dict:
    """``{signal id: drafts still waiting for approval}``."""
    out: dict = {}
    for r in db.query("SELECT ref FROM drafts WHERE source='signal' AND status='waiting'"):
        sid = _ref(r).get("signal")
        if sid is not None:
            out[sid] = out.get(sid, 0) + 1
    return out


def _skip(db, p: dict, now: float) -> str:
    """Why ``p`` shouldn't get this email, or ``""``."""
    email = (p.get("email") or "").lower()
    if not email or db.is_suppressed(email):
        return "opted out"
    if (p.get("status") or "") in _GONE or (p.get("stage") or "") in _TALKING:
        return "already talking"
    if db.scalar("SELECT 1 FROM touches WHERE email=? AND status='sent' AND ts > ? LIMIT 1",
                 (email, now - RECENT)):
        return "emailed recently"
    return ""


def draft(db, signal_id, limit: int = LIMIT, now: float | None = None) -> dict:
    """Queue up to ``limit`` drafts for the people saved at ``signal_id``'s company,
    best ICP fit first. Returns what was queued and why anyone was left out."""
    from openleads.automate.workflow.nodes import signal_fields
    from openleads.automate.workflow.runtime import lead_dict
    from openleads.models import Draft
    from openleads.outreach import compose
    from openleads.workspace import drafts
    now = time.time() if now is None else now
    sig = _signal(db, signal_id)
    domain = (sig.get("domain") or "").lower()
    name = sig.get("name") or domain or "this place"
    out = {"signal": sig["id"], "name": name, "domain": domain, "queued": [], "already": 0,
           "skipped": 0, "nobody": False, "message": ""}
    people = db.query("SELECT * FROM leads WHERE domain=? OR email LIKE ? "
                      "ORDER BY fit_score DESC, rowid", (domain, f"%@{domain}")) if domain else []
    if not people:
        out["nobody"] = True
        out["message"] = (f"No saved contacts at {domain} yet. Find some first: "
                          f"openleads find -s domains {domain}" if domain else
                          f"{name} has no website on the map, so there's nobody to email yet.")
        return out
    mine = waiting_by_signal(db).get(sig["id"], 0)
    if mine:                                   # a second click: those are still waiting
        out["already"] = mine
        out["message"] = f"Emails about {name} are already waiting for your approval."
        return out
    extra = signal_fields(sig, sig["detail"])
    waiting = {r["email"] for r in db.query("SELECT email FROM drafts WHERE status='waiting'")}
    for p in people:
        if len(out["queued"]) >= max(1, int(limit)):
            break
        email = (p.get("email") or "").lower()
        if email in waiting:
            out["already"] += 1
            continue
        if _skip(db, p, now):
            out["skipped"] += 1
            continue
        lead = lead_dict({**{k: v for k, v in p.items() if k != "data"}, **extra})
        d = compose.draft(lead)
        row = drafts.enqueue(db, Draft(email=email, subject=d.subject, body=d.body,
                                       quality=d.quality or {}),
                             "signal", {"campaign": "signals", "step": 1, "signal": sig["id"]})
        waiting.add(email)
        out["queued"].append({"id": row["id"], "email": email,
                              "name": " ".join(x for x in (p.get("first_name"), p.get("last_name"))
                                               if x) or email})
    n = len(out["queued"])
    if n:
        out["message"] = (f"{n} {'email' if n == 1 else 'emails'} about {name} "
                          f"{'is' if n == 1 else 'are'} waiting for your approval.")
    elif out["already"]:
        out["message"] = f"Emails about {name} are already waiting for your approval."
    else:
        out["message"] = (f"Nobody at {name} to email right now: they opted out, are "
                          "already talking to you, or were emailed in the last two weeks.")
    return out
