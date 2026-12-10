"""The morning signals digest: new signals posted to Slack, Discord, ntfy or any webhook,
once a day, each with its source link."""
import json
from datetime import datetime

import pytest

from openleads import signals
from openleads.signals import digest

T0 = datetime(2026, 12, 2, 9, 0).timestamp()
HOUR = 3600.0


class Hook:
    def __init__(self, fail=False):
        self.reqs, self.fail = [], fail

    def __call__(self, req, timeout=10):
        if self.fail:
            raise OSError("connection refused")
        self.reqs.append(req)

        class R:
            def close(self):
                pass
        return R()

    def body(self, i=-1):
        return self.reqs[i].data

    def json(self, i=-1):
        return json.loads(self.body(i))


@pytest.fixture()
def db(tmp_path, monkeypatch):
    monkeypatch.setenv("OPENLEADS_HOME", str(tmp_path))
    from openleads.db import DB
    d = DB(path=str(tmp_path / "ol.db"))
    yield d
    d.close()


def add(db, i, ts, kind="hiring", name="Acme", title="Hiring: Account Executive"):
    signals.record(db, {"kind": kind, "key": f"k{i}", "domain": f"{name.lower()}.com",
                        "name": name, "title": title,
                        "evidence": f"https://example.com/{i}"}, ts=ts)


@pytest.mark.parametrize("url,kind", [
    ("https://hooks.slack.com/services/T0/B0/x", "slack"),
    ("https://discord.com/api/webhooks/1/abc", "discord"),
    ("https://discord.com/api/webhooks/1/abc/slack", "json"),    # Discord's Slack-style URL
    ("https://ntfy.sh/my-topic", "ntfy"),
    ("https://ntfy.example.org/leads", "ntfy"),
    ("https://hooks.zapier.com/hooks/catch/1/x", "json"),
])
def test_each_webhook_gets_a_body_it_accepts(url, kind):
    assert digest.flavor(url) == kind
    body, headers = digest.payload(url, "Title", "line one")
    if kind == "discord":
        assert json.loads(body) == {"content": "**Title**\nline one"}
    elif kind == "ntfy":
        assert body == b"line one" and headers["Title"] == "Title"
    else:
        data = json.loads(body)
        assert "line one" in data["text"] and data["title"] == "Title"


def test_a_long_discord_message_is_cut_to_fit():
    body, _ = digest.payload("https://discord.com/api/webhooks/1/abc", "T", "x" * 5000)
    assert len(json.loads(body)["content"]) <= 2000


def test_the_digest_lists_each_signal_with_its_source(db):
    add(db, 1, T0 - HOUR)
    add(db, 2, T0 - 2 * HOUR, kind="news", name="Vercel", title="On Hacker News: Show HN: Board")
    msg = digest.compose(digest.pending(db, now=T0), "slack")
    assert msg["count"] == 2
    assert msg["title"] == "OpenLeads: 2 new signals (Hiring 1, On Hacker News 1)"
    assert "*Acme*: Hiring: Account Executive <https://example.com/1|source>" in msg["text"]
    assert msg["text"].index("Acme") < msg["text"].index("Vercel")          # newest first


def test_send_posts_once_then_only_what_is_new(db, set_setting):
    hook = Hook()
    set_setting("notify_webhook", "https://hooks.slack.com/services/T0/B0/x")
    add(db, 1, T0 - HOUR)
    out = digest.send(db, now=T0, opener=hook)
    assert out["sent"] and out["count"] == 1 and "hooks.slack.com" in out["message"]
    sent = hook.json()
    assert sent["signals"][0]["evidence"] == "https://example.com/1"
    assert digest.send(db, now=T0 + HOUR, opener=hook)["message"] == \
        "Nothing new since the last digest."
    add(db, 2, T0 + 2 * HOUR, name="Beta")
    assert digest.send(db, now=T0 + 3 * HOUR, opener=hook)["count"] == 1
    assert len(hook.reqs) == 2


