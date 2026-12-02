"""
The ledger: what was sent, held and done, and who asked, in a record that can't be
quietly rewritten.

Every entry carries the hash of the one before it, the way each git commit carries its
parent. ``verify`` walks the chain and names the first entry that was edited, removed
or reordered. What it can't see is entries cut off the end, so ``verify`` prints the
newest hash (the head): note it somewhere else and a shortened ledger shows too.

Personal details sit outside the chain's hash: an entry hashes a fingerprint of its
details, not the details themselves. Erasing a person (Glass Box) blanks their details
and leaves the entry, its time, who asked and what happened, so the chain still checks
and says how many entries were erased.

Who asked comes from :func:`acting_as`: ``you`` by default, ``agent`` for MCP tool
calls, ``schedule`` for scheduled runs.
"""
from __future__ import annotations

import contextlib
import contextvars
import hashlib
import json
import re
import time

GENESIS = "0" * 64
ERASED = '{"erased":true}'
_EMAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
_LONG = 160

_actor: contextvars.ContextVar = contextvars.ContextVar("openleads_actor", default="you")


@contextlib.contextmanager
def acting_as(name: str):
    """Everything ledgered inside the block is recorded as asked for by ``name``."""
    token = _actor.set(name)
    try:
        yield
    finally:
        _actor.reset(token)


def actor() -> str:
    return _actor.get()


def _sha(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _canon(detail) -> str:
    return json.dumps(detail or {}, sort_keys=True, separators=(",", ":"), ensure_ascii=False,
                      default=str)


def _link(prev: str, n: int, ts: int, who: str, action: str, summary: str, dhash: str) -> str:
    return _sha("\n".join((prev, str(n), str(ts), who, action, summary, dhash)))


def append(db, action: str, summary: str = "", detail=None, actor_name: str | None = None,
           now: float | None = None) -> dict:
    """Add one entry at the end of the chain. Safe across processes."""
    text = _canon(detail)
    dhash = _sha(text)
    who = actor_name or actor()
    ts = round((time.time() if now is None else now) * 1000)
    summary = (summary or "")[:300]
    with db.atomic() as conn:
        last = conn.execute("SELECT id, hash FROM ledger ORDER BY id DESC LIMIT 1").fetchone()
        n, prev = (last[0] + 1, last[1]) if last else (1, GENESIS)
        h = _link(prev, n, ts, who, action, summary, dhash)
        conn.execute("INSERT INTO ledger (id, ts, actor, action, summary, detail, detail_hash, "
                     "prev, hash) VALUES (?,?,?,?,?,?,?,?,?)",
                     (n, ts, who, action, summary, text, dhash, prev, h))
    return {"id": n, "hash": h}


def verify(db) -> dict:
    """Walk the chain. ``ok`` with the count and head, or the first entry that's wrong."""
    prev, expect, erased = GENESIS, 1, 0
    rows = db.query("SELECT * FROM ledger ORDER BY id")

    def broken(at: int, problem: str) -> dict:
        return {"ok": False, "entries": len(rows), "erased": erased, "at": at,
                "problem": problem, "head": rows[-1]["hash"] if rows else GENESIS}

    for r in rows:
        if r["id"] != expect:
            return broken(expect, f"entry {expect} is missing")
        if r["prev"] != prev:
            return broken(r["id"], f"entry {r['id']} doesn't follow the one before it")
        if r["detail"] == ERASED:
            erased += 1
        elif _sha(r["detail"]) != r["detail_hash"]:
            return broken(r["id"], f"entry {r['id']}'s details were changed")
        if _link(prev, r["id"], r["ts"], r["actor"], r["action"], r["summary"],
                 r["detail_hash"]) != r["hash"]:
            return broken(r["id"], f"entry {r['id']} was changed after it was written")
        prev, expect = r["hash"], expect + 1
    return {"ok": True, "entries": len(rows), "erased": erased, "head": prev}


def recent(db, limit: int = 50, action: str = "") -> list:
    """Newest first, details as dicts (``{"erased": true}`` once a person is erased)."""
    sql, args = "SELECT * FROM ledger", []
    if action:
        sql += " WHERE action=?"
        args.append(action)
    rows = db.query(sql + " ORDER BY id DESC LIMIT ?", (*args, max(1, int(limit))))
    for r in rows:
        try:
            r["detail"] = json.loads(r["detail"] or "{}")
        except ValueError:
            r["detail"] = {}
        r["ts"] = r["ts"] / 1000.0
    return rows


def headline(row: dict) -> str:
    """What happened past the action word: a send's subject, a tool's name, a hold's reason."""
    detail = row.get("detail") or {}
    if row.get("action") == "send":
        return f'"{detail["subject"]}"' if detail.get("subject") else ""
    if row.get("action") == "tool":
        if "(refused" in (row.get("summary") or ""):
            return row["summary"]
        return detail.get("tool") or row.get("summary") or ""
    return re.sub(r"^(?:held|skipped|failed)(?::\s*)?", "", row.get("summary") or "")


def redact(db, email: str) -> int:
    """Blank the details of every entry about ``email`` (Glass Box erase)."""
    email = (email or "").strip().lower()
    if not email:
        return 0
    with contextlib.suppress(Exception):          # an older workspace may lack the table
        return db.execute("UPDATE ledger SET detail=? WHERE detail != ? AND "
                          "json_extract(detail, '$.email')=?", (ERASED, ERASED, email)).rowcount
    return 0


# --- what gets recorded ------------------------------------------------------------------ #
def note_send(db, result, draft, campaign: str = "", step: int = 1) -> None:
    """One real send attempt: sent, held or failed. The body is kept as a fingerprint."""
    action = {"sent": "send", "error": "error"}.get(result.status, "hold")
    if action == "send":
        summary = "sent"
    elif action == "error":
        summary = f"failed: {result.error or 'unknown error'}"
    else:
        summary = result.detail or "held"          # "held: ...", "suppressed: ...", caps
    body = draft.body or ""
    append(db, action, summary, {
        "email": (result.email or "").lower(), "subject": draft.subject or "",
        "body_sha256": _sha(body), "body_chars": len(body), "campaign": campaign,
        "step": step, "message_id": result.message_id or ""})


def note_tool(name: str, args: dict, error: str = "", refused: bool = False) -> None:
    """An MCP tool call that changes something, or one the constitution refused. Long
    text is kept as a fingerprint."""
    from openleads.db import DB
    safe, email = {}, ""
    for k, v in (args or {}).items():
        if isinstance(v, str) and len(v) > _LONG:
            safe[k] = {"sha256": _sha(v), "chars": len(v)}
            continue
        safe[k] = v
        if not email and isinstance(v, str) and _EMAIL.match(v.strip()):
            email = v.strip().lower()
    detail = {"tool": name, "args": safe, **({"email": email} if email else {}),
              **({"error": error[:300]} if error else {})}
    db = DB()
    try:
        tail = " (refused: not allowed by [agents])" if refused else " (failed)" if error else ""
        append(db, "tool", name + tail, detail)
    finally:
        db.close()
