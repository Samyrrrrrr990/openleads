"""Glass Box: every cold email says how the address was found, replies of "stop" and
"erase" are honored, and a receipt shows a person everything kept about them."""
import json

import pytest

from openleads import db as dbmod
from openleads.db import DB
from openleads.models import Draft
from openleads.outreach import glassbox as gb
from openleads.outreach import replies, sender
from openleads.workspace import people


@pytest.fixture
def db(tmp_path, monkeypatch):
    monkeypatch.setenv("OPENLEADS_HOME", str(tmp_path))
    d = DB(path=str(tmp_path / "ol.db"))
    yield d
    d.close()


def _lead(email="jane@acme.example", **kw):
    base = {"email": email, "first_name": "Jane", "last_name": "Doe",
            "title": "VP of Finance", "organization": "Acme", "tier": "safe",
            "source": "t", "signals": {}}
    base.update(kw)
    return base


# --- how the address was found ------------------------------------------------------ #
@pytest.mark.parametrize("lead, words", [
    (_lead(signals={"groundtruth_exact": True, "found_on": "acme.example/team"}),
     "your address is published on acme.example/team"),
    (_lead(signals={"groundtruth_exact": True, "found_on": "github"}),
     "your address is in your public GitHub commits"),
    (_lead(source="hn", signals={"groundtruth_exact": True, "found_on": "source"}),
     "your address is in your post on Hacker News"),
    (_lead(source="outreach.txt"),
     "acme.example's outreach.txt lists this address for cold email"),
    (_lead(source="import"), "your address was in a contact list I imported"),
    (_lead(source="manual"), "I had your address saved in my contacts"),
    (_lead(signals={"smtp_verified": True}),
     "I built your address from your name, and acme.example's mail server confirmed it"),
    (_lead(signals={"observed_pattern": True}),
     "I built your address from the format other people at acme.example use"),
    (_lead(), ("I guessed your address from the most common format at acme.example, "
               "so sorry if it reached the wrong person")),
])
def test_how_found_says_it_plainly(lead, words):
    assert gb.how_found(lead) == words


def test_a_catch_all_server_proves_nothing():
    lead = _lead(signals={"smtp_verified": True, "catch_all": True})
    assert gb.how_found(lead).startswith("I guessed your address")


def test_an_older_published_lead_without_a_place_is_still_honest():
    assert gb.how_found(_lead(signals={"groundtruth_exact": True})) == \
        "your address is published on acme.example's public pages"


def test_why_you():
    assert gb.why_you(_lead()) == "you're VP of Finance at Acme"
    assert gb.why_you(_lead(title="")) == "Acme looks like a fit for what I do"
    assert gb.why_you(_lead(title="", organization="")) == ""


def test_the_notice_reads_as_one_short_paragraph():
    lead = _lead(signals={"groundtruth_exact": True, "found_on": "acme.example/team"})
    text = gb.notice(lead)
    assert text.startswith("\n\n-- \nWhy you're getting this: you're VP of Finance at Acme, "
                           "and your address is published on acme.example/team.")
    assert 'Reply "stop" and I won\'t write again, or "erase"' in text
    assert "—" not in text


# --- the sender ------------------------------------------------------------------------ #
def test_cold_email_carries_the_notice(db):
    db.upsert_lead(_lead(signals={"groundtruth_exact": True, "found_on": "acme.example/team"}))
    foot = sender.footer_for(db, "jane@acme.example")
    assert "acme.example/team" in foot
    msg = sender.build_message(Draft(email="jane@acme.example", subject="Hi", body="Hello"),
                               {"user": "me@me.example"}, footer=foot)
    assert msg.get_content().rstrip().endswith("everything I have about you.")


def test_warm_conversations_keep_the_plain_footer(db):
    db.upsert_lead(_lead())
    db.set_status("jane@acme.example", dbmod.STATUS_REPLIED)
    assert sender.footer_for(db, "jane@acme.example") == sender.OPT_OUT_FOOTER


def test_the_notice_can_be_turned_off(db, set_setting):
    db.upsert_lead(_lead())
    set_setting("glass_box", False)
    assert sender.footer_for(db, "jane@acme.example") == sender.OPT_OUT_FOOTER


def test_the_draft_api_shows_the_footer_before_you_approve(db):
    db.upsert_lead(_lead(signals={"observed_pattern": True}))
    assert "format other people at acme.example use" in gb.preview_footer(db, "jane@acme.example")


# --- replies ----------------------------------------------------------------------------- #
@pytest.mark.parametrize("body, category", [
    ("stop", "unsubscribe"),
    ("STOP.", "unsubscribe"),
    ("erase", "erase"),
    ("Please delete my data.", "erase"),
    ("Erase me and unsubscribe me", "erase"),
    ("I'd like you to forget me, thanks", "erase"),
    ("Stop by our booth at the expo!", "needs_you"),
])
def test_stop_and_erase_replies(body, category):
    assert replies.classify("Re: hi", body) == category