def test_a_failed_post_keeps_the_signals_for_next_time(db, set_setting):
    set_setting("notify_webhook", "https://hooks.slack.com/services/T0/B0/x")
    add(db, 1, T0 - HOUR)
    out = digest.send(db, now=T0, opener=Hook(fail=True))
    assert not out["sent"] and "failed" in out["message"]
    assert digest.send(db, now=T0 + HOUR, opener=Hook())["sent"]


def test_no_webhook_says_how_to_set_one(db):
    out = digest.send(db, now=T0)
    assert not out["sent"] and "notify_webhook" in out["message"]


def test_it_is_due_once_a_day_from_the_hour(db):
    morning = datetime(2026, 12, 2, 7, 0)
    assert not digest.due(db, morning, 8)
    assert digest.due(db, morning.replace(hour=8), 8)
    db.kv_set(digest.LAST, morning.replace(hour=8, minute=5).timestamp())
    assert not digest.due(db, morning.replace(hour=15), 8)
    assert digest.due(db, datetime(2026, 12, 3, 8, 0), 8)


def test_weekly_is_due_on_monday_from_the_hour_or_the_first_run_after(db):
    monday = datetime(2026, 12, 7, 8, 0)                       # a Monday
    assert datetime(2026, 12, 7).weekday() == 0
    assert digest.due(db, monday, 8, "weekly")                 # never sent
    db.kv_set(digest.LAST, monday.timestamp())
    assert not digest.due(db, monday.replace(day=8, hour=9), 8, "weekly")
    assert not digest.due(db, monday.replace(day=13, hour=23), 8, "weekly")   # Sunday
    assert not digest.due(db, monday.replace(day=14, hour=7), 8, "weekly")    # next Monday, before the hour
    assert digest.due(db, monday.replace(day=14), 8, "weekly")
    assert digest.due(db, monday.replace(day=16, hour=10), 8, "weekly")       # missed Monday: first run after it
    assert digest.due(db, monday.replace(day=8, hour=9), 8, "daily")


def test_the_scheduler_posts_each_morning_and_can_be_turned_off(db, set_setting, monkeypatch):
    from openleads.automate import scheduler
    hook = Hook()
    monkeypatch.setattr(digest.urllib.request, "urlopen", hook)
    nine = datetime(2026, 12, 2, 9, 0)
    add(db, 1, nine.timestamp() - HOUR)
    assert scheduler.digest_step(db, now=nine) is None              # no webhook yet
    set_setting("notify_webhook", "https://discord.com/api/webhooks/1/abc")
    out = scheduler.digest_step(db, now=nine)
    assert out["sent"] and "Hiring: Account Executive" in hook.json()["content"]
    add(db, 2, nine.timestamp() + HOUR)
    assert scheduler.digest_step(db, now=nine.replace(hour=11)) is None   # one a day
    set_setting("signals_digest", "false")
    assert scheduler.digest_step(db, now=datetime(2026, 12, 3, 9, 0)) is None


def test_run_alerts_reach_discord_too(set_setting, monkeypatch):
    from openleads.automate import history
    hook = Hook()
    monkeypatch.setattr(digest.urllib.request, "urlopen", hook)
    monkeypatch.setattr(history, "_desktop", lambda *a: None)
    set_setting("notify_webhook", "https://discord.com/api/webhooks/1/abc")
    history.notify("OpenLeads recipe 'miami' failed", "URLError")
    assert hook.json() == {"content": "**OpenLeads recipe 'miami' failed**\nURLError"}


def test_the_cli_previews_and_sends(db, set_setting, monkeypatch, capsys):
    from openleads import cli
    monkeypatch.setattr("openleads.db.db_path", lambda: db.path)
    add(db, 1, datetime.now().timestamp() - HOUR)
    assert cli.main(["signals", "digest"]) == 0
    out = capsys.readouterr().out
    assert "OpenLeads: 1 new signal" in out and "notify_webhook" in out
    hook = Hook()
    monkeypatch.setattr(digest.urllib.request, "urlopen", hook)
    assert cli.main(["signals", "digest", "--to", "https://ntfy.sh/leads"]) == 0
    assert "Posted 1 signal to ntfy.sh" in capsys.readouterr().out
    assert b"Hiring: Account Executive" in hook.body()
