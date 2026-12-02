"""Autopilot: constitution.toml enforced in the send path, and the hash-chained ledger."""
import json
import re

import pytest

from openleads.autopilot import constitution as C
from openleads.autopilot import ledger as L
from openleads.autopilot import toml_lite
from openleads.db import DB
from openleads.models import Draft
from openleads.outreach import outreach_txt as ot
from openleads.outreach import providers, replies, sender
from openleads.workspace import activity

GOOD = """
# What OpenLeads may send.
[budget]
emails_per_day = 2

[who]
fit_grade_at_least = "B"
countries = ["US", "Canada", 'gb']

[what]
never_say = ["guarantee", "risk-free"]

[escalate]
replies_mentioning = ["price", "legal"]
"""


@pytest.fixture(autouse=True)
def home(tmp_path, monkeypatch):
    monkeypatch.setenv("OPENLEADS_HOME", str(tmp_path))

    def no_file(url, timeout):
        raise ot.NotThere("404")
    monkeypatch.setattr(ot, "_open", no_file)
    return tmp_path


@pytest.fixture
def law(home):
    def write(text=GOOD):
        (home / "constitution.toml").write_text(text, encoding="utf-8")
    return write


@pytest.fixture
def db(tmp_path):
    d = DB(tmp_path / "w.db")
    d.kv_set("approval.default", "off")
    yield d
    d.close()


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


def _lead(db, email, score=80, country="US", **kw):
    db.upsert_lead({"email": email, "name": "Ada Lovelace", "fit_score": score,
                    "country": country, **kw})
    db.execute("UPDATE leads SET fit_score=? WHERE email=?", (score, email))


def _d(email, subject="quick question", body="Hi, a short note about payroll."):
    return Draft(email=email, subject=subject, body=body)


def _send(db, ds, **kw):
    return sender.send_drafts(ds, db=db, cache=None, **kw)


# --- the TOML reader ------------------------------------------------------------------ #
def test_toml_lite_reads_the_starter_and_matches_tomllib():
    data = toml_lite.parse(C.STARTER + re.sub(r"^\[", "[x", GOOD, flags=re.MULTILINE))
    assert data["budget"]["emails_per_day"] == 40
    assert data["xwho"]["countries"] == ["US", "Canada", "gb"]
    tomllib = pytest.importorskip("tomllib")
    mixed = ('a = { b = 1, c = [1, 2.5, "x"] }\n"q.k" = \'lit\'\n'
             '[t.u]\nv = true # note\nw = "tab\\tu\\u00e9"\n'
             'arr = [\n  "one", # first\n  "two",\n]\n')
    for text in (C.STARTER, GOOD, mixed):
        assert toml_lite.parse(text) == tomllib.loads(text)


@pytest.mark.parametrize("text,where", [
    ('a = "open\n', "line 1"),
    ("[budget]\nemails_per_day 40\n", "line 2"),
    ("a = 1\na = 2\n", "line 2"),
    ("when = 2026-12-02\n", "line 1"),
    ("[t]\n[t]\n", "line 2"),
    ("list = [1, 2\n", "line 2"),
])
def test_toml_lite_errors_name_the_line(text, where):
    with pytest.raises(toml_lite.TOMLError, match=where):
        toml_lite.parse(text)


# --- reading the constitution --------------------------------------------------------- #
def test_no_file_means_no_constitution():
    assert C.load() is None


def test_a_good_file_becomes_rules(law):
    law()
    r = C.load()
    assert not r.error
    assert r.emails_per_day == 2 and r.fit_grade == "B"
    assert r.countries == ("CA", "GB", "US") and r.never_say == ("guarantee", "risk-free")
    assert r.escalate == ("legal", "price") and len(r.sha) == 64


