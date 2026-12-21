"""Who you already know: built from your own mail headers and exports, never guessed."""
import json
import time
from email.parser import HeaderParser

import pytest

from openleads import cli, cli_known, known
from openleads.db import DB


@pytest.fixture
def db(tmp_path, monkeypatch):
    monkeypatch.setenv("OPENLEADS_HOME", str(tmp_path))
    d = DB()
    yield d
    d.close()


def head(frm, to, date="Mon, 02 Mar 2026 10:00:00 +0000", **extra):
    lines = [f"From: {frm}", f"To: {to}", f"Date: {date}"]
    lines += [f"{k.replace('_', '-')}: {v}" for k, v in extra.items()]
    return HeaderParser().parsestr("\n".join(lines) + "\n\n")


ME = "Sam Lee <sam@mysite.com>"


def test_only_people_mail_went_both_ways_with_are_known():
    t = known.MailTally(["sam@mysite.com"])
    t.sent(head(ME, "Dana Kim <dana@acme.com>"))
    t.sent(head(ME, "cold@stranger.com"))                       # never wrote back
    t.received(head("Dana Kim <dana@acme.com>", ME))
    t.received(head("Fan <fan@unasked.com>", ME))               # you never wrote to them
    people = t.known()
    assert [k.email for k in people] == ["dana@acme.com"]
    assert (people[0].name, people[0].wrote, people[0].heard) == ("Dana Kim", 1, 1)
    assert known.how(people[0]) == "2 emails between you, last in Mar 2026"


def test_newsletters_shared_addresses_colleagues_and_aliases_are_left_out():
    t = known.MailTally(["sam@mysite.com"])
    for who in ("news@brand.com", "support@tool.com", "no-reply@bank.com", "Jo <jo@mysite.com>",
                "Lee <lee@list.com>", "sam@gmail.com"):
        t.sent(head(ME, who))
    for who in ("news@brand.com", "support@tool.com", "no-reply@bank.com", "Jo <jo@mysite.com>"):
        t.received(head(who, ME))
    t.received(head("Lee <lee@list.com>", ME, List_Id="<dev.list.com>"))
    t.sent(head("Sam <sam@gmail.com>", "x@y.com"))              # your other address, from Sent
    t.received(head("sam@gmail.com", ME))
    assert t.known() == []


def test_encoded_and_reversed_names_are_readable():
    t = known.MailTally(["sam@mysite.com"])
    t.sent(head(ME, "zoe@acme.com"))
    t.received(head("=?utf-8?q?Zo=C3=AB_Park?= <zoe@acme.com>", ME))
    t.sent(head(ME, '"Kim, Dana" <dana@acme.com>'))
    t.received(head("dana@acme.com", ME))
    assert sorted(k.name for k in t.known()) == ["Dana Kim", "Zoë Park"]


LINKEDIN = """Notes:
"When exporting your connection data, you may notice that some of the email addresses are missing."

First Name,Last Name,URL,Email Address,Company,Position,Connected On
Priya,Shah,https://www.linkedin.com/in/priya,,"Acme, Inc.",VP Sales,14 Feb 2021
Tom,Reed,https://www.linkedin.com/in/tomr,tom@globex.com,Globex,CTO,03 Jan 2020
Ann,Free,https://www.linkedin.com/in/annf,,Self-employed,Coach,03 Jan 2020
"""


def test_linkedin_export_is_read_past_its_notes():
    source, people = known.parse_file("Connections.csv", LINKEDIN)
    assert source == "linkedin" and [k.name for k in people] == ["Priya Shah", "Tom Reed", "Ann Free"]
    assert known.how(people[0]) == "LinkedIn connection since Feb 2021, listed at Acme, Inc."
    assert people[1].domain == "globex.com"


