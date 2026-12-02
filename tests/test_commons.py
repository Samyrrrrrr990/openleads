"""The Commons: an open dataset of company email formats. No names, no addresses, and
never a domain where fewer than three different people were seen."""
import json

import pytest

from openleads import commons
from openleads.db import DB
from openleads.emails import patterns


@pytest.fixture
def db(tmp_path, monkeypatch):
    monkeypatch.setenv("OPENLEADS_HOME", str(tmp_path))
    d = DB(path=str(tmp_path / "ol.db"))
    yield d
    d.close()


def _see(db, domain, names, fmt=lambda f, l: f"{f}.{l}"):
    for full in names:
        first, last = full.lower().split()
        patterns.learn_from_email(db, f"{fmt(first, last)}@{domain}", full, published=True)


PEOPLE = ["Ada Lovelace", "Grace Hopper", "Alan Turing"]


def test_export_needs_three_different_people(db):
    _see(db, "acme.io", PEOPLE)
    _see(db, "beta.io", PEOPLE[:2])
    for _ in range(5):                                       # one person seen five times
        patterns.learn_from_email(db, "ada.lovelace@gamma.io", "Ada Lovelace", published=True)
    _see(db, "gmail.com", PEOPLE)                            # free mail: never
    rows = commons.export(db)
    assert rows == [{"domain": "acme.io", "format": "{first}.{last}", "people": 3}]
    summary = commons.export_summary(db)
    assert summary == {"domains": 3, "shareable": 1, "too_few_people": 2}


def test_export_has_no_names_or_addresses(db):
    _see(db, "acme.io", PEOPLE)
    text = json.dumps(commons.export(db))
    assert "ada" not in text and "lovelace" not in text and "@" not in text


def test_two_formats_at_one_domain_are_both_kept_when_each_has_three(db):
    _see(db, "acme.io", PEOPLE)
    _see(db, "acme.io", ["Bob Smith", "Carol Jones", "Dan Brown"], fmt=lambda f, l: f"{f[0]}{l}")
    got = {(r["format"], r["people"]) for r in commons.export(db)}
    assert got == {("{first}.{last}", 3), ("{f}{last}", 3)}


# --- the dataset file ---------------------------------------------------------------- #
def test_merge_writes_a_sorted_csv_and_keeps_the_best_count(tmp_path):
    path = tmp_path / "formats.csv"
    commons.merge(str(path), [{"domain": "acme.io", "format": "{first}.{last}", "people": 3}],
                  source="benchmark", today="2026-12-02")
    commons.merge(str(path), [{"domain": "acme.io", "format": "{first}.{last}", "people": 5},
                              {"domain": "beta.io", "format": "{first}", "people": 4}],
                  source="benchmark", today="2026-12-03")
    lines = path.read_text().splitlines()
    assert lines[0] == "domain,format,people,sources,updated"
    assert lines[1:] == ["acme.io,{first}.{last},5,benchmark,2026-12-03",
                         "beta.io,{first},4,benchmark,2026-12-03"]


def test_merge_refuses_rows_that_break_the_rules(tmp_path):
    path = tmp_path / "formats.csv"
    commons.merge(str(path), [{"domain": "acme.io", "format": "{first}", "people": 2},
                              {"domain": "gmail.com", "format": "{first}", "people": 9},
                              {"domain": "evil.io", "format": "<script>", "people": 9}],
                  source="x", today="2026-12-02")
    assert path.read_text().splitlines()[1:] == []


# --- pulling and using it --------------------------------------------------------------- #
CSV = ("domain,format,people,sources,updated\n"
       "acme.io,{first}.{last},5,benchmark,2026-12-02\n"
       "bad domain,{first},5,benchmark,2026-12-02\n"
       "beta.io,{nope},5,benchmark,2026-12-02\n")


def test_pull_keeps_only_valid_rows(db, monkeypatch):
    monkeypatch.setattr(commons, "_fetch", lambda url, timeout: CSV)
    out = commons.pull(db)
    assert out == {"formats": 1, "skipped": 2, "url": commons.DEFAULT_URL}
    assert commons.formats_for(db, "acme.io") == ["{first}.{last}"]
    assert commons.status(db)["formats"] == 1


def test_pull_failure_keeps_what_you_had(db, monkeypatch):
    monkeypatch.setattr(commons, "_fetch", lambda url, timeout: CSV)
    commons.pull(db)

    def down(url, timeout):
        raise OSError("timed out")
    monkeypatch.setattr(commons, "_fetch", down)
    with pytest.raises(OSError):
        commons.pull(db)
    assert commons.formats_for(db, "acme.io") == ["{first}.{last}"]


