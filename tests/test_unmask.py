"""openleads unmask: the tool behind a cold email, without opening a link."""
import io
import json
import re
import sys
from datetime import datetime, timezone

import pytest

from openleads import cli, unmask


def mail(html="<p>Hi</p>", text="", **headers):
    head = {"From": "Jo Reyes <jo@getacme.example>", "To": "me@mine.example", "Subject": "Quick question",
            "MIME-Version": "1.0", "Content-Type": f"text/{'plain' if text else 'html'}; charset=utf-8"}
    head.update({k.replace("_", "-"): v for k, v in headers.items()})
    return "\n".join(f"{k}: {v}" for k, v in head.items() if v) + "\n\n" + (text or html)


def names(rep):
    return [t.name for t in rep.tools]


def test_every_rule_is_complete_and_sourced():
    data = unmask.rules()
    assert len({t["name"] for t in data["tools"]}) == len(data["tools"])
    for t in data["tools"]:
        assert t["kind"] in unmask.KINDS and t["source"].startswith("https://"), t["name"]
        assert any(t.get(k) for k in ("hosts", "paths", "infra", "headers", "feedback")), t["name"]
        for p in [*t.get("paths", ()), t.get("feedback", "")]:
            re.compile(p)
    assert all(b["url"].startswith("https://") for b in data["brokers"])


def test_a_tracked_link_and_pixel_name_the_tool():
    rep = unmask.read(mail('<a href="https://x.gmtrack.net/c/1">see</a><a href="https://acme.example">site</a>'
                           '<img src="https://x.gmtrack.net/o/1" width=1 height=1>'))
    assert names(rep) == ["GMass"] and rep.tools[0].kind == "sales" and "x.gmtrack.net" in rep.tools[0].why
    assert (rep.tracked_links, rep.links, rep.pixels) == (1, 2, ["x.gmtrack.net"])


def test_delivery_service_from_its_header():
    assert names(unmask.read(mail(X_SG_EID="abc"))) == ["SendGrid"]
    assert names(unmask.read(mail(Feedback_ID="1.us-east-1.abc:AmazonSES"))) == ["Amazon SES"]


def test_mentioning_a_vendor_is_not_using_it():
    rep = unmask.read(mail('<p>We are cheaper than <a href="https://www.apollo.io/pricing">Apollo</a> and lemlist.com</p>'))
    assert names(rep) == [] and rep.tracked_links == 0


def test_a_vendor_writing_from_its_own_domain_is_not_unmasked_as_itself():
    raw = mail(From="Ann <ann@lemlist.com>", Message_ID="<1@mail.lemlist.com>")
    assert names(unmask.read(raw)) == []


def test_a_link_that_says_one_site_and_goes_to_another():
    rep = unmask.read(mail('<a href="https://go.track.example/x">acme.example</a>'))
    assert rep.tracked_links == 1 and rep.through == ["go.track.example"]


def test_a_logo_is_not_a_tracking_pixel():
    assert unmask.read(mail('<img src="https://acme.example/logo.png" width="120" height="40">')).pixels == []
    assert unmask.read(mail('<img src="https://a.example/p.gif" style="display:none">')).pixels == ["a.example"]


def test_tells():
    rep = unmask.read(mail('<p>Loved your w\u200bork, {{first_name}}. See <a href="https://acme.example">us</a></p>',
                           Subject="RE: our chat", Reply_To="x@other.example"))
    said = " ".join(rep.tells)
    assert "isn't a reply" in said and "{{first_name}}" in said and "1 invisible character " in said
    assert "getacme.example, not acme.example" in said and "other.example" in said


def test_a_real_reply_is_not_called_fake():
    assert unmask.read(mail(Subject="Re: hi", In_Reply_To="<1@a>")).tells == []


@pytest.mark.parametrize("headers, body, want", [
    ({"List_Unsubscribe": "<https://a.example/u>, <mailto:u@a.example>", "List_Unsubscribe_Post": "x"}, "", "one-click"),
    ({"List_Unsubscribe": "<https://a.example/u>"}, "", "header"),
    ({}, "<p>Not interested? Reply stop.</p>", "in the text"), ({}, "<p>Hi</p>", "")])
