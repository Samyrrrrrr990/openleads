"""Signals: public, checkable change events, each with its evidence. v1 has two: a
company in your workspace changed its stack, and a business was newly added to the map."""
import json

import pytest

from openleads import signals
from openleads.db import DB
from openleads.signals import openings, stack


@pytest.fixture
def db(tmp_path, monkeypatch):
    monkeypatch.setenv("OPENLEADS_HOME", str(tmp_path))
    d = DB(path=str(tmp_path / "ol.db"))
    yield d
    d.close()


# --- recording ------------------------------------------------------------------------ #
def test_a_signal_is_recorded_once(db):
    sig = {"kind": "stack", "key": "stack:acme.io:2026-12-02", "domain": "acme.io",
           "name": "Acme", "title": "Added Crisp", "detail": {"added": ["Crisp"]},
           "evidence": "https://acme.io/"}
    assert signals.record(db, sig) is True
    assert signals.record(db, sig) is False
    rows = signals.recent(db)
    assert len(rows) == 1 and rows[0]["title"] == "Added Crisp"
    assert rows[0]["detail"] == {"added": ["Crisp"]} and rows[0]["seen"] is False
    signals.mark_seen(db)
    assert signals.recent(db)[0]["seen"] is True and signals.unseen(db) == 0


# --- stack changes --------------------------------------------------------------------- #
def test_stack_diff():
    assert stack.diff(["Intercom", "Stripe"], ["Crisp", "Stripe"]) == (["Crisp"], ["Intercom"])
    assert stack.diff([], ["Stripe"]) == (["Stripe"], [])


def _account(db, domain, techs=""):
    db.execute("INSERT INTO accounts (domain, name, website, technologies, created, updated) "
               "VALUES (?,?,?,?,0,0)", (domain, domain.split(".")[0].title(),
                                       f"https://{domain}", techs))


PAGES = {
    "intercom": '<script src="https://widget.intercom.io/widget/abc"></script>'
                '<script src="https://js.stripe.com/v3/"></script>',
    "crisp": '<script src="https://client.crisp.chat/l.js"></script>'
             '<script src="https://js.stripe.com/v3/"></script>',
}


def test_the_first_look_is_a_baseline_and_a_change_is_a_signal(db):
    _account(db, "acme.io")
    page = {"html": PAGES["intercom"]}
    fetch = lambda url: page["html"]
    out = stack.check(db, fetch=fetch)
    assert out == {"checked": 1, "signals": 0, "unreachable": 0}
    assert db.query_one("SELECT technologies FROM accounts")["technologies"] == "|Intercom|Stripe|"

    page["html"] = PAGES["crisp"]
    out = stack.check(db, fetch=fetch)
    assert out["signals"] == 1
    sig = signals.recent(db)[0]
    assert sig["kind"] == "stack" and sig["domain"] == "acme.io"
    assert sig["title"] == "Added Crisp, removed Intercom"
    assert sig["detail"] == {"added": ["Crisp"], "removed": ["Intercom"]}
    assert sig["evidence"] == "https://acme.io"
    assert db.query_one("SELECT technologies FROM accounts")["technologies"] == "|Crisp|Stripe|"
    timeline = db.query("SELECT summary FROM activity WHERE ref_type='account' AND ref='acme.io'")
    assert any("Added Crisp, removed Intercom" in r["summary"] for r in timeline)
    assert stack.check(db, fetch=fetch)["signals"] == 0          # no change, no signal


def test_an_unreachable_homepage_is_not_a_change(db):
    _account(db, "acme.io", "|Intercom|Stripe|")
    out = stack.check(db, fetch=lambda url: None)
    assert out == {"checked": 1, "signals": 0, "unreachable": 1}
    assert db.query_one("SELECT technologies FROM accounts")["technologies"] == "|Intercom|Stripe|"


def test_a_page_that_shows_no_technology_at_all_is_not_a_change(db):
    # A bot wall or a maintenance page detects nothing; "removed everything" would be
    # a false signal.
    _account(db, "acme.io", "|Intercom|Stripe|")
    assert stack.check(db, fetch=lambda url: "<html>Please wait</html>")["signals"] == 0


# --- openings ---------------------------------------------------------------------------- #
OVERPASS = {"elements": [
    {"type": "node", "id": 101, "version": 1, "timestamp": "2026-11-30T10:00:00Z",
     "tags": {"name": "Bright Smiles", "amenity": "dentist", "website": "https://brightsmiles.example",
              "addr:street": "Congress Ave", "addr:housenumber": "12", "addr:city": "Austin"}},
    {"type": "way", "id": 202, "version": 3, "timestamp": "2026-11-30T10:00:00Z",
     "tags": {"name": "Old Dental", "amenity": "dentist"}},             # edited, not new
    {"type": "node", "id": 303, "version": 1, "timestamp": "2026-10-01T10:00:00Z",
     "tags": {"name": "Too Old", "amenity": "dentist"}},                # before the window
    {"type": "node", "id": 404, "version": 1, "timestamp": "2026-12-01T09:00:00Z",
     "tags": {"amenity": "dentist"}},                                   # no name
]}


