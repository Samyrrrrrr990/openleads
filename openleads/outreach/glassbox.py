"""
Glass Box: say how you found someone, show them what you keep, erase it when they ask.

A person who gets a cold email can't see where their address came from. GDPR Article
14 says a sender who got it from somewhere else has to tell them, and almost no tool
helps. OpenLeads already records where every address came from (the ``evidence``
label and the resolver's signals), so it can say so in plain words:

* :func:`notice` is a short paragraph at the end of every cold email: how the address
  was found, why this person, and that "stop" or "erase" is all it takes.
* :func:`receipt` is everything kept about one person, and :func:`receipt_text` is
  the same as a reply you can paste when someone asks "where did you get my email?".
* :func:`erase` deletes a person from every table and keeps only a hash of the
  address, so a later search or import can't add them back.

Nothing here needs a server: the notice travels in the email, the receipt goes in a
reply, and "erase" arrives as one.
"""
from __future__ import annotations

import contextlib
import json
import time

from openleads import settings

SETTING = "glass_box"

# What each discovery source means when it handed us the address itself.
SOURCE_WORDS = {
    "github": "on your public GitHub profile",
    "hn": "in your post on Hacker News",
    "pypi": "in your package's details on PyPI",
    "huggingface": "on your Hugging Face profile",
    "producthunt": "on Product Hunt",
    "yc": "on your Y Combinator company page",
    "local": "in a public business listing",
    "npi": "in the public NPI registry",
}
IMPORTED = {"import", "csv", "crm", "hubspot", "pipedrive", "salesforce"}
BY_HAND = {"manual", "ask", "you"}

KEPT_FIELDS = (("name", "Name"), ("email", "Email"), ("title", "Title"),
               ("organization", "Company"), ("phone", "Phone"), ("linkedin_url", "LinkedIn"),
               ("website", "Website"), ("place", "Location"), ("stage", "Stage"))


def _data(lead: dict) -> dict:
    """A DB row's ``data`` JSON merged under its columns (a plain lead dict passes)."""
    raw = lead.get("data")
    try:
        extra = json.loads(raw) if isinstance(raw, str) and raw else {}
    except ValueError:
        extra = {}
    return {**extra, **{k: v for k, v in lead.items() if k != "data" and v not in (None, "")}}


def _domain(lead: dict) -> str:
    email = str(lead.get("email") or "")
    return (lead.get("domain") or (email.split("@", 1)[1] if "@" in email else "")).lower()


def how_found(lead: dict) -> str:
    """Where the address came from, as a clause: "your address is published on ..."."""
    lead = _data(lead)
    s = lead.get("signals") or {}
    src = str(lead.get("source") or "").lower()
    domain = _domain(lead) or "their site"
    found_on = str(s.get("found_on") or "")
    if src == "outreach.txt":
        return f"{domain}'s outreach.txt lists this address for cold email"
    if s.get("groundtruth_exact"):
        if found_on == "github":
            return "your address is in your public GitHub commits"
        if found_on == "source" and src in SOURCE_WORDS:
            return f"your address is {SOURCE_WORDS[src]}"
        if found_on and found_on not in ("source", "github"):
            return f"your address is published on {found_on}"
        if src in SOURCE_WORDS:
            return f"your address is {SOURCE_WORDS[src]}"
        return f"your address is published on {domain}'s public pages"
    if src in IMPORTED:
        return "your address was in a contact list I imported"
    if src in BY_HAND:
        return "I had your address saved in my contacts"
    if s.get("smtp_verified") and not s.get("catch_all"):
        return f"I built your address from your name, and {domain}'s mail server confirmed it"
    if s.get("observed_pattern"):
        return f"I built your address from the format other people at {domain} use"
    return (f"I guessed your address from the most common format at {domain}, "
            "so sorry if it reached the wrong person")


