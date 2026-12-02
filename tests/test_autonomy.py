"""Earned autonomy: unattended first emails wait for approval until the record earns
sending on its own, and a complaint takes that back."""
import pytest

from openleads.autopilot import autonomy
from openleads.autopilot import constitution as C
from openleads.autopilot import ledger as L
from openleads.db import DB
from openleads.outreach import outreach_txt as ot
from openleads.outreach import replies
from openleads.workspace import activity
from openleads.workspace import drafts as draftsmod

T0 = 1_796_000_000.0

LAW = """
[budget]
emails_per_day = 40

[autonomy]
start = "propose"
earn_after = { sends = 3, bounce_rate_below = 0.1, complaints = 0 }
lose_on = { complaints = 1 }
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
    def write(text=LAW):
        (home / "constitution.toml").write_text(text, encoding="utf-8")
    write()
    return write


@pytest.fixture
def db(tmp_path):
    d = DB(tmp_path / "w.db")
    d.kv_set("approval.default", "off")
    yield d
    d.close()


def sends(db, n, at=T0 + 60):
    for i in range(n):
        L.append(db, "send", "sent", {"email": f"p{i}@x.example"}, now=at + i)


def autonomy_entries(db):
    return [r["summary"] for r in db.query("SELECT summary FROM ledger WHERE action='autonomy' "
                                           "ORDER BY id")]


# --- the rules -------------------------------------------------------------------------- #
def test_the_section_is_read_with_defaults():
    r = C._rules(C.toml_lite.parse('[autonomy]\nstart = "propose"\n'))
    assert r.autonomy == {"start": "propose", "sends": 200, "bounce_rate_below": 0.02,
                          "complaints": 0, "lose_complaints": 1}
    r = C._rules(C.toml_lite.parse(LAW))
    assert r.autonomy["sends"] == 3 and r.autonomy["bounce_rate_below"] == 0.1


@pytest.mark.parametrize("text,said", [
    ('[autonomy]\nstart = "yolo"', 'start should be "propose" or "send"'),
    ('[autonomy]\nearn_after = { sends = -1 }', "sends should be 0 or more"),
    ('[autonomy]\nearn_after = { bounce_rate_below = 2 }', "between 0 and 1"),
    ('[autonomy]\nearn_after = { opens = 5 }', "earn_after can hold"),
    ('[autonomy]\nlose_on = { complaints = 0 }', "complaints should be 1 or more"),
    ('[autonomy]\ntrust = true', "[autonomy] can hold"),
])
def test_mistakes_are_said_plainly(text, said):
    with pytest.raises(ValueError) as e:
        C._rules(C.toml_lite.parse(text))
    assert said in str(e.value)


# --- the state -------------------------------------------------------------------------- #
def test_no_section_leaves_approval_to_the_setting(db, law):
    law("[budget]\nemails_per_day = 5\n")
    assert autonomy.level(db) is None
    assert draftsmod.approval_on(db) is False


def test_it_starts_by_proposing(db, law):
    assert autonomy.level(db, now=T0) == "propose"
    assert draftsmod.approval_on(db) is True              # even with approval off


def test_a_clean_record_earns_sending_on_its_own(db, law):
    autonomy.level(db, now=T0)
    sends(db, 2)
    assert autonomy.level(db, now=T0 + 100) == "propose"
    sends(db, 1, at=T0 + 70)
    assert autonomy.level(db, now=T0 + 100) == "send"
    assert draftsmod.approval_on(db) is False
    entry = autonomy_entries(db)[-1]
    assert entry.startswith("earned: sends on its own (3 sends, 0% bounced, no complaints)")


def test_bounces_hold_it_back(db, law):
    autonomy.level(db, now=T0)
    sends(db, 3)
    activity.log(db, "contact", "p0@x.example", "bounced", "Bounced", ts=T0 + 80)
    assert autonomy.level(db, now=T0 + 100) == "propose"


def test_one_complaint_takes_it_back_and_the_record_starts_again(db, law):
    autonomy.level(db, now=T0)
    sends(db, 3)
    assert autonomy.level(db, now=T0 + 100) == "send"
    L.append(db, "complaint", "a reply said: spam", {"email": "p1@x.example"}, now=T0 + 200)
    assert autonomy.level(db, now=T0 + 300) == "propose"
    assert autonomy_entries(db)[-1].startswith("lost: 1 complaint")
    sends(db, 2, at=T0 + 400)
    assert autonomy.level(db, now=T0 + 500) == "propose"    # the old sends don't count
    sends(db, 1, at=T0 + 600)
    assert autonomy.level(db, now=T0 + 700) == "send"


def test_start_send_trusts_it_until_a_complaint(db, law):
    law(LAW.replace('start = "propose"', 'start = "send"'))
    assert autonomy.level(db, now=T0) == "send"
    L.append(db, "complaint", "a reply said: spam", {}, now=T0 + 10)
    assert autonomy.level(db, now=T0 + 20) == "propose"


def test_an_explicit_approval_setting_still_holds(db, law, set_setting):
    law(LAW.replace('start = "propose"', 'start = "send"'))
    set_setting("approve_first_emails", "on")
    assert draftsmod.approval_on(db) is True


def test_a_broken_file_proposes(db, law):
    law("[autonomy]\nstart = \n")
    assert autonomy.level(db) == "propose" and draftsmod.approval_on(db) is True


# --- complaints ------------------------------------------------------------------------- #
@pytest.mark.parametrize("body,complaint", [
    ("This is spam. How did you get my email?", True),
    ("I never signed up for this, please stop.", True),
    ("Not interested, thanks.", False),
    ("Sounds good, what's the price?", False),
    ("Thanks!\n\nOn Mon, Sam wrote:\n> not spam, promise", False),
])
def test_a_reply_that_calls_it_spam_is_a_complaint(db, body, complaint):
    replies.record(db, "p1@x.example", "Re: hello", body, "<m1@x>", T0)
    rows = db.query("SELECT summary FROM ledger WHERE action='complaint'")
    assert bool(rows) is complaint


def test_erasing_the_person_does_not_erase_the_complaint(db, law):
    from openleads.outreach import glassbox
    autonomy.level(db, now=T0)
    replies.record(db, "p1@x.example", "Re: hello", "Stop spamming me.", "<m1@x>", T0 + 5)
    glassbox.erase(db, "p1@x.example")
    assert db.scalar("SELECT COUNT(*) FROM ledger WHERE action='complaint'") == 1


# --- where it shows ---------------------------------------------------------------------- #
def test_looking_at_the_status_writes_nothing(db, law):
    C.status(db)
    assert db.scalar("SELECT COUNT(*) FROM ledger") == 0


def test_status_says_where_it_stands(db, law):
    autonomy.level(db, now=T0)
    sends(db, 1)
    st = C.status(db)["autonomy"]
    assert st["level"] == "propose"
    assert st["record"] == {"sends": 1, "bounced": 0, "complaints": 0}
    assert st["earn_after"] == {"sends": 3, "bounce_rate_below": 0.1, "complaints": 0}
    assert "1 of 3 sends" in st["plain"]


def test_the_cli_says_where_autonomy_stands(db, law, monkeypatch, capsys):
    from openleads import cli
    monkeypatch.setattr("openleads.db.db_path", lambda: db.path)
    assert cli.main(["constitution"]) == 0
    out = capsys.readouterr().out
    assert "Proposing. First emails from schedules, workflows and sequences wait" in out
    assert "0 of 3 sends" in out


def test_today_says_when_autonomy_changes(db, law):
    from openleads import today
    autonomy.level(db, now=T0)
    sends(db, 3)
    autonomy.level(db, now=T0 + 100)
    said = [h["message"] for h in today._heads_up(db, now=T0 + 200)]
    assert any(m.startswith("Autopilot earned sending first emails on its own: 3 sends")
               for m in said)
    L.append(db, "complaint", "a reply said: spam", {}, now=T0 + 300)
    autonomy.level(db, now=T0 + 400)
    said = [h["message"] for h in today._heads_up(db, now=T0 + 500)]
    assert any(m.startswith("A reply complained") for m in said)


def test_a_complaint_while_proposing_restarts_the_record(db, law):
    autonomy.level(db, now=T0)
    sends(db, 2)
    L.append(db, "complaint", "a reply said: spam", {}, now=T0 + 90)
    assert autonomy.level(db, now=T0 + 100) == "propose"
    assert autonomy_entries(db)[-1].startswith("restarted: 1 complaint")
    sends(db, 3, at=T0 + 200)
    assert autonomy.level(db, now=T0 + 300) == "send"          # it can still be earned


@pytest.mark.parametrize("body,complaint", [
    ("Found this in my spam folder, but yes, keen to chat!", False),
    ("It went to spam, not spam though, happy to talk.", False),
    ("Your email landed in junk. What's the price?", False),
    ("Please stop, this is unsolicited.", True),
    ("This is spam.", True),
])
def test_spam_folders_are_not_complaints(db, body, complaint):
    assert bool(replies.complaint_words("Re: hi", body)) is complaint


def test_someone_who_complains_is_never_emailed_again(db):
    replies.record(db, "p1@x.example", "Re: hello", "Please stop, this is unsolicited.",
                   "<m1@x>", T0)
    assert db.is_suppressed("p1@x.example")
    row = db.query_one("SELECT data FROM activity WHERE kind='reply' AND ref='p1@x.example'")
    import json
    data = json.loads(row["data"])
    assert data["category"] == "unsubscribe" and data["complaint"] == ["unsolicited"]


def test_a_complaint_that_also_escalates_still_reaches_you(db, law):
    law(LAW + '\n[escalate]\nreplies_mentioning = ["lawyer"]\n')
    replies.record(db, "p2@x.example", "Re: hello", "This is spam. My lawyer will hear of it.",
                   "<m2@x>", T0)
    assert db.is_suppressed("p2@x.example")
    import json
    data = json.loads(db.query_one("SELECT data FROM activity WHERE kind='reply' "
                                   "AND ref='p2@x.example'")["data"])
    assert data["category"] == "needs_you"


def test_a_bounce_that_says_spam_is_not_a_complaint(db):
    replies.record(db, "p3@x.example", "Undelivered Mail Returned to Sender",
                   "550 5.7.1 Message rejected as spam by the recipient's server.",
                   "<m3@x>", T0, from_header="MAILER-DAEMON@mx.example")
    assert db.scalar("SELECT COUNT(*) FROM ledger WHERE action='complaint'") == 0