@pytest.mark.parametrize("text,says", [
    ("[budget]\nemails_per_dya = 4\n", "emails_per_dya"),
    ("[budget]\nemails_per_day = -1\n", "0 or more"),
    ("[budget]\nemails_per_day = 2.5\n", "whole number"),
    ('[who]\nfit_grade_at_least = "E"\n', "A, B, C or D"),
    ('[who]\ncountries = "US"\n', "list"),
    ('[who]\ncountries = ["Atlantis"]\n', "Atlantis"),
    ('[autonomy]\nstart = "propose"\n', "[autonomy]"),
    ('emails_per_day = 4\n', "section"),
    ('[what]\nnever_say = [""]\n', "empty"),
    ('[budget\n', "line 1"),
])
def test_mistakes_are_errors_not_silence(law, text, says):
    law(text)
    r = C.load()
    assert r.error and says in r.error


def test_a_broken_file_holds_every_email_even_previews(db, law, smtp):
    law("[budget]\nemails_per_dya = 4\n")
    _lead(db, "ada@acme.com")
    [prev] = _send(db, [_d("ada@acme.com")], dry_run=True)
    assert prev.status == "skipped" and "constitution.toml has a mistake" in prev.detail
    [live] = _send(db, [_d("ada@acme.com")], dry_run=False)
    assert live.status == "skipped" and smtp == []


# --- enforcing it --------------------------------------------------------------------- #
def test_without_a_constitution_sending_is_unchanged(db, smtp):
    _lead(db, "ada@acme.com", score=0, country="")
    [r] = _send(db, [_d("ada@acme.com", body="We guarantee results.")], dry_run=False)
    assert r.status == "sent"


def test_fit_grade_holds_cold_first_emails(db, law, smtp):
    law()
    _lead(db, "low@acme.com", score=40)           # C
    _lead(db, "high@acme.com", score=60)          # B
    low, high = _send(db, [_d("low@acme.com"), _d("high@acme.com")], dry_run=True)
    assert low.status == "skipped" and "fit grade C" in low.detail and "B or better" in low.detail
    assert high.status == "preview"


def test_who_doesnt_apply_once_they_have_replied(db, law, smtp):
    law()
    _lead(db, "warm@acme.com", score=0, country="")
    db.execute("UPDATE leads SET status='replied' WHERE email='warm@acme.com'")
    [r] = _send(db, [_d("warm@acme.com")], dry_run=True)
    assert r.status == "preview"


def test_countries(db, law, smtp):
    law()
    _lead(db, "us@acme.com", country="United States")
    _lead(db, "de@acme.com", country="Germany")
    _lead(db, "nowhere@acme.com", country="")
    us, de, nowhere = _send(db, [_d("us@acme.com"), _d("de@acme.com"), _d("nowhere@acme.com")],
                            dry_run=True)
    assert us.status == "preview"
    assert de.status == "skipped" and "Germany" in de.detail and "CA, GB, US" in de.detail
    assert nowhere.status == "skipped" and "country unknown" in nowhere.detail


def test_never_say_holds_any_email_with_the_phrase(db, law, smtp):
    law()
    _lead(db, "ada@acme.com")
    db.execute("UPDATE leads SET status='replied' WHERE email='ada@acme.com'")
    held, fine = _send(db, [_d("ada@acme.com", body="It's totally Risk-Free."),
                            _d("ada@acme.com", body="We guaranteed nothing.")], dry_run=True)
    assert held.status == "skipped" and '"risk-free"' in held.detail
    assert fine.status == "preview"              # whole phrases only: "guaranteed" is fine


def test_the_daily_budget_counts_every_real_send(db, law, smtp):
    law()
    for n in range(4):
        _lead(db, f"p{n}@acme.com")
    res = _send(db, [_d(f"p{n}@acme.com") for n in range(3)], dry_run=False)
    assert [r.status for r in res] == ["sent", "sent", "skipped"]
    assert "budget of 2 emails" in res[2].detail
    [again] = _send(db, [_d("p3@acme.com")], dry_run=False)
    assert again.status == "skipped" and smtp == ["p0@acme.com", "p1@acme.com"]


def test_holds_land_on_the_timeline(db, law, smtp):
    law()
    _lead(db, "low@acme.com", score=10)
    _send(db, [_d("low@acme.com")], dry_run=False)
    [row] = [r for r in activity.timeline(db, "contact", "low@acme.com")
             if r["kind"] == "constitution_hold"]
    assert "fit grade D" in row["summary"]


