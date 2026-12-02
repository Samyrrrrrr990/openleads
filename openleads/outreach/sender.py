"""
The sender — deliverability-first delivery of drafted emails.

Built to protect your domain reputation and stay out of spam:

* **Dry-run by default.** Nothing leaves your machine unless ``dry_run=False``.
* **Suppression-aware.** Never emails anyone bounced/unsubscribed/do-not-contact,
  and never the same person twice (the DB tracks every touch).
* **outreach.txt-aware.** A company's ``/.well-known/outreach.txt`` is followed for
  every cold email, previews included (:mod:`openleads.outreach.outreach_txt`).
* **Warmup-capped.** Honors the daily ramp from :mod:`outreach.deliverability`.
* **Human-paced.** Randomized delays between real sends.
* **Correct headers.** Real ``Message-ID``/``Date``, a one-click ``List-Unsubscribe``
  (mailto) header, and a polite opt-out footer. Plain text, no tracking pixels.
* **One Unsubscribe.** Shared opt-out lists in ``optout_lists`` are checked by hash
  prefix before every email (:mod:`openleads.outreach.optout`).
* **Glass Box.** A cold email ends with how the address was found and why, and that
  "stop" or "erase" is all it takes (:mod:`openleads.outreach.glassbox`).
* **The constitution.** ``constitution.toml`` limits are checked here, under whoever
  asked (:mod:`openleads.autopilot.constitution`), and every real attempt is written to
  the hash-chained ledger (:mod:`openleads.autopilot.ledger`).

Every attempt is logged to :class:`openleads.db.DB` so campaigns are resumable and
reportable.
"""
from __future__ import annotations

import random
import time
from email.message import EmailMessage
from email.utils import formatdate, make_msgid

from openleads import db as dbmod
from openleads import settings
from openleads.autopilot import constitution, ledger
from openleads.models import Draft, SendResult
from openleads.outreach import optout, outreach_txt, presend, providers

OPT_OUT_FOOTER = "\n\nP.S. If this isn't relevant, just reply and I'll leave you be."


def _noop(_):
    pass


def footer_for(db, email: str) -> str:
    """What ends an email to ``email``: the Glass Box notice for a cold email (how the
    address was found, and that "stop" or "erase" works), the plain P.S. otherwise."""
    from openleads.outreach import glassbox
    lead = db.get_lead(email) if db is not None else None
    if lead and glassbox.enabled() and outreach_txt.is_cold(lead):
        return glassbox.notice(lead)
    return OPT_OUT_FOOTER


def build_message(draft: Draft, cfg: dict, add_footer: bool = True,
                  footer: str | None = None) -> EmailMessage:
    """Build a deliverability-friendly plain-text message for one recipient."""
    sender_name = settings.get("sender_name") or cfg.get("user", "")
    from_addr = cfg["user"]
    msg = EmailMessage()
    msg["From"] = f"{sender_name} <{from_addr}>" if sender_name else from_addr
    msg["To"] = draft.email
    msg["Subject"] = draft.subject
    msg["Date"] = formatdate(localtime=True)
    msg["Message-ID"] = make_msgid(domain=from_addr.split("@")[-1] or "localhost")
    # One-click unsubscribe via mailto (RFC 8058-friendly, no web server needed).
    msg["List-Unsubscribe"] = f"<mailto:{from_addr}?subject=unsubscribe>"
    msg["List-Unsubscribe-Post"] = "List-Unsubscribe=One-Click"
    body = draft.body + ((OPT_OUT_FOOTER if footer is None else footer) if add_footer else "")
    msg.set_content(body)
    return msg


def _logged_today(db, email: str, kind: str, summary: str) -> bool:
    """True when the same hold is already on this person's timeline from the last day.
    A frequency hold is retried on every scheduler run; it's logged once a day."""
    if kind != "outreach_hold":
        return False
    import time as _time
    return bool(db.scalar("SELECT 1 FROM activity WHERE ref_type='contact' AND ref=? AND "
                          "kind=? AND ts >= ? AND substr(summary, 1, 40) = substr(?, 1, 40) "
                          "LIMIT 1", (email, kind, _time.time() - 86400, summary), default=0))


