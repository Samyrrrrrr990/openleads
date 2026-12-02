"""
Replies: keep what people wrote, sort it, and know when you've answered.

:func:`openleads.outreach.inbox.scan` calls :func:`record` for every reply from a
known contact. The reply is kept on the contact's timeline (activity ``reply``,
with the subject, a snippet of the new text, a category and the Message-ID), so
Today can show it and nothing is stored twice.

Rules sort bounce, out of office and unsubscribe (which suppresses the address).
The rest is "needs you" or "not interested" by simple phrases. A model you picked
(:mod:`openleads.ai`) can raise a reply to "needs you" and suggest a short answer;
when it thinks a reply is a no, the reply still waits, labelled "looks like a no". A reply stops waiting once you've
answered it (a later email to that address, or your reply found in the Sent
folder), marked it done, or snoozed it.
"""
from __future__ import annotations

import contextlib
import html
import re
import time

from openleads.workspace import activity

CATEGORIES = ("needs_you", "not_interested", "erase", "unsubscribe", "out_of_office", "bounce")

_OOO_SUBJECT = ("automatic reply", "auto:", "autoreply", "auto-reply", "out of office")
_OOO_BODY = ("out of office", "out of the office", "on leave", "away until",
             "limited access to email", "currently away", "on vacation")
_UNSUB = ("unsubscribe", "remove me", "take me off", "stop emailing", "stop contacting",
          "do not contact", "don't contact", "don't email", "do not email")
_ERASE = ("erase", "delete my data", "delete my information", "delete my details",
          "delete my info", "delete everything you have", "remove my data",
          "remove my information", "remove my details", "forget me", "right to erasure",
          "right to be forgotten")
_ONE_WORD_STOP = {"stop", "unsubscribe", "remove", "remove me", "stop please", "please stop"}
_NOT_INTERESTED = ("not interested", "no thanks", "no thank you", "not a fit",
                   "we're all set", "we are all set", "not a good fit")
_WROTE_RE = re.compile(r"^\s*on .{4,200}wrote:\s*$", re.I)
_TAG_RE = re.compile(r"<[^>]+>")


def new_text(body: str) -> str:
    """The part of a reply the person just wrote: no quoted history, no signature."""
    out = []
    for line in (body or "").replace("\r\n", "\n").split("\n"):
        if line.rstrip() in ("--", "-- ") or _WROTE_RE.match(line):
            break
        if line.lstrip().startswith(">"):
            continue
        out.append(line)
    return "\n".join(out).strip()


def html_text(markup: str) -> str:
    text = re.sub(r"(?i)<br\s*/?>|</p>|</div>", "\n", markup or "")
    return html.unescape(_TAG_RE.sub("", text)).strip()


def snippet(body: str, limit: int = 200) -> str:
    text = " ".join(new_text(body).split())
    return text if len(text) <= limit else text[: limit - 1].rstrip() + "…"


def classify(subject: str, body: str, from_header: str = "") -> str:
    from openleads.outreach.inbox import is_bounce
    if from_header and is_bounce(from_header, subject or ""):
        return "bounce"
    subj = (subject or "").strip().lower()
    text = new_text(body).lower().replace("’", "'")
    if subj.startswith(_OOO_SUBJECT) or any(p in text for p in _OOO_BODY):
        return "out_of_office"
    if any(p in text for p in _ERASE):
        return "erase"
    if any(p in text for p in _UNSUB) or text.strip(" .!\n") in _ONE_WORD_STOP:
        return "unsubscribe"
    if any(p in text for p in _NOT_INTERESTED):
        return "not_interested"
    return "needs_you"


_MODEL_SYSTEM = (
    "You sort one reply to a cold email for the person who sent the email. Answer with ONE "
    'JSON object: {"category": "needs_you" | "not_interested", "suggestion": str}.\n'
    "needs_you = they asked something, want a call, want more, or might be interested. "
    "not_interested = a polite or soft no, already have a solution, wrong person with no "
    "pointer. suggestion: for needs_you only, a short plain-text answer the sender could "
    "send (under 70 words, no greeting or sign-off, no facts or prices you weren't given; "
    'say "I\'ll check" instead). Empty for not_interested.')


_BUDGET = [None]       # model calls left in this scan (None = no limit)


@contextlib.contextmanager
def model_budget(n: int | None):
    """At most ``n`` replies sorted by the model inside the block (the rest use rules)."""
    saved = _BUDGET[0]
    _BUDGET[0] = n
    try:
        yield
    finally:
        _BUDGET[0] = saved


