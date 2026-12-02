"""outreach.txt in the send path: send_drafts, sequences and the approval queue."""
import pytest

from openleads.db import DB
from openleads.models import Draft
from openleads.outreach import outreach_txt as ot
from openleads.outreach import providers, sender
from openleads.workspace import activity, drafts
from openleads.workspace import sequences as S

FILES = {
    "nocold.co": "Policy: no-cold-email\nExpires: 2099-01-01\n",
    "route.co": "Contact: mailto:vendors@route.co\nExpires: 2099-01-01\n",
    "noseo.co": "Unwanted: SEO\nExpires: 2099-01-01\n",
    "ask.co": "Policy: ask-first\nExpires: 2099-01-01\n",
    "once.co": "Frequency: 1/quarter\nExpires: 2099-01-01\n",
}


@pytest.fixture(autouse=True)
def files(monkeypatch):
    """Serve FILES at https://<domain>/.well-known/outreach.txt; 404 everywhere else."""
    fetched = []

    def fake(url, timeout):
        fetched.append(url)
        host = url.split("/")[2]
        if url.endswith("/.well-known/outreach.txt") and host in FILES:
            return FILES[host]
        raise ot.NotThere("404")
    monkeypatch.setattr(ot, "_open", fake)
    return fetched


@pytest.fixture
def smtp(monkeypatch, set_setting):
    sent = []

    class FakeSMTP:
        def send_message(self, msg):
            sent.append(msg["To"])

        def quit(self):
            pass
    monkeypatch.setattr(providers, "smtp_config",
                        lambda overrides=None: {"user": "me@sender.co", "provider": "custom"})
    monkeypatch.setattr(providers, "connect_smtp", lambda cfg: FakeSMTP())
    set_setting("save_to_sent", "never")
    set_setting("send_delay_min", 0)
    set_setting("send_delay_max", 0)
    return sent


@pytest.fixture
def db(tmp_path):
    d = DB(tmp_path / "w.db")
    d.kv_set("approval.default", "off")
    yield d
    d.close()


def _d(email, subject="quick question", body="Hi, a short note about payroll."):
    return Draft(email=email, subject=subject, body=body)


def _send(db, ds, **kw):
    return sender.send_drafts(ds, db=db, cache=None, **kw)


def test_no_cold_email_holds_live_and_in_preview(db, smtp):
    [prev] = _send(db, [_d("ada@nocold.co")], dry_run=True)
    assert prev.status == "skipped" and prev.detail == "held: nocold.co's outreach.txt says no cold email"
    [live] = _send(db, [_d("ada@nocold.co")], dry_run=False)
    assert live.status == "skipped" and smtp == []
    [row] = [r for r in activity.timeline(db, "contact", "ada@nocold.co") if r["kind"] == "outreach_hold"]
    assert row["data"]["rule"] == "policy" and row["data"]["temporary"] is False


def test_previews_dont_write_the_timeline(db, smtp):
    _send(db, [_d("ada@nocold.co")], dry_run=True)
    assert [r for r in activity.timeline(db, "contact", "ada@nocold.co")
            if r["kind"] == "outreach_hold"] == []


def test_a_domain_without_a_file_sends(db, smtp):
    [res] = _send(db, [_d("ada@plain.co")], dry_run=False)
    assert res.status == "sent" and smtp == ["ada@plain.co"]


def test_contact_routing_holds_people_and_sends_to_the_contact(db, smtp):
    held, ok = _send(db, [_d("ada@route.co"), _d("vendors@route.co")], dry_run=False)
    assert held.status == "skipped" and "vendors@route.co" in held.detail
    assert ok.status == "sent" and smtp == ["vendors@route.co"]
    [row] = [r for r in activity.timeline(db, "contact", "ada@route.co") if r["kind"] == "outreach_hold"]
    assert row["data"]["suggest"] == "vendors@route.co"


def test_unwanted_topics_in_the_email_or_the_pitch_hold(db, smtp, set_setting):
    [a] = _send(db, [_d("ada@noseo.co", body="We'd love to fix your SEO.")], dry_run=False)
    assert a.status == "skipped" and "SEO" in a.detail
    set_setting("sender_context", "We run SEO audits for dentists.")
    [b] = _send(db, [_d("bob@noseo.co", body="Hi Bob, a quick idea.")], dry_run=False)
    assert b.status == "skipped"
    set_setting("sender_context", "Payroll for small teams.")
    [c] = _send(db, [_d("cat@noseo.co", body="Hi Cat, a quick idea.")], dry_run=False)
    assert c.status == "sent"


def test_ask_first_blocks_follow_ups_only(db, smtp):
    [first] = _send(db, [_d("ada@ask.co")], dry_run=False, step=1)
    [second] = _send(db, [_d("ada@ask.co")], dry_run=False, step=2)
    assert first.status == "sent" and second.status == "skipped"
    assert "no follow-ups" in second.detail