def test_an_erase_reply_stops_email_at_once_and_asks_you_to_confirm(db):
    db.upsert_lead(_lead())
    out = replies.record(db, "jane@acme.example", "Re: hi", "erase", message_id="<m1>",
                         received=1_700_000_000)
    assert out["category"] == "erase"
    assert db.is_suppressed("jane@acme.example") == "asked to be erased"
    task = db.query_one("SELECT title FROM tasks WHERE contact=?", ("jane@acme.example",))
    assert task["title"] == "Erase Jane Doe's data (they asked)"


def test_asking_how_you_got_their_address_suggests_the_receipt(db):
    db.upsert_lead(_lead(signals={"groundtruth_exact": True, "found_on": "acme.example/team"}))
    out = replies.record(db, "jane@acme.example", "Re: hi",
                         "Where did you get my email address?", message_id="<m2>",
                         received=1_700_000_000)
    assert out["category"] == "needs_you"
    assert "published on acme.example/team" in out["suggestion"]
    assert out["sorted_by"] == "glass box"


# --- erase -------------------------------------------------------------------------------- #
def test_erase_removes_everything_and_never_adds_them_back(db):
    email = "jane@acme.example"
    db.upsert_lead(_lead())
    db.record_touch(email, "sent", subject="Hi", campaign="c", step=1)
    db.execute("INSERT INTO contact_tags (email, tag) VALUES (?, 'vip')", (email,))
    db.execute("INSERT INTO notes (ref_type, ref, body, created) VALUES ('contact', ?, 'met', 1)",
               (email,))
    db.execute("INSERT INTO tasks (title, contact, status, created) VALUES ('call', ?, 'done', 1)",
               (email,))
    db.suppress(email, "asked to be erased")
    out = gb.erase(db, email)
    assert out["erased"] is True and out["removed"]["contact"] == 1
    for table, col in (("leads", "email"), ("touches", "email"), ("contact_tags", "email"),
                       ("notes", "ref"), ("tasks", "contact"), ("suppression", "email")):
        assert not db.query(f"SELECT 1 FROM {table} WHERE {col}=?", (email,)), table
    assert db.is_suppressed(email) == "erased at their request"
    assert db.is_suppressed("JANE@acme.example ") == "erased at their request"
    assert db.upsert_lead(_lead()) is False                      # a later search can't re-add
    assert not db.get_lead(email)
    # The only trace is a hash and an account note without the address.
    stored = json.dumps(db.query("SELECT * FROM suppression")) + json.dumps(
        db.query("SELECT summary, data FROM activity"))
    assert email not in stored and "Jane" not in stored
    assert db.query_one("SELECT summary FROM activity WHERE ref_type='account'")["summary"] == \
        "Erased a contact at their request"


def test_erase_is_quiet_for_someone_unknown(db):
    out = gb.erase(db, "nobody@acme.example")
    assert out["erased"] is True and out["removed"]["contact"] == 0
    assert db.is_suppressed("nobody@acme.example")


def test_imports_and_hand_adds_skip_erased_people(db):
    from openleads.workspace import importer
    gb.erase(db, "jane@acme.example")
    out = importer.import_rows(db, "email,first_name,tags\njane@acme.example,Jane,vip\n"
                                   "ann@acme.example,Ann,vip\n")
    assert out["created"] == 1
    assert out["skipped"] == [{"row": 1, "email": "jane@acme.example",
                               "reason": "erased at their request"}]
    assert [r["email"] for r in people.search(db, {})["rows"]] == ["ann@acme.example"]
    assert not db.query("SELECT 1 FROM contact_tags WHERE email='jane@acme.example'")
    with pytest.raises(ValueError, match="asked to be erased"):
        people.create(db, {"email": "jane@acme.example"})


# --- the receipt --------------------------------------------------------------------------- #
def test_the_receipt_lists_what_is_kept(db):
    email = "jane@acme.example"
    db.upsert_lead(_lead(city="Austin", country="US", phone="+1 512 555 0100",
                         signals={"groundtruth_exact": True, "found_on": "acme.example/team"}))
    db.record_touch(email, "sent", subject="Payroll for Acme", campaign="c", step=1)
    db.execute("INSERT INTO notes (ref_type, ref, body, created) VALUES ('contact', ?, 'met', 1)",
               (email,))
    r = gb.receipt(db, email)
    assert r["found"]["how"] == "your address is published on acme.example/team"
    assert r["found"]["evidence"] == "found"
    assert r["why"]["you"] == "you're VP of Finance at Acme"
    assert {"field": "Phone", "value": "+1 512 555 0100"} in r["kept"]
    assert r["emails"][0]["subject"] == "Payroll for Acme"
    assert r["notes"] == 1
    text = gb.receipt_text(r)
    assert text.startswith("Here's everything I have about you, and how I got it.")
    assert "How I found you: your address is published on acme.example/team" in text
    assert "Phone: +1 512 555 0100" in text
    assert "Emails I've sent you: 1" in text
    assert 'Reply "erase"' in text and "—" not in text