def _model_sort(subject: str, body: str) -> dict | None:
    """``{category, suggestion, sorted_by}`` from the model you picked, or None."""
    from openleads import ai, settings
    if _BUDGET[0] is not None and _BUDGET[0] <= 0:
        return None
    m = ai.chosen()
    if m is None:
        return None
    if _BUDGET[0] is not None:
        _BUDGET[0] -= 1
    sender = {k: settings.get(k) or "" for k in ("sender_name", "sender_org", "sender_context")}
    user = (f"What the sender offers: {sender['sender_context'] or 'not given'}\n"
            f"Subject: {subject or ''}\n\nTheir reply:\n{new_text(body)[:3000]}")
    try:
        out = ai.parse_json(ai.chat([{"role": "system", "content": _MODEL_SYSTEM},
                                     {"role": "user", "content": user}], m,
                                    max_tokens=300, temperature=0.2, untrusted=True,
                                    timeout=ai.SHORT_JOB))
    except ai.AIError:
        return None
    category = str(out.get("category") or "")
    if category not in ("needs_you", "not_interested"):
        return None
    suggestion = ""
    if category == "needs_you":
        from openleads.outreach.compose import clean_dashes
        suggestion = " ".join(clean_dashes(str(out.get("suggestion") or "")).split())[:600]
    return {"category": category, "suggestion": suggestion,
            "sorted_by": f"{m.provider}:{m.model}" if m.model else m.provider}


def _norm(email: str) -> str:
    return (email or "").strip().lower()


def record(db, email: str, subject: str, body: str, message_id: str, received: float,
           from_header: str = "") -> dict | None:
    """Keep one reply on the contact's timeline. ``None`` if it's already there."""
    email = _norm(email)
    if message_id and db.scalar(
            "SELECT 1 FROM activity WHERE ref_type='contact' AND ref=? AND kind='reply' "
            "AND json_extract(data, '$.message_id')=?", (email, message_id)):
        return None
    category = classify(subject, body, from_header)
    data = {"subject": subject or "", "snippet": snippet(body), "category": category,
            "message_id": message_id or "", "received": float(received)}
    if category in ("needs_you", "not_interested"):
        sorted_ = _model_sort(subject, body)
        if sorted_ and sorted_["category"] == "needs_you":
            category = "needs_you"                 # the model may raise a reply...
            data.update(sorted_)
        elif sorted_ and category == "needs_you":
            # ...but never hide one: a model mistake must not drop a hot lead.
            data.update(likely_no=True, suggestion="", sorted_by=sorted_["sorted_by"])
        data["category"] = category
    if category in ("needs_you", "not_interested"):
        _escalate(subject, body, data)
        category = data["category"]
    # Someone who calls the email spam or unsolicited never gets another one. Only a
    # person's reply counts: a bounce that says "rejected as spam" is a mail server.
    words = complaint_words(subject, body) if category in HUMAN else []
    if words:
        data["complaint"] = words
        if category in ("needs_you", "not_interested") and not data.get("escalated"):
            category = data["category"] = "unsubscribe"
    if category == "needs_you":
        _suggest_receipt(db, email, body, data)
    activity.log(db, "contact", email, "reply", data["snippet"] or subject or "", data,
                 ts=float(received))
    if words:
        _note_complaint(db, email, words)
    if category == "unsubscribe":
        db.suppress(email, "called the email spam or unsolicited" if words
                    else "asked to unsubscribe")
    elif words and category != "erase":
        db.suppress(email, "called the email spam or unsolicited")
    if category == "erase":
        _ask_to_erase(db, email)
    if category != "needs_you":
        _close_reply_task(db, email)        # nothing to answer: no "Reply to <name>" task
    return {"email": email, **data}


_COMPLAINT = ("spam", "spamming", "spammer", "spammy", "unsolicited", "report you",
              "reported you", "reporting you", "reported this", "reporting this",
              "never signed up", "never subscribed", "never opted in", "did not consent",
              "didn't consent", "never consented", "harassment", "harassing")


HUMAN = ("needs_you", "not_interested", "unsubscribe", "erase")
# "Found you in my spam folder" is not a complaint, and can be a hot lead.
_NOT_A_COMPLAINT = re.compile(
    r"\b(?:in|to|into|from|out of|via|through)\s+(?:my|the|your|our|their)?\s*(?:spam|junk)"
    r"(?:\s+(?:folder|box|filters?|tab|bin))?\b|\b(?:spam|junk)\s+(?:folder|box|filters?|tab|bin)\b"
    r"|\bnot\s+(?:a\s+)?spam\b", re.I)