# --- escalation ----------------------------------------------------------------------- #
def test_a_reply_mentioning_an_escalation_word_hands_the_thread_to_a_person(db, law, smtp):
    law()
    _lead(db, "ada@acme.com")
    out = replies.record(db, "ada@acme.com", "Re: hi", "Not interested unless the PRICE is right.",
                         "<m1@x>", 1000.0)
    assert out["escalated"] == ["price"] and out["category"] == "needs_you"
    [r] = _send(db, [_d("ada@acme.com")], dry_run=True)
    assert r.status == "skipped" and "escalated" in r.detail and '"price"' in r.detail
    replies.mark_done(db, "ada@acme.com", now=2000.0)
    [r] = _send(db, [_d("ada@acme.com")], dry_run=True)
    assert r.status == "preview"


def test_no_constitution_no_escalation(db):
    out = replies.record(db, "ada@acme.com", "Re: hi", "What's the price?", "<m1@x>", 1000.0)
    assert "escalated" not in out


# --- the ledger ----------------------------------------------------------------------- #
def test_the_ledger_chains_and_verifies(db):
    for n in range(3):
        L.append(db, "note", f"entry {n}", {"n": n}, now=1000.0 + n)
    v = L.verify(db)
    assert v["ok"] and v["entries"] == 3 and v["erased"] == 0 and len(v["head"]) == 64
    rows = L.recent(db)
    assert [r["summary"] for r in rows] == ["entry 2", "entry 1", "entry 0"]
    assert rows[0]["actor"] == "you" and rows[0]["detail"] == {"n": 2}


@pytest.mark.parametrize("tamper,says", [
    ("UPDATE ledger SET detail='{\"n\":9}' WHERE id=2", "details were changed"),
    ("UPDATE ledger SET summary='nothing to see' WHERE id=2", "changed after it was written"),
    ("UPDATE ledger SET actor='you' WHERE id=3", "changed after it was written"),
    ("DELETE FROM ledger WHERE id=2", "entry 2 is missing"),
])
def test_tampering_is_caught_at_the_entry(db, tamper, says):
    for n in range(3):
        L.append(db, "note", f"entry {n}", {"n": n}, actor_name="agent")
    db.execute(tamper)
    v = L.verify(db)
    assert not v["ok"] and says in v["problem"] and v["at"] == 2 + ("actor" in tamper)


def test_real_sends_and_holds_are_ledgered_with_who_asked(db, law, smtp):
    law()
    _lead(db, "ok@acme.com")
    _lead(db, "low@acme.com", score=10)
    with L.acting_as("agent"):
        _send(db, [_d("ok@acme.com"), _d("low@acme.com")], dry_run=False)
    _send(db, [_d("ok@acme.com")], dry_run=True)            # previews aren't actions
    rows = L.recent(db)
    kinds = [(r["action"], r["actor"]) for r in rows]
    assert kinds == [("hold", "agent"), ("send", "agent"), ("constitution", "agent")]
    send = rows[1]
    assert send["detail"]["email"] == "ok@acme.com" and len(send["detail"]["body_sha256"]) == 64
    assert "body" not in send["detail"]
    assert rows[2]["detail"]["text"].startswith("\n# What OpenLeads may send.")
    assert L.verify(db)["ok"]


def test_a_changed_constitution_is_ledgered_once(db, law, smtp):
    law()
    _lead(db, "ok@acme.com")
    _send(db, [_d("ok@acme.com")], dry_run=False)
    _send(db, [_d("ok@acme.com")], dry_run=False)
    law(GOOD.replace("emails_per_day = 2", "emails_per_day = 5"))
    _send(db, [_d("ok@acme.com")], dry_run=False)
    laws = [r for r in L.recent(db) if r["action"] == "constitution"]
    assert [r["summary"] for r in laws] == ["constitution.toml changed",
                                            "constitution.toml in force"]


def test_erasing_a_person_blanks_their_details_but_keeps_the_chain(db, law, smtp):
    from openleads.outreach import glassbox
    law()
    _lead(db, "ada@acme.com")
    _lead(db, "bob@acme.com")
    _send(db, [_d("ada@acme.com"), _d("bob@acme.com")], dry_run=False)
    glassbox.erase(db, "ada@acme.com")
    v = L.verify(db)
    assert v["ok"] and v["erased"] == 1
    text = json.dumps(L.recent(db))
    assert "ada@acme.com" not in text and "bob@acme.com" in text