def test_no_receipt_for_someone_unknown(db):
    assert gb.receipt(db, "nobody@acme.example") is None


# --- where the resolver saw it ------------------------------------------------------------- #
def test_site_pages_remember_where_each_address_was(monkeypatch):
    from openleads.emails import groundtruth
    pages = {"https://acme.io/team": "<a href='mailto:grace.hopper@acme.io'>Grace</a>",
             "https://acme.io": "write to hello@acme.io or grace.hopper@acme.io"}
    monkeypatch.setattr(groundtruth, "get_text", lambda url, **kw: pages.get(url))
    assert groundtruth.site_pages("acme.io") == {"hello@acme.io": "",
                                                 "grace.hopper@acme.io": ""}
    del pages["https://acme.io"]
    assert groundtruth.page_of("acme.io", "grace.hopper@acme.io", cache=object()) == \
        "acme.io/team"
    assert groundtruth.page_of("acme.io", "grace.hopper@acme.io", cache=None) == "acme.io"


def _healthy_domain(monkeypatch, resolve):
    monkeypatch.setattr(resolve, "_mx_lookup", lambda d, c: {
        "hosts": ["mx.acme.io"], "resolvers_ok": 2, "agreement": True})
    monkeypatch.setattr(resolve.mxmod, "dns_health", lambda d, cache=None: {
        "spf_present": True, "dmarc_present": True, "dmarc_policy": "reject"})
    monkeypatch.setattr(resolve.mxmod, "classify_provider", lambda h: "google")
    monkeypatch.setattr(resolve.netcheck, "port25_open", lambda: False)
    monkeypatch.setattr(resolve.gravatar, "has_gravatar", lambda e, cache=None: False)


def test_the_resolver_records_the_page(monkeypatch, db):
    from openleads.emails import resolve
    _healthy_domain(monkeypatch, resolve)
    monkeypatch.setattr(resolve.groundtruth, "harvest_from_site",
                        lambda domain, cache=None: ["grace.hopper@acme.io"])
    monkeypatch.setattr(resolve.groundtruth, "page_of", lambda d, e, cache=None: "acme.io/team")
    res = resolve.find_email("Grace Hopper", "acme.io", db=db)
    assert res.email == "grace.hopper@acme.io"
    assert res.signals["found_on"] == "acme.io/team"


def test_the_resolver_marks_an_address_a_source_handed_over(monkeypatch, db):
    from openleads.emails import resolve
    _healthy_domain(monkeypatch, resolve)
    res = resolve.find_email("Grace Hopper", "acme.io", db=db, known_email="grace@acme.io")
    assert res.signals["found_on"] == "source"


# --- from the outside ------------------------------------------------------------------------ #
def test_receipt_and_erase_on_the_command_line(tmp_path, monkeypatch, capsys):
    from openleads import cli
    monkeypatch.setenv("OPENLEADS_HOME", str(tmp_path))
    d = DB()
    d.upsert_lead(_lead(signals={"groundtruth_exact": True, "found_on": "acme.example/team"}))
    d.close()
    assert cli.main(["receipt", "jane@acme.example"], _tips=False) == 0
    out = capsys.readouterr().out
    assert "Your address is published on acme.example/team." in out and "VP of Finance" in out
    assert cli.main(["receipt", "jane@acme.example", "--reply"], _tips=False) == 0
    assert capsys.readouterr().out.startswith("Here's everything I have about you")
    assert cli.main(["erase", "jane@acme.example"], _tips=False) == 2      # no TTY, no --yes
    assert cli.main(["erase", "jane@acme.example", "--yes"], _tips=False) == 0
    assert "Erased jane@acme.example" in capsys.readouterr().out
    assert cli.main(["receipt", "jane@acme.example"], _tips=False) == 1
    assert "  receipt " in (cli.main(["help", "all"], _tips=False) or capsys.readouterr().out)


def test_the_mcp_receipt_tool(tmp_path, monkeypatch):
    from openleads import mcp
    monkeypatch.setenv("OPENLEADS_HOME", str(tmp_path))
    d = DB()
    d.upsert_lead(_lead())
    d.close()
    r = mcp.handle({"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {
        "name": "contact_receipt", "arguments": {"email": "jane@acme.example"}}})["result"]
    assert r["isError"] is False
    assert r["structuredContent"]["text"].startswith("Here's everything I have about you")
