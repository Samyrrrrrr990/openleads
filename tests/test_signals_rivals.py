"""customers-of --watch: a signal when a watched site names a new customer."""
import json

import pytest

from openleads import named, signals
from openleads.signals import rivals

BEFORE = ('<p>Trusted by 500+ studios</p><img alt="Orangetheory"><img alt="Drybar">'
          '<a href="/customers/northwind-dental">Story</a>')
STORY = '<p>Northwind Dental</p><a href="https://northwinddental.com">site</a>'


def _site(home, extra=None):
    pages = {"https://acme.com": home, "https://acme.com/customers/northwind-dental": STORY}
    pages.update(extra or {})
    return lambda u: pages.get(u, "")


@pytest.fixture
def db(tmp_path, monkeypatch):
    monkeypatch.setenv("OPENLEADS_HOME", str(tmp_path))
    from openleads.db import DB
    d = DB()                       # the default workspace, the one the CLI and MCP open
    yield d
    d.close()


def _watch(db, home=BEFORE, now=1000.0):
    rivals.watch(db, named.read("acme.com", fetch=_site(home), check_titles=False), now=now)


def test_the_first_look_is_only_a_starting_point(db):
    _watch(db)
    assert rivals.watched(db) == ["acme.com"]
    out = rivals.check(db, fetch=_site(BEFORE), now=1000.0 + rivals.EVERY)
    assert out["checked"] == 1 and out["signals"] == 0
    assert signals.recent(db, kind="customer") == []


def test_a_new_case_study_is_a_signal_with_its_page(db):
    _watch(db)
    home = BEFORE + '<a href="/customers/globex">Globex</a>'
    story = {"https://acme.com/customers/globex": '<p>Globex</p><a href="https://globex.io">x</a>'}
    out = rivals.check(db, fetch=_site(home, story), now=1000.0 + rivals.EVERY)
    assert out["signals"] == 1
    sig = signals.recent(db, kind="customer")[0]
    assert sig["title"] == "acme.com now shows a case study about Globex"
    assert sig["domain"] == "globex.io" and sig["evidence"] == "https://acme.com/customers/globex"
    assert sig["detail"]["site"] == "acme.com" and sig["label"] == "New customer"
    again = rivals.check(db, fetch=_site(home, story), now=1000.0 + 2 * rivals.EVERY)
    assert again["signals"] == 0                       # once, not every day


def test_a_name_that_comes_and_goes_is_not_news_twice(db):
    _watch(db)
    gone = BEFORE.replace('<img alt="Drybar">', "")
    rivals.check(db, fetch=_site(gone), now=1000.0 + rivals.EVERY)
    out = rivals.check(db, fetch=_site(BEFORE), now=1000.0 + 2 * rivals.EVERY)
    assert out["signals"] == 0


def test_a_redesign_with_many_new_names_is_a_new_start(db):
    _watch(db)
    wall = "".join(f'<img alt="Brand{i}x">' for i in range(rivals.BURST + 2))
    out = rivals.check(db, fetch=_site("<p>Trusted by teams</p>" + wall + BEFORE),
                       now=1000.0 + rivals.EVERY)
    assert out["rebaselined"] == 1 and out["signals"] == 0


def test_only_due_sites_are_read_and_unreachable_is_counted(db):
    _watch(db)
    assert rivals.check(db, fetch=_site(BEFORE), now=1000.0 + 10)["checked"] == 0
    out = rivals.check(db, fetch=lambda u: "", now=1000.0 + rivals.EVERY)
    assert out["unreachable"] == 1
    assert rivals.unwatch(db, "acme.com") and rivals.watched(db) == []
    assert not rivals.unwatch(db, "acme.com")


def test_scheduler_step(db, monkeypatch):
    from openleads.automate import scheduler
    assert scheduler.rivals_step(db) is None             # nothing watched
    _watch(db, now=0.0)
    monkeypatch.setattr(named, "read", lambda d, fetch=None, check_titles=True:
                        named.NamedResult(d, names=[named.Named("Globex", "globex.io", "logo", "https://acme.com")]))
    out = scheduler.rivals_step(db)
    assert out["signals"] == 1
    assert scheduler.rivals_step(db) is None             # at most once an hour


def test_cli_watch_and_signals_customers(db, monkeypatch, capsys):
    from openleads import cli
    pages = {"home": BEFORE}
    real = named.read
    monkeypatch.setattr(named, "read", lambda d, cache=None, check_titles=True, fetch=None:
                        real(d, fetch=_site(pages["home"]), check_titles=False))
    assert cli.main(["customers-of", "acme.com", "--watch", "--json"]) == 0
    assert json.loads(capsys.readouterr().out)["watching"] is True
    pages["home"] = BEFORE.replace('<img alt="Drybar">', '<img alt="Drybar"><img alt="Solidcore">')
    assert cli.main(["signals", "customers", "acme.com"]) == 0
    out = capsys.readouterr().out
    assert "1 new customer named" in out and "acme.com now shows the logo of Solidcore" in out
    assert cli.main(["customers-of", "acme.com", "--unwatch"]) == 0
    assert "Stopped watching acme.com" in capsys.readouterr().out


def test_mcp_watch(db, monkeypatch):
    from openleads import mcp
    real = named.read
    monkeypatch.setattr(named, "read", lambda d, cache=None, check_titles=True, fetch=None:
                        real(d, fetch=_site(BEFORE), check_titles=False))
    out = mcp.call_tool("named_customers", {"site": "acme.com", "watch": True})
    assert out["watching"] is True and rivals.watched(db) == ["acme.com"]