def test_contacts_from_vcards_and_google():
    vcf = ("BEGIN:VCARD\r\nVERSION:3.0\r\nFN:Dana Kim\r\nORG:Acme\\, Inc.;Sales\r\n"
           "item1.EMAIL;TYPE=INTERNET:Dana@Acme.com\r\nTITLE:Head of\r\n  Sales\r\nEND:VCARD\r\n"
           "BEGIN:VCARD\r\nFN:No Address\r\nEND:VCARD\r\n")
    source, people = known.parse_file("me.vcf", vcf)
    assert source == "contacts" and len(people) == 1
    assert (people[0].email, people[0].company, people[0].title) == \
        ("dana@acme.com", "Acme, Inc.", "Head of Sales")
    g = ("First Name,Last Name,Organization Name,Organization Title,E-mail 1 - Label,E-mail 1 - Value\n"
         "Tom,Reed,Globex,CTO,Work,tom@globex.com\n")
    source, people = known.parse_file("google.csv", g)
    assert source == "contacts" and people[0].name == "Tom Reed" and people[0].company == "Globex"
    with pytest.raises(ValueError):
        known.parse_file("leads.csv", "email,name\na@b.com,A\n")


def test_mbox_reads_headers_only_and_works_out_who_you_are(tmp_path):
    box = tmp_path / "all.mbox"
    box.write_text(
        "From 1@x Mon Mar 02 10:00:00 +0000 2026\nFrom: Sam <sam@mysite.com>\nTo: Dana <dana@acme.com>\n"
        "Subject: secret plan\nDate: Mon, 02 Mar 2026 10:00:00 +0000\n\nhi\n\n"
        "From what I remember in 2020 it was fine: ghost@body.com\n\n"
        "From 2@x Tue Mar 03 10:00:00 +0000 2026\nFrom: Dana <dana@acme.com>\nTo: Someone\n"
        " <sam@mysite.com>\nDate: Tue, 03 Mar 2026 10:00:00 +0000\n\nyes\n\n"
        "From 3@x Tue Mar 03 11:00:00 +0000 2026\nFrom: Ed <ed@globex.com>\nTo: sam@mysite.com\n\nhello\n")
    people = known.read_mbox(str(box))
    assert [k.email for k in people] == ["dana@acme.com"]
    assert "secret" not in json.dumps([k.to_dict() for k in people])


class FakeIMAP:
    """Answers LIST, SELECT, SEARCH and FETCH, and remembers what was asked for."""
    def __init__(self, folders):
        self.folders, self.asked, self.current = folders, [], None

    def list(self):
        flags = {"Sent": "\\Sent", "All": "\\All", "INBOX": ""}
        return "OK", [f'(\\HasNoChildren {flags[f]}) "/" "{f}"'.encode() for f in self.folders]

    def select(self, name, readonly=False):
        self.asked.append(("select", name, readonly))
        self.current = self.folders[name.strip('"')]
        return "OK", [b"1"]

    def search(self, charset, what):
        return "OK", [b" ".join(str(i + 1).encode() for i in range(len(self.current)))]

    def fetch(self, ids, what):
        self.asked.append(("fetch", what))
        out = []
        for i in ids.split(b","):
            out += [(b"1 (BODY[...]", self.current[int(i) - 1].as_bytes()), b")"]
        return "OK", out


def test_the_mailbox_is_read_only_and_only_address_lines_are_requested():
    sent = [head(ME, "Dana <dana@acme.com>")] * 300              # more than one request's worth
    everything = sent + [head("Dana <dana@acme.com>", ME)] * 2
    server = FakeIMAP({"INBOX": [], "Sent": sent, "All": everything})
    people = known.read_mailbox(server=server, mine=["sam@mysite.com"])
    assert [(k.email, k.wrote, k.heard) for k in people] == [("dana@acme.com", 300, 2)]
    assert all(a[2] is True for a in server.asked if a[0] == "select")
    wanted = {a[1] for a in server.asked if a[0] == "fetch"}
    assert wanted == {known.FIELDS} and "SUBJECT" not in known.FIELDS and "PEEK" in known.FIELDS


def test_no_mailbox_says_what_to_do(db):
    with pytest.raises(RuntimeError, match="Connections.csv"):
        known.read_mailbox()


def person(email="dana@acme.com", **kw):
    base = dict(key=email, email=email, domain=email.split("@")[1], name="Dana Kim",
                wrote=3, heard=2, last=time.time() - 86400)
    return known.Known(**{**base, **kw})