def complaint_words(subject: str, body: str) -> list:
    """Words in the new part of a reply that call the email spam or unsolicited."""
    from openleads.autopilot.constitution import mentions
    subject = re.sub(r"^\s*(?:re|fwd?)\s*:\s*", "", subject or "", flags=re.I)
    text = _NOT_A_COMPLAINT.sub(" ", f"{subject}\n{new_text(body)}")
    return mentions(text, _COMPLAINT)


def _note_complaint(db, email: str, words: list) -> None:
    """A complaint goes in the ledger, where an erase can blank who but not that."""
    from openleads.autopilot import ledger
    ledger.append(db, "complaint", "a reply said: " + ", ".join(words),
                  {"email": email, "words": words})


def _escalate(subject: str, body: str, data: dict) -> None:
    """A reply that mentions a constitution escalation word goes to a person: it's raised
    to needs_you (never hidden) and the sender holds this contact until it's handled."""
    from openleads.autopilot import constitution
    words = constitution.escalations(subject, new_text(body))
    if words:
        data.update(escalated=words, category="needs_you")


def _suggest_receipt(db, email: str, body: str, data: dict) -> None:
    """"Where did you get my email?" gets the receipt as a ready reply."""
    from openleads.outreach import glassbox
    if not glassbox.answers_how(new_text(body)):
        return
    r = glassbox.receipt(db, email)
    if r:
        data.update(suggestion=glassbox.receipt_text(r), sorted_by="glass box")


def _ask_to_erase(db, email: str) -> None:
    """Stop all email now; erasing is one click in Today, so a misread reply can't
    delete someone by itself."""
    from openleads.workspace import tasks
    db.suppress(email, "asked to be erased")
    lead = db.get_lead(email) or {}
    who = (lead.get("name") or " ".join(
        x for x in (lead.get("first_name"), lead.get("last_name")) if x) or email).strip()
    if not db.scalar("SELECT 1 FROM tasks WHERE contact=? AND status='open' AND "
                     "title LIKE 'Erase %'", (email,)):
        tasks.create(db, f"Erase {who}'s data (they asked)", contact=email, priority="high",
                     note="They replied asking you to delete what you have about them. "
                          "Open them and choose Erase.")


def _close_reply_task(db, email: str) -> None:
    """The automatic "Reply to <name>" task is the same job as the reply: close it too."""
    from openleads.workspace import tasks
    for row in db.query("SELECT id FROM tasks WHERE contact=? AND status='open' "
                        "AND title LIKE 'Reply to %'", (email,)):
        tasks.complete(db, row["id"])


def mark_answered(db, email: str, when: float) -> None:
    email = _norm(email)
    _close_reply_task(db, email)
    if not db.scalar("SELECT 1 FROM activity WHERE ref_type='contact' AND ref=? "
                     "AND kind='you_replied' AND ts=?", (email, float(when))):
        activity.log(db, "contact", email, "you_replied", "You replied", ts=float(when))


def mark_done(db, email: str, now: float | None = None) -> None:
    _close_reply_task(db, _norm(email))
    activity.log(db, "contact", _norm(email), "reply_done", "Marked handled",
                 ts=time.time() if now is None else float(now))


def waiting(db, now: float | None = None) -> list:
    """Replies that still need you, oldest first: the latest one per contact."""
    import json
    now = time.time() if now is None else now
    rows = db.query(
        "SELECT a.ref AS email, a.data, a.ts FROM activity a "
        "WHERE a.ref_type='contact' AND a.kind='reply' AND a.ts = ("
        "  SELECT MAX(b.ts) FROM activity b WHERE b.ref_type='contact' AND b.ref=a.ref "
        "  AND b.kind='reply') ORDER BY a.ts ASC, a.id ASC")
    out = []
    for r in rows:
        try:
            data = json.loads(r["data"] or "{}")
        except ValueError:
            data = {}
        if data.get("category") != "needs_you":
            continue
        email, ts = r["email"], float(r["ts"])
        handled = db.scalar(
            "SELECT 1 FROM activity WHERE ref_type='contact' AND ref=? "
            "AND kind IN ('you_replied', 'reply_done') AND ts > ? "
            "UNION SELECT 1 FROM touches WHERE email=? AND status='sent' AND ts > ?",
            (email, ts, email, ts))
        if handled:
            continue
        if float(db.kv_get(f"snooze.reply.{email}", 0) or 0) > now:
            continue
        lead = db.get_lead(email) or {}
        out.append({"email": email, "name": lead.get("name") or "",
                    "organization": lead.get("organization") or "",
                    "subject": data.get("subject", ""), "snippet": data.get("snippet", ""),
                    "suggestion": data.get("suggestion", ""),
                    "likely_no": bool(data.get("likely_no")),
                    "received": ts, "message_id": data.get("message_id", "")})
    return out
