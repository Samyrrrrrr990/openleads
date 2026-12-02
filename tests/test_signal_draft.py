"""Drafting from a signal: one click turns "Acme is hiring" into emails that wait for
your approval, each opening with what changed."""
import pytest

from openleads import signals
from openleads.signals import act
from openleads.workspace import drafts

T0 = 1_796_000_000.0


@pytest.fixture()
def db(tmp_path, monkeypatch):
    monkeypatch.setenv("OPENLEADS_HOME", str(tmp_path))
    from openleads.db import DB
    d = DB(path=str(tmp_path / "ol.db"))
    for first, email in (("Ada", "ada@acme.com"), ("Bob", "bob@acme.com"),
                         ("Cy", "cy@acme.com"), ("Di", "di@acme.com"), ("Ed", "ed@beta.com")):
        d.upsert_lead({"email": email, "first_name": first, "organization": "Acme",
                       "title": "Head of Sales"})
    yield d
    d.close()


def sig(db, kind="hiring", domain="acme.com", **detail):
    signals.record(db, {"kind": kind, "key": f"{kind}:{domain}", "domain": domain,
                        "name": domain.split(".")[0].title(), "title": "Hiring for sales",
                        "detail": detail or {"jobs": [{"title": "Account Executive",
                                                       "sales": True}]},
                        "evidence": f"https://{domain}/jobs"}, ts=T0)
    return db.scalar("SELECT id FROM signals WHERE key=?", (f"{kind}:{domain}",))


def test_a_signal_becomes_drafts_waiting_for_approval(db):
    out = act.draft(db, sig(db), now=T0 + 60)
    assert [d["email"] for d in out["queued"]] == ["ada@acme.com", "bob@acme.com", "cy@acme.com"]
    waiting = drafts.waiting(db)
    assert len(waiting) == 3 and {w["source"] for w in waiting} == {"signal"}
    assert "Account Executive" in waiting[0]["body"]          # it opens with what changed
    assert waiting[0]["ref"]["signal"] == out["signal"]
    assert db.scalar("SELECT COUNT(*) FROM touches") == 0       # nothing sent


def test_clicking_twice_does_not_queue_twice(db):
    sid = sig(db)
    act.draft(db, sid, now=T0)
    again = act.draft(db, sid, now=T0 + 5)
    assert again["queued"] == [] and again["already"] == 3
    assert drafts.count_waiting(db) == 3


def test_it_skips_people_you_should_not_cold_email(db):
    db.suppress("ada@acme.com", "asked to unsubscribe")
    db.execute("UPDATE leads SET stage='meeting' WHERE email='bob@acme.com'")
    out = act.draft(db, sig(db), limit=5, now=T0)
    assert [d["email"] for d in out["queued"]] == ["cy@acme.com", "di@acme.com"]
    assert out["skipped"] == 2


def test_no_saved_contacts_says_so(db):
    out = act.draft(db, sig(db, domain="gamma.io"), now=T0)
    assert out["queued"] == [] and out["nobody"] is True
    assert "gamma.io" in out["message"]


def test_a_place_with_no_people_says_where_to_find_them(db):
    sid = sig(db, kind="opening", domain="", address="1 Main St", website="")
    out = act.draft(db, sid, now=T0)
    assert out["queued"] == [] and out["nobody"] is True


def test_an_unknown_signal_is_an_error(db):
    with pytest.raises(ValueError):
        act.draft(db, 999)


def test_the_api_and_the_agent_tool(db, monkeypatch):
    from openleads import mcp_workspace
    from openleads.autopilot import scopes
    sid = sig(db)
    res = mcp_workspace.HANDLERS["draft_from_signal"](db, {"id": sid, "limit": 1})
    assert len(res["queued"]) == 1
    assert scopes.capability("draft_from_signal") == "draft"     # queues, never sends


def test_someone_waiting_on_another_email_is_not_queued_again(db):
    act.draft(db, sig(db, domain="acme.com"), limit=1, now=T0)            # Ada
    other = signals.record(db, {"kind": "stack", "key": "stack:acme.com", "domain": "acme.com",
                                "name": "Acme", "title": "Added Crisp",
                                "detail": {"added": ["Crisp"]}, "evidence": "https://acme.com"},
                           ts=T0)
    assert other
    sid = db.scalar("SELECT id FROM signals WHERE key='stack:acme.com'")
    out = act.draft(db, sid, limit=1, now=T0)
    assert [d["email"] for d in out["queued"]] == ["bob@acme.com"] and out["already"] == 1


def test_the_cli(db, monkeypatch, capsys):
    from openleads import cli
    sid = sig(db)
    monkeypatch.setattr("openleads.db.db_path", lambda: db.path)
    assert cli.main(["signals", "draft", str(sid), "--max", "2"]) == 0
    out = capsys.readouterr().out
    assert "2 emails about Acme are waiting for your approval" in out and "ada@acme.com" in out
    assert cli.main(["signals"]) == 0
    assert f"#{sid}" in capsys.readouterr().out
    assert cli.main(["signals", "draft", "999"]) == 1


def test_the_signals_list_says_which_have_drafts_waiting(db):
    from openleads.web import workspace_api
    sid = sig(db)
    act.draft(db, sid, limit=2, now=T0)
    [row] = workspace_api.signals_recent(db, {})["signals"]
    assert row["drafts_waiting"] == 2


def test_a_signal_with_only_its_sales_roles_still_names_the_role(db):
    sid = sig(db, jobs=[], sales=["Account Executive", "SDR"])
    act.draft(db, sid, limit=1, now=T0)
    [w] = drafts.waiting(db)
    assert "Account Executive" in w["body"]


def test_the_signals_list_counts_each_kind(db):
    from openleads.web import workspace_api
    sig(db)
    sig(db, kind="stack", domain="beta.com", added=["Crisp"])
    out = workspace_api.signals_recent(db, {"kind": "stack"})
    assert out["counts"] == {"hiring": 1, "stack": 1}
    assert [r["kind"] for r in out["signals"]] == ["stack"]


def test_a_company_page_lists_its_signals(db):
    from openleads.workspace import companies
    sig(db)
    sig(db, domain="beta.com")
    d = companies.detail(db, "acme.com")
    assert [s["domain"] for s in d["signals"]] == ["acme.com"]
    assert d["signals"][0]["label"] == "Hiring"


def test_the_company_list_shows_each_company_latest_signal(db):
    from openleads.workspace import companies
    sig(db)
    rows = {r["domain"]: r for r in companies.search(db, {})["rows"]}
    assert rows["acme.com"]["signal"]["label"] == "Hiring"
    assert rows["beta.com"]["signal"] is None
