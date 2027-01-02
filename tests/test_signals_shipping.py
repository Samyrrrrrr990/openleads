"""Shipping signals: a workspace company publishes a changelog or release-notes entry,
discovered from its own homepage, never guessed."""
from __future__ import annotations

from datetime import datetime, timedelta

import pytest

from openleads import signals
from openleads.signals import shipping

T0 = 1_796_000_000.0   # 2026-11-29
WEEK = 7 * 86400.0

RSS_FEED = """<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0">
  <channel>
    <title>Acme Changelog</title>
    <item>
      <title>Version 2.1 - Faster sync</title>
      <link>https://acme.com/changelog/v2-1</link>
      <guid>v2-1</guid>
      <pubDate>Tue, 01 Dec 2026 10:00:00 GMT</pubDate>
    </item>
    <item>
      <title>Version 2.0 - New API</title>
      <link>https://acme.com/changelog/v2-0</link>
      <guid>v2-0</guid>
      <pubDate>Mon, 23 Nov 2026 10:00:00 GMT</pubDate>
    </item>
  </channel>
</rss>
"""

ATOM_FEED = """<?xml version="1.0" encoding="UTF-8"?>
<feed xmlns="http://www.w3.org/2005/Atom">
  <title>Acme Releases</title>
  <entry>
    <id>tag:acme.com,2026:v3</id>
    <title>Version 3.0</title>
    <link rel="alternate" href="https://acme.com/releases/v3"/>
    <published>2026-12-01T08:00:00Z</published>
  </entry>
</feed>
"""


class FakePages:
    def __init__(self, pages: dict[str, str | None]):
        self.pages = dict(pages)
        self.calls: list[str] = []

    def __call__(self, url: str) -> str | None:
        self.calls.append(url)
        return self.pages.get(url)


@pytest.fixture()
def db(tmp_path, monkeypatch):
    monkeypatch.setenv("OPENLEADS_HOME", str(tmp_path))
    from openleads.db import DB
    d = DB(path=str(tmp_path / "ol.db"))
    d.execute("INSERT INTO accounts (domain, name, website) VALUES ('acme.com', 'Acme', "
              "'https://acme.com')")
    yield d
    d.close()


@pytest.mark.parametrize("html,expected", [
    ('<a href="/changelog">Changelog</a>', "https://acme.com/changelog"),
    ('<a href="https://changelog.acme.com">What\'s new</a>', "https://changelog.acme.com"),
    ('<a href="/releases#latest">Releases</a>', "https://acme.com/releases"),
    ('<a href="https://other.com/changelog">Other</a>', ""),
    ('<a href="/pricing">Pricing</a>', ""),
])
def test_find_changelog_only_uses_links_on_company_domain(html, expected):
    assert shipping.find_changelog(html, "https://acme.com") == expected


def test_parse_feed_supports_rss_and_atom():
    rss = shipping.parse_feed(RSS_FEED, "https://acme.com/changelog")
    assert len(rss) == 2
    assert rss[0] == {
        "id": "v2-1",
        "title": "Version 2.1 - Faster sync",
        "url": "https://acme.com/changelog/v2-1",
        "date": "2026-12-01",
    }
    atom = shipping.parse_feed(ATOM_FEED, "https://acme.com/releases")
    assert atom == [{
        "id": "tag:acme.com,2026:v3",
        "title": "Version 3.0",
        "url": "https://acme.com/releases/v3",
        "date": "2026-12-01",
    }]
    assert shipping.parse_feed("<not-valid-xml") == []


def test_parse_html_entries_reads_dated_headings_and_skips_undated():
    html = """
    <html><body>
      <h1>Changelog</h1>
      <article>
        <time datetime="2026-12-01">Dec 1, 2026</time>
        <h2><a href="/changelog/webhooks">Webhooks v2</a></h2>
      </article>
      <h2 id="nov-release">2026-11-25 - Audit logs</h2>
      <h3>Undated section</h3>
    </body></html>
    """
    entries = shipping.parse_html_entries(html, "https://acme.com/changelog")
    assert entries == [
        {"id": "2026-12-01:webhooks v2", "title": "Webhooks v2",
         "url": "https://acme.com/changelog/webhooks", "date": "2026-12-01"},
        {"id": "2026-11-25:audit logs", "title": "Audit logs",
         "url": "https://acme.com/changelog#nov-release", "date": "2026-11-25"},
    ]


def test_first_run_baselines_then_new_entry_signals_and_unchanged_is_noop(db):
    pages = FakePages({
        "https://acme.com": '<a href="/changelog">Changelog</a>',
        "https://acme.com/changelog": (
            '<html><head><link rel="alternate" type="application/rss+xml" '
            'href="/changelog.xml"></head><body><h1>Changelog</h1></body></html>'
        ),
        "https://acme.com/changelog.xml": """<?xml version="1.0"?>
        <rss version="2.0"><channel>
          <item><title>Version 2.0</title><link>https://acme.com/changelog/v2-0</link>
          <guid>v2-0</guid><pubDate>Mon, 23 Nov 2026 10:00:00 GMT</pubDate></item>
        </channel></rss>""",
    })
    first = shipping.check(db, fetch_text=pages, now=T0)
    assert first["checked"] == 1 and first["baseline"] == 1 and first["signals"] == 0
    assert signals.recent(db, kind="shipping") == []

    # Unchanged on the next weekly look -> no-op
    noop = shipping.check(db, fetch_text=pages, now=T0 + WEEK + 1)
    assert noop["checked"] == 1 and noop["signals"] == 0

    # New entry appears -> one signal linked to the entry
    pages.pages["https://acme.com/changelog.xml"] = RSS_FEED
    second = shipping.check(db, fetch_text=pages, now=T0 + 2 * WEEK + 2)
    assert second["checked"] == 1 and second["signals"] == 1
    (sig,) = signals.recent(db, kind="shipping")
    assert sig["title"] == "Shipped: Version 2.1 - Faster sync"
    assert sig["evidence"] == "https://acme.com/changelog/v2-1"
    assert sig["label"] == "Shipped"
    assert sig["detail"]["entries"][0]["title"] == "Version 2.1 - Faster sync"