def test_the_query_asks_for_changes_since_the_date_with_versions():
    ql = openings.build_query([("amenity", "dentist")], "(30.1,-97.9,30.5,-97.5)",
                              "2026-11-25T00:00:00Z")
    assert '(newer:"2026-11-25T00:00:00Z")' in ql and "out meta" in ql
    # Only new places count toward the output limit: in a city, edits to old places
    # far outnumber new ones and would fill it first.
    assert "(if: version() == 1)" in ql
    assert 'nwr["amenity"="dentist"](30.1,-97.9,30.5,-97.5)' in ql


def test_only_places_new_to_the_map_since_the_date():
    since = 1_795_564_800      # 2026-11-25T00:00:00Z
    found = openings.extract(OVERPASS, since)
    assert [f["name"] for f in found] == ["Bright Smiles"]
    f = found[0]
    assert f["domain"] == "brightsmiles.example" and f["address"] == "12 Congress Ave, Austin"
    assert f["evidence"] == "https://www.openstreetmap.org/node/101"
    assert f["category"] == "Dentist" and f["added"] == "2026-11-30"


def test_check_records_openings_and_skips_ones_already_seen(db, monkeypatch):
    from openleads.discover import geo
    from openleads.sources import local
    monkeypatch.setattr(geo, "resolve_place", lambda place, cache=None: geo.BBox(30.1, -97.9, 30.5, -97.5))
    monkeypatch.setattr(local, "run_overpass", lambda ql, **kw: OVERPASS)
    out = openings.check(db, "dentists in Austin", days=7, now=1_795_564_800 + 7 * 86400)
    assert out["new"] == 1 and out["place"] == "Austin" and out["category"] == "dentists"
    sig = signals.recent(db)[0]
    assert sig["kind"] == "opening" and sig["title"] == "Bright Smiles is new on the map"
    assert sig["detail"]["address"] == "12 Congress Ave, Austin"
    assert openings.check(db, "dentists in Austin", days=7,
                          now=1_795_564_800 + 7 * 86400)["new"] == 0


def test_check_needs_a_place(db):
    with pytest.raises(ValueError, match="a place"):
        openings.check(db, "dentists", days=7)


def test_an_unreachable_map_says_so(db, monkeypatch):
    from openleads.discover import geo
    from openleads.sources import local
    monkeypatch.setattr(geo, "resolve_place", lambda place, cache=None: geo.BBox(30.1, -97.9, 30.5, -97.5))
    monkeypatch.setattr(local, "run_overpass", lambda ql, **kw: None)
    with pytest.raises(OSError, match="OpenStreetMap"):
        openings.check(db, "dentists in Austin", days=7)


# --- commands, API and MCP --------------------------------------------------------------- #
def test_commands(tmp_path, monkeypatch, capsys):
    from openleads import cli
    from openleads.discover import geo
    from openleads.sources import local
    monkeypatch.setenv("OPENLEADS_HOME", str(tmp_path))
    monkeypatch.setattr(geo, "resolve_place", lambda place, cache=None: geo.BBox(30.1, -97.9, 30.5, -97.5))
    monkeypatch.setattr(local, "run_overpass", lambda ql, **kw: OVERPASS)
    monkeypatch.setattr(openings.time, "time", lambda: 1_795_564_800 + 7 * 86400)
    assert cli.main(["signals", "openings", "dentists in Austin", "--days", "7"], _tips=False) == 0
    out = capsys.readouterr().out
    assert "Bright Smiles" in out and "openstreetmap.org/node/101" in out
    assert cli.main(["signals"], _tips=False) == 0
    assert "Bright Smiles is new on the map" in capsys.readouterr().out
    assert cli.main(["signals", "--json"], _tips=False) == 0
    assert json.loads(capsys.readouterr().out)["signals"][0]["kind"] == "opening"


def test_mcp_lists_signals(db):
    from openleads import mcp_workspace
    signals.record(db, {"kind": "stack", "key": "k1", "domain": "acme.io", "name": "Acme",
                        "title": "Added Crisp", "detail": {}, "evidence": "https://acme.io"})
    names = {t["name"] for t in mcp_workspace.TOOLS}
    assert "list_signals" in names
    out = mcp_workspace.HANDLERS["list_signals"](db, {})
    assert out["signals"][0]["title"] == "Added Crisp"


def test_scheduled_runs_check_websites_once_a_week(db, monkeypatch):
    from datetime import datetime, timedelta

    from openleads.automate import scheduler
    calls = []
    monkeypatch.setattr(stack, "check", lambda d, **kw: calls.append(1) or
                        {"checked": 1, "signals": 0, "unreachable": 0})
    t0 = datetime(2026, 12, 2, 9, 0)
    assert scheduler.signals_step(db, now=t0)["checked"] == 1
    assert scheduler.signals_step(db, now=t0 + timedelta(days=2)) is None
    assert scheduler.signals_step(db, now=t0 + timedelta(days=8))["checked"] == 1
    assert len(calls) == 2


def test_scheduled_website_checks_can_be_turned_off(db, monkeypatch):
    from datetime import datetime

    from openleads import settings
    from openleads.automate import scheduler
    settings.set("signals_stack", False)
    monkeypatch.setattr(stack, "check", lambda d, **kw: 1 / 0)
    assert scheduler.signals_step(db, now=datetime(2026, 12, 2)) is None