def why_you(lead: dict) -> str:
    """Why this person, in their terms: their role, or their company."""
    lead = _data(lead)
    title = " ".join(str(lead.get("title") or "").split())
    org = " ".join(str(lead.get("organization") or "").split())
    if title and org:
        return f"you're {title} at {org}"
    if title:
        return f"you're {title}"
    if org:
        return f"{org} looks like a fit for what I do"
    return ""


def notice(lead: dict) -> str:
    """The paragraph that ends a cold email (a signature block, so replies drop it)."""
    why = why_you(lead)
    first = (f"{why}, and " if why else "") + how_found(lead)
    return ("\n\n-- \nWhy you're getting this: " + first + ". Reply \"stop\" and I won't "
            "write again, or \"erase\" and I'll delete everything I have about you.")


def enabled() -> bool:
    return bool(settings.get(SETTING))


def preview_footer(db, email: str) -> str:
    """The footer a draft to ``email`` would go out with, for showing before approval."""
    from openleads.outreach.sender import footer_for
    return footer_for(db, email)


# --- the receipt ---------------------------------------------------------------------- #
def _day(ts) -> str:
    try:
        t = time.localtime(float(ts))
    except (TypeError, ValueError, OSError, OverflowError):
        return ""
    return f"{t.tm_mday} {time.strftime('%b %Y', t)}"


def receipt(db, email: str) -> dict | None:
    """Everything kept about one person, how it was found and why. ``None`` if unknown."""
    from openleads.workspace import scoring
    email = (email or "").lower().strip()
    row = db.get_lead(email)
    if not row:
        return None
    lead = _data(row)
    techs, wanted = scoring.account_context(db, [_domain(lead)])
    _, parts = scoring.explain(lead, scoring.get_model(db), techs.get(_domain(lead)),
                               wanted.get(_domain(lead)))
    place = ", ".join(str(lead.get(k)) for k in ("city", "state", "country") if lead.get(k))
    name = lead.get("name") or " ".join(
        str(lead.get(k) or "") for k in ("first_name", "last_name")).strip()
    from openleads.workspace.stages import label as stage_label
    stage = stage_label(lead["stage"]) if lead.get("stage") else ""
    values = {**lead, "name": name, "place": place, "stage": stage}
    kept = [{"field": label, "value": str(values[key])}
            for key, label in KEPT_FIELDS if values.get(key)]
    sent = db.query("SELECT subject, ts FROM touches WHERE email=? AND status='sent' "
                    "ORDER BY ts", (email,))
    tags = [r["tag"] for r in db.query("SELECT tag FROM contact_tags WHERE email=? "
                                       "ORDER BY tag", (email,))]
    lists = [r["name"] for r in db.query(
        "SELECT li.name FROM list_members m JOIN lists li ON li.id = m.list_id "
        "WHERE m.ref=? ORDER BY li.name", (email,))]
    return {
        "email": email,
        "name": name,
        "found": {"how": how_found(lead), "evidence": lead.get("evidence") or "",
                  "source": lead.get("source") or "", "first_seen": _day(lead.get("created"))},
        "why": {"you": why_you(lead), "fit_score": lead.get("fit_score") or 0,
                "reasons": [{"reason": r, "points": p} for r, p in parts]},
        "kept": kept,
        "emails": [{"subject": r["subject"] or "", "date": _day(r["ts"])} for r in sent],
        "tags": tags,
        "lists": lists,
        "notes": db.scalar("SELECT COUNT(*) FROM notes WHERE ref_type='contact' AND ref=?",
                           (email,), default=0),
        "suppressed": db.is_suppressed(email) or "",
    }