def test_mcp_write_tools_are_ledgered_as_the_agent_and_reads_arent(db, monkeypatch):
    from openleads import mcp
    monkeypatch.setattr("openleads.db.db_path", lambda: db.path)
    mcp.call_tool("search_contacts", {"query": "ada"})
    mcp.call_tool("create_task", {"title": "Call Ada", "contact": "ada@acme.com"})
    [row] = L.recent(db)
    assert row["action"] == "tool" and row["actor"] == "agent"
    assert row["summary"] == "create_task" and row["detail"]["email"] == "ada@acme.com"


def test_get_constitution_tells_an_agent_its_limits(db, law, monkeypatch):
    from openleads import mcp
    monkeypatch.setattr("openleads.db.db_path", lambda: db.path)
    assert mcp.call_tool("get_constitution", {})["in_force"] is False
    law()
    out = mcp.call_tool("get_constitution", {})
    assert out["in_force"] and out["rules"]["emails_per_day"] == 2
    assert out["budget_left_today"] == 2 and out["ledger"]["ok"]
    assert any("fit grade B" in line for line in out["plain"])


# --- the commands --------------------------------------------------------------------- #
def test_cli_init_show_and_verify(home, capsys, monkeypatch, db):
    from openleads import cli
    monkeypatch.setattr("openleads.db.db_path", lambda: db.path)
    assert cli.main(["constitution"]) == 0
    assert "No constitution yet" in capsys.readouterr().out
    assert cli.main(["constitution", "init"]) == 0
    assert (home / "constitution.toml").read_text() == C.STARTER
    assert cli.main(["constitution", "init"]) == 1               # never overwrites
    capsys.readouterr()
    assert cli.main(["constitution"]) == 0
    out = capsys.readouterr().out
    assert "40 emails a day" in out and "fit grade B" in out
    (home / "constitution.toml").write_text("[budget]\nemails_per_dya = 4\n")
    assert cli.main(["constitution"]) == 1
    L.append(db, "note", "one", {})
    assert cli.main(["ledger", "verify"]) == 0
    assert "intact" in capsys.readouterr().out
    db.execute("UPDATE ledger SET summary='two'")
    assert cli.main(["ledger", "verify"]) == 1


def test_scheduled_runs_are_ledgered_as_the_schedule(db):
    from openleads.automate import scheduler
    seen = []
    real = L.append

    def spy(db_, action, summary="", detail=None, actor_name=None, now=None):
        seen.append(actor_name or L.actor())
        return real(db_, action, summary, detail, actor_name, now)
    import unittest.mock as um
    with um.patch.object(L, "append", spy), um.patch.object(
            scheduler, "_tick", lambda **kw: L.append(db, "note", "inside") and {}):
        scheduler.tick(db=db, dry_run=False)
    assert seen == ["schedule"] and L.actor() == "you"


def test_today_says_when_the_constitution_stops_or_holds_sending(db, law):
    from openleads import today
    law("[budget]\nemails_per_dya = 4\n")
    msgs = [h["message"] for h in today.briefing(db)["heads_up"]]
    assert any(m.startswith("Sending is stopped: constitution.toml") for m in msgs)
    law()
    import time as _t
    activity.log(db, "contact", "a@acme.com", "constitution_hold", "fit grade D", {},
                 ts=_t.time())
    msgs = [h["message"] for h in today.briefing(db)["heads_up"]]
    assert "1 email was held by your constitution. Its timeline says why." in msgs


def test_ledger_headlines_read_like_the_app(db, law, smtp):
    law()
    _lead(db, "ok@acme.com")
    _lead(db, "low@acme.com", score=10)
    _send(db, [_d("ok@acme.com", subject="Front desk calls"), _d("low@acme.com")], dry_run=False)
    hold, send = L.recent(db, limit=2)
    assert hold["summary"].startswith("held: fit grade D")
    assert L.headline(hold).startswith("fit grade D") and L.headline(send) == '"Front desk calls"'