def test_html_headings_fallback_when_no_feed(db):
    pages = FakePages({
        "https://acme.com": '<a href="/releases">Releases</a>',
        "https://acme.com/releases": (
            '<h2><a href="/releases/1">2026-11-25 - Initial release</a></h2>'
        ),
    })
    assert shipping.check(db, fetch_text=pages, now=T0)["baseline"] == 1
    pages.pages["https://acme.com/releases"] = (
        '<h2><a href="/releases/2">2026-12-01 - SSO support</a></h2>'
        '<h2><a href="/releases/1">2026-11-25 - Initial release</a></h2>'
    )
    out = shipping.check(db, fetch_text=pages, now=T0 + WEEK + 1)
    assert out["signals"] == 1
    (sig,) = signals.recent(db, kind="shipping")
    assert sig["title"] == "Shipped: SSO support"
    assert sig["evidence"] == "https://acme.com/releases/2"


def test_missing_changelog_unreachable_and_budget(db):
    db.execute("INSERT INTO accounts (domain, name, website) VALUES ('beta.com', 'Beta', "
               "'https://beta.com')")
    pages = FakePages({
        "https://acme.com": "<p>No changelog link here</p>",
        "https://beta.com": None,
    })
    out = shipping.check(db, fetch_text=pages, now=T0)
    assert out["no_changelog"] == 1 and out["unreachable"] == 1 and out["signals"] == 0

    # Budget caps lookups
    pages2 = FakePages({
        "https://acme.com": '<a href="/changelog">Changelog</a>',
        "https://acme.com/changelog": '<h2>2026-12-01 - v1</h2>',
    })
    capped = shipping.check(db, fetch_text=pages2, domains=["acme.com", "beta.com"],
                            now=T0 + shipping.REMEMBER + 1, budget=1)
    assert capped["queries"] == 1


def test_scheduler_respects_hourly_cadence_and_setting(db, monkeypatch, set_setting):
    from openleads.automate import scheduler
    monkeypatch.setattr(shipping, "check", lambda db, **kw: {"checked": 1})
    t0 = datetime(2026, 12, 2, 9, 0)
    assert scheduler.shipping_step(db, now=t0) == {"checked": 1}
    assert scheduler.shipping_step(db, now=t0 + timedelta(minutes=30)) is None
    set_setting("signals_shipping", "false")
    assert scheduler.shipping_step(db, now=t0 + timedelta(hours=3)) is None


def test_email_and_one_click_draft_and_workflow_trigger(db):
    from openleads.automate.workflow import describe
    from openleads.automate.workflow.nodes import signal_fields, signal_phrase
    from openleads.outreach import compose
    from openleads.signals import act

    detail = {"entries": [{"title": "Version 2.1", "url": "https://acme.com/changelog/v2-1"}]}
    assert signal_phrase("shipping", detail) == "you just shipped Version 2.1"
    lead = {"email": "ada@acme.com", "first_name": "Ada", "organization": "Acme",
            "domain": "acme.com", **signal_fields({"kind": "shipping", "title": "x"}, detail)}
    body = compose.draft(lead).body
    assert "Saw Acme just shipped Version 2.1" in body

    db.execute("INSERT INTO leads (email, first_name, organization, domain) VALUES "
               "('ada@acme.com', 'Ada', 'Acme', 'acme.com')")
    pages = FakePages({
        "https://acme.com": '<a href="/changelog">Changelog</a>',
        "https://acme.com/changelog": '<h2>2026-11-25 - v1</h2>',
    })
    shipping.check(db, fetch_text=pages, now=T0)
    pages.pages["https://acme.com/changelog"] = (
        '<h2><a href="/changelog/v2">2026-12-01 - Version 2.1</a></h2>'
        '<h2>2026-11-25 - v1</h2>'
    )
    shipping.check(db, fetch_text=pages, now=T0 + WEEK + 1)
    (sig,) = signals.recent(db, kind="shipping")
    out = act.draft(db, sig["id"], now=T0 + WEEK + 1)
    assert len(out["queued"]) == 1
    draft_body = db.query_one("SELECT body FROM drafts WHERE id=?",
                              (out["queued"][0]["id"],))["body"]
    assert "Version 2.1" in draft_body

    trig, words = describe._signal_trigger("when a company publishes a changelog, email them")
    assert trig["params"] == {"kind": "shipping"} and words == "when a company ships an update"


def test_the_cli(db, monkeypatch, capsys):
    from openleads import cli
    pages = FakePages({
        "https://acme.com": '<a href="/changelog">Changelog</a>',
        "https://acme.com/changelog": '<h2><a href="/changelog/v1">2026-11-25 - v1</a></h2>',
    })
    monkeypatch.setattr(shipping, "_fetch_text", pages)
    monkeypatch.setattr("openleads.db.db_path", lambda: db.path)
    assert cli.main(["signals", "changelog", "acme.com"]) == 0
    out = capsys.readouterr().out
    assert "Checked 1 company" in out and "looked at for the first time" in out