def test_ways_out(headers, body, want):
    assert unmask.read(mail(body, **headers)).unsubscribe == want


def test_the_dns_record_gives_away_a_custom_tracking_domain():
    asked = []

    def fetch(url):
        asked.append(url)
        if "dns.google" in url:
            return {"Answer": [{"type": 5, "data": "open.sleadtrack.com."}]} if "go.getacme" in url else {}
        return {"events": [{"eventAction": "registration", "eventDate": "2026-12-01T00:00:00Z"}]}
    raw = mail('<a href="https://go.getacme.example/me%40mine.example/1">see</a>')
    rep = unmask.look_up(unmask.read(raw), unmask.link_hosts(raw), fetch, datetime(2026, 12, 24, tzinfo=timezone.utc))
    assert names(rep) == ["Smartlead"] and "go.getacme.example is a cover for open.sleadtrack.com" in rep.tools[0].why
    assert "registered 23 days ago" in " ".join(rep.tells) and rep.registered == "2026-12-01"
    assert not any("mine.example" in u or "%40" in u for u in asked)      # never your address


def test_lookups_that_fail_change_nothing():
    raw = mail('<a href="https://go.getacme.example/1">see</a>')
    assert unmask.unmask(raw, fetch=lambda url: None).tools == []


def test_a_multipart_message_in_another_charset():
    raw = ("From: =?utf-8?q?Zo=C3=AB?= <z@a.example>\nSubject: =?utf-8?b?SGnigKY=?=\nMIME-Version: 1.0\n"
           "Content-Type: multipart/alternative; boundary=b\n\n--b\nContent-Type: text/plain\n\nhi\n--b\n"
           "Content-Type: text/html; charset=iso-8859-1\nContent-Transfer-Encoding: quoted-printable\n\n"
           '<a href=3D"https://t.yesware.com/x">caf=E9</a>\n--b--\n')
    rep = unmask.read(raw)
    assert (rep.sender_name, rep.subject, names(rep)) == ("Zoë", "Hi…", ["Yesware"])


def test_something_that_is_not_a_whole_email():
    assert "Download message" in unmask.read("Hi Sam, quick question").error


def test_the_command(tmp_path, capsys, monkeypatch):
    f = tmp_path / "m.eml"
    f.write_text(mail('<a href="https://x.gmtrack.net/c/1">see</a>'), encoding="utf-8")
    assert cli.main(["unmask", str(f), "--offline", "--ask"]) == 0
    out = capsys.readouterr().out
    assert "GMass, a cold email tool" in out and "apollo.io/privacy-policy/remove" in out and "15(1)(g)" in out
    monkeypatch.setattr(sys, "stdin", io.TextIOWrapper(io.BytesIO(f.read_bytes()), encoding="utf-8"))
    assert cli.main(["unmask", "--offline", "--json"]) == 0
    assert json.loads(capsys.readouterr().out)["tools"][0]["name"] == "GMass"
    assert cli.main(["unmask", str(tmp_path / "none.eml")]) == 2


def test_an_email_cannot_drive_the_terminal(tmp_path, capsys):
    from openleads import cli
    mail = tmp_path / "m.eml"
    mail.write_bytes(b"From: =?utf-8?B?G1szMW1BZGE=?= <a@b.example>\nSubject: hi \x1b[2J\x07there " + b"word " * 40 + b"\n\nhello\n")
    assert cli.main(["unmask", str(mail), "--offline"]) == 0
    out = capsys.readouterr().out
    assert "\x1b[2J" not in out and "\x1b[31mAda" not in out and "\x07" not in out
    assert max(len(line) for line in out.splitlines() if "word" in line) <= 100


def test_a_name_with_brackets_is_still_a_name():
    from openleads.unmask import address
    assert address("=?utf-8?B?W0FjbWVdIFNhbGVz?= <sales@acme.example>") == ("[Acme] Sales", "sales@acme.example")
    assert address('"Ada \\"L\\" B" <a@b.example>') == ('Ada "L" B', "a@b.example")
    assert address("a@b.example (Ada)") == ("Ada", "a@b.example")