def test_frequency_counts_the_whole_domain_and_the_batch(db, smtp, tmp_path):
    a, b = _send(db, [_d("ada@once.co"), _d("bob@once.co")], dry_run=False)
    assert a.status == "sent" and b.status == "skipped"
    assert ot.held_kind(b.detail) == "temporary"
    # A preview of the same batch, on a fresh workspace, says the same thing.
    fresh = DB(tmp_path / "fresh.db")
    try:
        p1, p2 = _send(fresh, [_d("ada@once.co"), _d("bob@once.co")], dry_run=True)
        assert p1.status == "preview" and p2.status == "skipped"
    finally:
        fresh.close()


def test_warm_contacts_are_not_cold(db, smtp):
    db.upsert_lead({"email": "ada@nocold.co", "first_name": "Ada"})
    db.set_status("ada@nocold.co", "replied")
    [res] = _send(db, [_d("ada@nocold.co")], dry_run=False)
    assert res.status == "sent"


def test_suppression_still_comes_first(db, smtp):
    db.suppress("ada@nocold.co", "unsubscribed")
    [res] = _send(db, [_d("ada@nocold.co")], dry_run=False)
    assert res.detail.startswith("suppressed")


def test_the_presend_hook_isnt_asked_about_an_email_already_held(db, smtp, set_setting, tmp_path):
    import sys
    marker = tmp_path / "called"
    hook = tmp_path / "h.py"
    hook.write_text(f"open({str(marker)!r},'w').write('x'); print('{{\"action\": \"send\"}}')")
    set_setting("presend_hook", f"{sys.executable} {hook}")
    [res] = _send(db, [_d("ada@nocold.co")], dry_run=False)
    assert res.status == "skipped" and not marker.exists()


def test_a_batch_looks_each_domain_up_once(db, smtp, files):
    _send(db, [_d("a@plain.co"), _d("b@plain.co"), _d("c@other.co")], dry_run=True)
    # Two paths per domain that has no file, each fetched once.
    assert sorted(set(files)) == sorted(files)


# --- sequences ------------------------------------------------------------------------ #
EMAIL = {"type": "auto_email", "delay_days": 0, "subject": "hi {{first_name}}",
         "body": "Hello {{first_name|there}}, about {{company}}."}


def _enrolled(db, email):
    db.upsert_lead({"email": email, "first_name": "Ada", "organization": "Co", "tier": "safe"})
    s = S.create(db, "Q4", [EMAIL, {**EMAIL, "delay_days": 0}])
    S.set_status(db, s["id"], "active")
    S.enroll(db, s["id"], [email])
    return s


def test_a_lasting_hold_ends_the_sequence_for_that_person(db, smtp):
    _enrolled(db, "ada@nocold.co")
    out = S.process(db, dry_run=False)
    assert out["sent"] == 0 and out["skipped"] == 1 and out["errors"] == 0
    enr = db.query_one("SELECT * FROM enrollments")
    assert enr["status"] == "removed"
    stopped = [r for r in activity.timeline(db, "contact", "ada@nocold.co")
               if r["kind"] == "sequence_stopped"]
    assert stopped and "outreach.txt" in stopped[0]["summary"]


def test_a_frequency_hold_waits_in_the_sequence(db, smtp):
    db.record_touch("someone@once.co", "sent", subject="x")
    _enrolled(db, "ada@once.co")
    out = S.process(db, dry_run=False)
    assert out["sent"] == 0 and out["capped"] == 1 and out["errors"] == 0
    assert db.query_one("SELECT status FROM enrollments")["status"] == "active"


# --- the approval queue ------------------------------------------------------------------ #
def test_approving_a_held_draft_skips_it_with_the_reason(db, smtp):
    row = drafts.enqueue(db, _d("ada@nocold.co"), "ask", {"campaign": "x", "step": 1})
    out = drafts.approve(db, row["id"])
    assert out["status"] == "skipped" and "no cold email" in out["detail"]
    assert smtp == []


def test_approving_a_frequency_held_draft_keeps_it_waiting(db, smtp):
    db.record_touch("someone@once.co", "sent", subject="x")
    row = drafts.enqueue(db, _d("ada@once.co"), "ask", {"campaign": "x", "step": 1})
    out = drafts.approve(db, row["id"])
    assert out["status"] == "error" and ot.TEMPORARY_MARK in out["detail"]
    assert drafts.get(db, row["id"])["status"] == "waiting"


# --- the timeline and Today ------------------------------------------------------------------ #
def test_a_repeated_frequency_hold_is_logged_once_a_day(db, smtp):
    db.record_touch("someone@once.co", "sent", subject="x")
    for _ in range(3):                               # three scheduler runs
        _send(db, [_d("ada@once.co")], dry_run=False)
    rows = [r for r in activity.timeline(db, "contact", "ada@once.co") if r["kind"] == "outreach_hold"]
    assert len(rows) == 1 and rows[0]["data"]["temporary"] is True


def test_today_says_how_many_people_were_held(db, smtp):
    from openleads import today
    _send(db, [_d("ada@nocold.co"), _d("bob@nocold.co")], dry_run=False)
    msgs = [n["message"] for n in today.briefing(db)["heads_up"]]
    assert any(m.startswith("Emails to 2 people were held because their company's outreach.txt")
               for m in msgs), msgs