def test_company_names_match_exactly_or_not_at_all():
    key = known.company_key
    assert key("Acme, Inc.") == key("ACME") == key("Acme Co., Ltd.") == "acme"
    assert key("Acme Robotics") != key("Acme")
    assert key("Self-employed") == key("Stealth Startup") == key("") == ""


def test_lookup_merges_sources_and_puts_the_warmest_first(db):
    known.store(db, "mail", [person(), person("lee@eu.acme.com", name="Lee Fox", wrote=9, heard=9)])
    known.store(db, "linkedin", known.parse_linkedin(LINKEDIN) + [
        known.Known(key="li/dana", source="linkedin", name="Dana Kim", company="Acme", title="CEO",
                    url="https://www.linkedin.com/in/dana")])
    got = known.at(db, "acme.com", "Acme")
    assert [k.name for k in got] == ["Lee Fox", "Dana Kim", "Priya Shah"]
    dana = got[1]
    assert dana.source == "mail"
    assert known.at(db, "notacme.com") == [] and known.at(db, "gmail.com") == []
    # Saying it again replaces, never adds up.
    known.store(db, "mail", [person()])
    assert db.scalar("SELECT COUNT(*) FROM known WHERE source='mail'") == 1


def test_a_card_that_says_acme_but_writes_from_elsewhere_isnt_at_acme(db):
    known.store(db, "contacts", [known.Known(key="d@globex.com", source="contacts", name="D Z",
                                             email="d@globex.com", domain="globex.com", company="Acme")])
    assert known.at(db, "acme.com", "Acme") == []
    assert [k.name for k in known.at(db, company="Acme")] == ["D Z"]


def test_warm_companies_among_saved_and_found(db):
    db.upsert_lead({"email": "x@acme.com", "name": "X", "organization": "Acme"})
    db.upsert_lead({"email": "y@other.com", "name": "Y", "organization": "Other"})
    assert known.warm(db) == []
    known.store(db, "mail", [person()])
    assert [c["domain"] for c in known.warm(db)] == ["acme.com"]
    rows = known.among(db, [{"email": "z@acme.com", "organization": "Acme"}, {"email": "q@no.com"}])
    assert known.line(rows[0]).startswith("Acme: Dana Kim (5 emails between you")


def test_erased_and_unsubscribed_people_stay_out(db):
    from openleads.outreach import glassbox
    known.store(db, "mail", [person()])
    glassbox.erase(db, "dana@acme.com")
    assert known.summary(db)["people"] == 0
    assert known.store(db, "mail", [person()]) == 0             # the next read won't bring them back
    db.suppress("lee@acme.com", "unsubscribed")
    assert known.store(db, "mail", [person("lee@acme.com")]) == 0


@pytest.mark.parametrize("text,at", [
    ("who do I know at stripe.com?", "stripe.com"), ("Do we know anyone at Acme Robotics", "Acme Robotics"),
    ("who do i already know", ""), ("do I know someone who works for acme.com", "acme.com"),
    ("find dentists in Austin", None), ("who uses linear.app", None), ("who replied this week", None)])
def test_plain_requests(text, at):
    assert cli_known.know_request(text) == at


def test_the_command(db, tmp_path, capsys):
    assert cli.main(["know", "acme.com"]) == 1
    assert "Connections.csv" in capsys.readouterr().out
    f = tmp_path / "Connections.csv"
    f.write_text(LINKEDIN)
    assert cli.main(["know", "--import", str(f)]) == 0
    assert "3 LinkedIn connections" in capsys.readouterr().out
    db.upsert_lead({"email": "x@acme.com", "name": "X", "organization": "Acme"})
    assert cli.main(["know", "acme.com", "--intro"]) == 0
    out = capsys.readouterr().out
    assert "Priya Shah" in out and "Hi Priya," in out and "Who there would you talk to first?" in out
    assert cli.main(["know", "acme.com", "--json"]) == 0
    assert json.loads(capsys.readouterr().out)["people"][0]["how"].startswith("LinkedIn")
    assert cli.main(["who do I know at acme.com"]) == 0
    assert "Priya Shah" in capsys.readouterr().out
    assert cli.main(["know", "--forget"]) == 0
    assert db.scalar("SELECT COUNT(*) FROM known") == 0