def receipt_text(r: dict) -> str:
    """The receipt as a reply: plain words, nothing internal."""
    lines = ["Here's everything I have about you, and how I got it.", ""]
    seen = f" (first seen {r['found']['first_seen']})" if r["found"].get("first_seen") else ""
    lines.append(f"How I found you: {r['found']['how']}{seen}.")
    if r["why"].get("you"):
        lines.append(f"Why I wrote: {r['why']['you']}.")
    lines += ["", "What I keep:"]
    lines += [f"  {k['field']}: {k['value']}" for k in r["kept"]]
    if r["emails"]:
        n = len(r["emails"])
        lines.append(f"Emails I've sent you: {n} (last on {r['emails'][-1]['date']})")
    if r["notes"]:
        lines.append(f"Notes about you: {r['notes']}")
    if r["tags"] or r["lists"]:
        lines.append("Labels: " + ", ".join(r["tags"] + r["lists"]))
    lines += ["", "Reply \"erase\" and I'll delete all of it and won't add you again."]
    return "\n".join(lines)


def answers_how(text: str) -> bool:
    """True for "where did you get my email?" and its cousins."""
    t = " ".join((text or "").lower().replace("’", "'").split())
    asks = ("where did you get", "how did you get", "how did you find", "where did you find",
            "where'd you get", "how'd you get", "who gave you")
    about = ("email", "address", "my details", "my info", "my data", "my contact", "me")
    return any(a in t for a in asks) and any(b in t for b in about)


# --- erase ---------------------------------------------------------------------------- #
def erase(db, email: str, reason: str = "erased at their request") -> dict:
    """Delete everything about ``email`` and refuse it from now on.

    Every row that names the person goes: the contact, tags, list memberships, notes,
    timeline, tasks, drafts, sequence enrollments and the send log. Deals keep their
    numbers but lose the contact; ledger entries keep their place in the chain but lose
    their details. What stays is a SHA-256 of the address in the
    suppression list, which is enough to say no if a search finds them again.
    """
    from openleads.db import tombstone
    from openleads.workspace import activity
    email = (email or "").lower().strip()
    domain = email.split("@", 1)[1] if "@" in email else ""
    removed: dict = {}
    steps = (
        ("contact", "DELETE FROM leads WHERE email=?"),
        ("tags", "DELETE FROM contact_tags WHERE email=?"),
        ("lists", "DELETE FROM list_members WHERE ref=?"),
        ("notes", "DELETE FROM notes WHERE ref_type='contact' AND ref=?"),
        ("timeline", "DELETE FROM activity WHERE ref_type='contact' AND ref=?"),
        ("tasks", "DELETE FROM tasks WHERE contact=?"),
        ("drafts", "DELETE FROM drafts WHERE email=?"),
        ("sequences", "DELETE FROM enrollments WHERE email=?"),
        ("emails", "DELETE FROM touches WHERE email=?"),
        ("known", "DELETE FROM known WHERE email=?"),
        ("deals", "UPDATE deals SET contact='' WHERE contact=?"),
        ("suppression", "DELETE FROM suppression WHERE email=?"),
    )
    for key, sql in steps:
        try:
            removed[key] = db.execute(sql, (email,)).rowcount
        except Exception:  # noqa: BLE001 (an older workspace may lack a table)
            removed[key] = 0
    # The Commons counts different people per format by a short hash: drop theirs.
    from openleads.emails.patterns import seen_id
    local, _, at = email.partition("@")
    with contextlib.suppress(Exception):  # an older workspace may lack the table
        db.execute("DELETE FROM pattern_seen WHERE domain=? AND who=?", (at, seen_id(local)))
    db.execute("INSERT OR REPLACE INTO suppression (email, reason, ts) VALUES (?,?,?)",
               (tombstone(email), reason, time.time()))
    # The ledger keeps its entries (the chain must still check) but not their details.
    from openleads.autopilot import ledger
    removed["ledger"] = ledger.redact(db, email)
    with contextlib.suppress(Exception):
        ledger.append(db, "erase", "Erased a contact at their request",
                      {"ledger_entries_blanked": removed["ledger"]})
    if domain:
        activity.log(db, "account", domain, "erased", "Erased a contact at their request", {})
    return {"erased": True, "removed": removed}
