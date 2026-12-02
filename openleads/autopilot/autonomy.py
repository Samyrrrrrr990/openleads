"""
Earned autonomy: unattended first emails wait for approval until the record says
they don't need to.

The constitution's ``[autonomy]`` section decides whether first emails from
schedules, workflows and sequences wait in Today for a person, in place of the
``approve_first_emails`` setting:

* ``propose``: they wait. Once every real send since then adds up to the
  ``earn_after`` record (that many sends, a bounce rate under the line, no more
  complaints than allowed), the level moves to ``send``.
* ``send``: they go out on their own, still inside the budget and every other rule.
  ``lose_on`` complaints put the level back to ``propose`` and the record starts again.

Sends and complaints are counted from the ledger, which an erase can blank but never
shorten, so forgetting a person can't wipe the complaint they made. Every change of
level is itself a ledger entry. A file with a mistake proposes.
"""
from __future__ import annotations

import time

KEY = "autonomy_state"
ACTOR = "constitution"


def record(db, since: float) -> dict:
    """Real sends, bounced people and complaints since ``since`` (seconds)."""
    ms = round(since * 1000)
    sends = int(db.scalar("SELECT COUNT(*) FROM ledger WHERE action='send' AND ts >= ?",
                          (ms,), default=0) or 0)
    complaints = int(db.scalar("SELECT COUNT(*) FROM ledger WHERE action='complaint' "
                               "AND ts >= ?", (ms,), default=0) or 0)
    bounced = int(db.scalar("SELECT COUNT(DISTINCT ref) FROM activity WHERE ref_type='contact' "
                            "AND kind='bounced' AND ts >= ?", (since,), default=0) or 0)
    return {"sends": sends, "bounced": bounced, "complaints": complaints}


def _rate(rec: dict) -> float:
    return rec["bounced"] / rec["sends"] if rec["sends"] else 0.0


def _pct(x: float) -> str:
    p = x * 100
    return f"{p:.0f}%" if p == int(p) else f"{p:.1f}%"


def _complaints(n: int) -> str:
    return "no complaints" if n == 0 else f"{n} complaint" + ("" if n == 1 else "s")


def earned(rec: dict, rules: dict) -> bool:
    return (rec["sends"] >= rules["sends"] and _rate(rec) < rules["bounce_rate_below"]
            and rec["complaints"] <= rules["complaints"])


def _move(db, level: str, now: float, start: str, summary: str, rec: dict) -> dict:
    from openleads.autopilot import ledger
    state = {"level": level, "since": now, "start": start}
    db.kv_set(KEY, state)
    ledger.append(db, "autonomy", summary, {"level": level, "record": rec},
                  actor_name=ACTOR, now=now)
    return state


def state(db, rules=None, now: float | None = None, write: bool = True) -> dict | None:
    """``{level, since, start}`` after any change the record calls for; ``None`` when
    the constitution has no ``[autonomy]`` section. ``write=False`` only looks: the
    level as last recorded, or the starting one."""
    from openleads.autopilot import constitution
    rules = constitution.load() if rules is None else rules
    if rules is None:
        return None
    if rules.error:
        return {"level": "propose", "since": None, "start": "propose", "error": rules.error}
    law = rules.autonomy
    if not law:
        return None
    now = time.time() if now is None else now
    cur = db.kv_get(KEY)
    fresh = not isinstance(cur, dict) or cur.get("start") != law["start"]
    if not write:
        return {"level": law["start"], "since": now, "start": law["start"]} if fresh else cur
    if fresh:
        word = ("starts by proposing: first emails wait for approval" if law["start"] == "propose"
                else "may send on its own from the start")
        return _move(db, law["start"], now, law["start"], f"set: {word}",
                     {"sends": 0, "bounced": 0, "complaints": 0})
    rec = record(db, float(cur.get("since") or 0))
    if cur["level"] == "propose" and earned(rec, law):
        return _move(db, "send", now, law["start"],
                     f"earned: sends on its own ({rec['sends']} sends, {_pct(_rate(rec))} "
                     f"bounced, {_complaints(rec['complaints'])})", rec)
    if cur["level"] == "propose" and rec["complaints"] > law["complaints"]:
        return _move(db, "propose", now, law["start"],
                     f"restarted: {_complaints(rec['complaints'])}; the record starts again", rec)
    if cur["level"] == "send" and rec["complaints"] >= law["lose_complaints"]:
        return _move(db, "propose", now, law["start"],
                     f"lost: {_complaints(rec['complaints'])}; first emails wait for approval "
                     "again", rec)
    return cur


def level(db, rules=None, now: float | None = None) -> str | None:
    """``"propose"``, ``"send"``, or ``None`` when the constitution doesn't say."""
    st = state(db, rules, now)
    return st["level"] if st else None


def status(db, rules) -> dict | None:
    """Where autonomy stands, for people and agents."""
    st = state(db, rules, write=False)
    if st is None:
        return None
    if st.get("error"):
        return {"level": "propose", "plain": "First emails wait for approval until "
                                             "constitution.toml is fixed."}
    law = rules.autonomy
    rec = record(db, float(st.get("since") or 0))
    earn = {k: law[k] for k in ("sends", "bounce_rate_below", "complaints")}
    if st["level"] == "send":
        n = law["lose_complaints"]
        plain = ("Sends first emails on its own, inside the budget. "
                 + ("One complaint" if n == 1 else f"{n} complaints")
                 + " puts them back in your approval queue.")
    else:
        plain = (f"Proposing: first emails from schedules, workflows and sequences wait for "
                 f"your approval. So far {rec['sends']} of {law['sends']} sends, "
                 f"{_pct(_rate(rec))} bounced (under {_pct(law['bounce_rate_below'])} "
                 f"needed), {_complaints(rec['complaints'])}.")
    return {"level": st["level"], "since": st.get("since"), "record": rec,
            "earn_after": earn, "lose_on": {"complaints": law["lose_complaints"]},
            "plain": plain}