def test_a_search_mentions_a_warm_path_and_a_star_is_asked_for_once(db, capsys, monkeypatch):
    import io

    from openleads import nudge
    leads = [{"email": f"z{i}@acme.com", "organization": "Acme", "domain": "acme.com"} for i in range(6)]
    cli_known.after_search(leads)
    assert capsys.readouterr().out == ""                        # nothing known: say nothing
    known.store(db, "mail", [person()])
    cli_known.after_search(leads)
    assert "You already know someone at 1 of these companies" in capsys.readouterr().out

    class Tty(io.StringIO):
        def isatty(self):
            return True
    monkeypatch.delenv("CI", raising=False)
    assert not nudge.star_once(6, io.StringIO())                # a pipe
    assert not nudge.star_once(2, Tty())                        # not much of a search
    assert nudge.star_once(6, Tty()) and not nudge.star_once(6, Tty())
    monkeypatch.setenv("CI", "1")
    (nudge._seen_path()).unlink()
    assert not nudge.star_once(6, Tty())


def test_drafts_people_agents_and_the_app_see_the_warm_path(db):
    from openleads import mcp
    from openleads.models import Draft
    from openleads.web import workspace_api as api
    from openleads.workspace import drafts
    from openleads.workspace import people as wspeople
    db.upsert_lead({"email": "x@acme.com", "name": "X", "organization": "Acme"})
    drafts.enqueue(db, Draft(email="x@acme.com", subject="Hi", body="Hello"), "ask", {})
    assert drafts.waiting(db)[0]["known"] is None
    assert api.known_get(db, {})["companies"] == []
    known.store(db, "mail", [person(), person("x@acme.com", name="X")])
    assert drafts.waiting(db)[0]["known"]["name"] == "Dana Kim"  # not the person themselves
    assert wspeople.detail(db, "x@acme.com")["known"][0]["how"].startswith("5 emails")
    got = api.known_get(db, {})
    assert got["total"] == 1 and got["companies"][0]["domain"] == "acme.com"
    assert api.known_intro(db, {"domain": "acme.com"})["subject"] == "Who should I talk to at Acme?"
    assert "Dana Kim" in api.ask_plan(db, {"text": "who do I know at acme.com?"})["answer"]
    with pytest.raises(ValueError):
        api.known_import(db, {"name": "x.csv", "text": "a,b\n1,2\n"})
    assert api.known_import(db, {"name": "Connections.csv", "text": LINKEDIN})["people"] == 3
    assert "who_do_i_know" in {t["name"] for t in mcp.TOOLS}


def test_first_run_asks_for_your_website(db, capsys, monkeypatch):
    from openleads import chat, cli_ask
    asked = []
    monkeypatch.setattr(cli_ask, "cmd_ask", lambda argv: asked.append(argv) or 0)
    lines = iter(["acme.com", "who do I know at acme.com", "/quit"])
    monkeypatch.setattr("builtins.input", lambda *a: next(lines))
    monkeypatch.setattr(chat, "_HAS_PTK", False)
    chat.run()
    out = capsys.readouterr().out
    assert "What's your website?" in out and "federated" not in out
    assert asked == [["acme.com"], ["who do I know at acme.com"]]
    db.upsert_lead({"email": "x@acme.com", "name": "X"})
    lines = iter(["/quit"])
    chat.run()
    assert "What's your website?" not in capsys.readouterr().out


def test_a_website_that_is_the_companys_name_matches_and_says_so(db):
    known.store(db, "linkedin", known.parse_linkedin(LINKEDIN))
    # Nothing saved about acme.com yet: the first thing anyone types.
    got = known.at(db, "acme.com")
    assert [k.name for k in got] == ["Priya Shah"]
    assert "listed at Acme, Inc. (matched by name" in known.how(got[0])
    assert [c["domain"] for c in known.among(db, [{"email": "a@acme.com"}])] == ["acme.com"]
    # The exact name is a plain match, and near misses aren't matches at all.
    assert not known.at(db, "acme.com", "Acme")[0].by_site_name
    assert known.at(db, "acmerobotics.com") == [] and known.at(db, "acme-labs.com") == []
    assert known.site_name("shop.acme.co.uk") == "acme" and known.site_name("localhost") == ""