def send_drafts(drafts: list[Draft], dry_run: bool = True, db=None,
                campaign: str = "default", overrides: dict | None = None,
                step: int = 1, on_progress=_noop, cache=None) -> list[SendResult]:
    """Send (or preview) a list of drafts. Returns one :class:`SendResult` each.

    Owns the DB lifecycle only if it opens one. Respects suppression, each company's
    outreach.txt and warmup caps; real sends are throttled with randomized human-like
    delays.
    """
    own_db = False
    if db is None:
        db = dbmod.DB()
        own_db = True
    own_cache = cache is None
    if own_cache:
        from openleads.cache.store import Cache
        try:
            cache = Cache()
        except Exception:  # noqa: BLE001 — no cache file: look files up without one
            cache = None
    outreach_txt.prefetch([outreach_txt.domain_of(d.email) for d in drafts], cache=cache)
    pitch = str(settings.get("sender_context") or "")
    shared = optout.registries()
    batch: dict = {}          # domain -> emails this batch has sent (or would send)

    cfg = providers.smtp_config(overrides)
    delay_min = int(settings.get("send_delay_min"))
    delay_max = max(delay_min, int(settings.get("send_delay_max")))
    # Save real sends to the IMAP Sent folder so they show in the user's mail
    # client (Gmail already journals SMTP sends, so 'auto' skips it).
    save_sent = (not dry_run) and providers.should_save_to_sent(cfg.get("provider"))
    imap_cfg = providers.imap_config(overrides) if save_sent else None

    # Warmup budget (real sends only).
    from openleads.outreach.deliverability import warmup_status
    remaining = warmup_status(db)["remaining"] if not dry_run else len(drafts)
    # The constitution: read once per batch; its budget counts every real send today.
    law = constitution.load()
    law_left = law.budget_left(db) if law is not None and not dry_run else None
    if not dry_run:
        constitution.note_version(db, law)

    server = None
    results: list[SendResult] = []
    try:
        if not dry_run:
            server = providers.connect_smtp(cfg)  # raises on bad creds → caller handles

        sent_count = 0
        last_real_index = -1
        for i, d in enumerate(drafts):
            email = (d.email or "").lower().strip()
            reason = db.is_suppressed(email)
            if email and not reason and shared:
                where = optout.listed(email, shared, cache=cache)
                if where:
                    reason = f"on the shared opt-out list at {where}"
            hold, hold_kind, ruling = "", "presend_hold", None
            domain = outreach_txt.domain_of(email)
            if email and not reason and d.subject and d.body:
                ruling = outreach_txt.check_send(db, d, step=step, cache=cache, pitch=pitch,
                                                 already=batch.get(domain, 0))
                if ruling.action == "hold":
                    hold, hold_kind = ruling.reason, "outreach_hold"
            if email and not reason and not hold and law is not None:
                why = law.hold_reason(db, email, d.subject or "", d.body or "",
                                      db.get_lead(email))
                if why:
                    hold, hold_kind = why, "constitution_hold"
            if email and not reason and not hold and d.subject and d.body and not dry_run:
                action, why = presend.check(d, db.get_lead(email), first=step <= 1)
                if action == "hold":
                    hold = why or "held by the pre-send hook"
            if not email:
                res = SendResult(email, "skipped", detail="no recipient address")
            elif reason:
                res = SendResult(email, "skipped", detail=f"suppressed: {reason}")
            elif not d.subject or not d.body:
                res = SendResult(email, "skipped", detail="empty draft")
            elif hold:
                res = SendResult(email, "skipped", detail=f"held: {hold}")
                if not dry_run and not _logged_today(db, email, hold_kind, hold):
                    from openleads.workspace import activity
                    data = {"subject": d.subject, "campaign": campaign, "step": step}
                    if hold_kind == "outreach_hold" and ruling is not None:
                        data.update(rule=ruling.rule, suggest=ruling.suggest,
                                    temporary=ruling.temporary)
                    activity.log(db, "contact", email, hold_kind, hold, data)
            elif not dry_run and law_left is not None and sent_count >= law_left:
                res = SendResult(email, "skipped", detail=(
                    f"the constitution's budget of {law.emails_per_day} emails a day is used up"))
            elif not dry_run and sent_count >= remaining:
                res = SendResult(email, "skipped", detail="daily warmup cap reached")
            elif dry_run:
                res = SendResult(email, "preview")
            else:
                # human-paced gap between consecutive real sends
                if last_real_index >= 0:
                    time.sleep(random.uniform(delay_min, delay_max))
                try:
                    msg = build_message(d, cfg, footer=footer_for(db, email))
                    server.send_message(msg)
                    res = SendResult(email, "sent", message_id=msg["Message-ID"])
                    sent_count += 1
                    last_real_index = i
                    if save_sent:
                        ok, detail = providers.append_to_sent(msg.as_bytes(), cfg=imap_cfg)
                        res.detail = "saved to Sent" if ok else f"not saved to Sent: {detail}"
                except Exception as e:  # noqa: BLE001 — one failure must not abort the batch
                    res = SendResult(email, "error", error=str(e))

            db.record_touch(email, res.status, subject=d.subject, campaign=campaign,
                            step=step, message_id=res.message_id, error=res.error)
            if not dry_run:
                ledger.note_send(db, res, d, campaign=campaign, step=step)
            if res.status == "preview" and outreach_txt.is_cold(db.get_lead(email)):
                batch[domain] = batch.get(domain, 0) + 1     # a real send is in touches
            if res.status == "sent":
                db.set_status(email, dbmod.STATUS_SENT)
            results.append(res)
            on_progress(res)
    finally:
        if server is not None:
            try:
                server.quit()
            except Exception:
                pass
        if own_db:
            db.close()
        if own_cache and cache is not None:
            cache.close()
    return results