def test_the_resolver_uses_a_commons_format_when_it_knows_none(db, monkeypatch):
    monkeypatch.setattr(commons, "_fetch", lambda url, timeout: CSV)
    commons.pull(db)
    assert patterns.learned_candidates(db, "Jane Doe", "acme.io") == ["jane.doe@acme.io"]
    assert patterns.matches_commons(db, "jane.doe@acme.io", "Jane Doe")
    # What this install saw itself comes first.
    _see(db, "acme.io", ["Ada Lovelace"], fmt=lambda f, l: f)
    assert patterns.learned_candidates(db, "Jane Doe", "acme.io")[0] == "jane@acme.io"


def test_commands(tmp_path, monkeypatch, capsys):
    from openleads import cli
    monkeypatch.setenv("OPENLEADS_HOME", str(tmp_path))
    d = DB()
    _see(d, "acme.io", PEOPLE)
    d.close()
    assert cli.main(["commons", "export"], _tips=False) == 0
    out = capsys.readouterr().out
    assert "acme.io" in out and "{first}.{last}" in out and "lovelace" not in out
    assert cli.main(["commons", "export", "--json"], _tips=False) == 0
    assert json.loads(capsys.readouterr().out)["formats"][0]["domain"] == "acme.io"
    monkeypatch.setattr(commons, "_fetch", lambda url, timeout: CSV)
    assert cli.main(["commons", "pull"], _tips=False) == 0
    assert "1 format" in capsys.readouterr().out


def test_export_into_merges_a_dataset_file(tmp_path, monkeypatch, capsys):
    from openleads import cli
    monkeypatch.setenv("OPENLEADS_HOME", str(tmp_path))
    d = DB()
    _see(d, "acme.io", PEOPLE)
    d.close()
    path = tmp_path / "formats.csv"
    assert cli.main(["commons", "export", "--into", str(path)], _tips=False) == 0
    assert "1 formats (1 new" in capsys.readouterr().out
    assert path.read_text().splitlines()[1].startswith("acme.io,{first}.{last},3,benchmark,")


def test_erase_drops_the_person_from_the_count(db):
    from openleads.outreach import glassbox
    _see(db, "acme.io", PEOPLE)
    assert commons.export(db)[0]["people"] == 3
    glassbox.erase(db, "grace.hopper@acme.io")
    assert commons.export(db) == []
    assert commons.export_summary(db)["too_few_people"] == 1


def test_a_search_refreshes_the_commons_once_a_week(db, monkeypatch):
    calls = []

    def fetch(url, timeout):
        calls.append(timeout)
        return CSV
    monkeypatch.setattr(commons, "_fetch", fetch)
    assert commons.refresh_if_stale(db, now=1_000_000)["formats"] == 1
    assert commons.refresh_if_stale(db, now=1_000_000 + 86400) is None          # a day later
    assert commons.refresh_if_stale(db, now=1_000_000 + 8 * 86400)["formats"] == 1
    assert calls == [commons.AUTO_TIMEOUT, commons.AUTO_TIMEOUT]


def test_an_offline_refresh_is_quiet_and_waits_a_week(db, monkeypatch):
    def down(url, timeout):
        raise OSError("offline")
    monkeypatch.setattr(commons, "_fetch", down)
    assert commons.refresh_if_stale(db, now=1_000_000) is None
    monkeypatch.setattr(commons, "_fetch", lambda url, timeout: CSV)
    assert commons.refresh_if_stale(db, now=1_000_000 + 3600) is None           # waits
    assert commons.formats_for(db, "acme.io") == []


def test_refresh_can_be_turned_off(db, monkeypatch):
    from openleads import settings
    monkeypatch.setattr(commons, "_fetch", lambda url, timeout: CSV)
    settings.set("commons_auto", False)
    assert commons.refresh_if_stale(db, now=1_000_000) is None


def test_a_team_mailbox_is_never_counted_as_a_person(db):
    from openleads.emails.permute import is_role_account
    for local in ("security", "privacy", "dpo", "gdpr", "compliance", "founders", "investors",
                  "partners", "bookings", "reservations", "recruiting", "finance"):
        assert is_role_account(f"{local}@acme.io"), local
    for local in ("security", "privacy", "founders"):
        patterns.learn_from_email(db, f"{local}@acme.io", local.title())
    assert db.query("SELECT * FROM pattern_seen") == []
    assert db.patterns_for("acme.io") == []


def test_only_published_addresses_count(db):
    # A mail server accepting alex@ proves some Alex exists there, not which one: the
    # format is learned for this install, but the Commons never counts it.
    for full in ("Alex Solomon", "Ben Tossell", "Jason Warner"):
        patterns.learn_from_email(db, f"{full.split()[0].lower()}@acme.io", full)
    assert db.patterns_for("acme.io")[0]["pattern"] == "{first}"
    assert commons.export(db) == [] and commons.export_summary(db)["domains"] == 0
