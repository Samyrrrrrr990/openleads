"""outreach.txt on the finding side: leads carry it, accounts keep it, the fit score and
the writer use Wanted, and the brief warns about what would be held."""
import json

import pytest

from openleads import engine
from openleads.db import DB
from openleads.models import EmailResult, Entity, Lead, Query
from openleads.outreach import outreach_txt as ot
from openleads.workspace import scoring
from openleads.writing import keyless
from openleads.writing import library as L
from openleads.writing.brief import build_brief

ACME = ("Policy: ask-first\nContact: mailto:vendors@acme.example\n"
        "Wanted: payroll software, SOC 2 auditors\nUnwanted: SEO\nExpires: 2099-01-01\n")


@pytest.fixture
def served(monkeypatch):
    calls = []

    def fake(url, timeout):
        calls.append(url)
        if url == "https://acme.example/.well-known/outreach.txt":
            return ACME
        raise ot.NotThere("404")
    monkeypatch.setattr(ot, "_open", fake)
    return calls


def _patch_engine(monkeypatch):
    people = [Entity(full_name="Jane Doe", title="VP of Finance", organization="Acme",
                     domain="acme.example", source="t"),
              Entity(full_name="John Roe", title="Controller", organization="Acme",
                     domain="acme.example", source="t"),
              Entity(full_name="Ann Poe", title="CFO", organization="Beta",
                     domain="beta.example", source="t")]
    monkeypatch.setattr(engine, "_entity_stream", lambda q, c, d, p: (iter(people), "t"))
    monkeypatch.setattr(engine, "find_email", lambda name, domain, **kw: EmailResult(
        email=name.split()[0].lower() + "@" + domain, tier="safe", score=90,
        signals={"groundtruth_exact": True}))
    monkeypatch.setattr(engine, "fetch_profile", lambda domain, cache=None, timeout=5: None)


def test_leads_carry_their_companys_outreach_txt(monkeypatch, served):
    _patch_engine(monkeypatch)
    leads = engine.build_leads(Query(count=10, budget=0))
    by = {ld.email: ld for ld in leads}
    jane = by["jane@acme.example"].to_dict()
    assert jane["outreach"]["policy"] == "ask-first"
    assert jane["outreach"]["contacts"] == ["mailto:vendors@acme.example"]
    assert jane["outreach"]["wanted"] == ["payroll software", "SOC 2 auditors"]
    assert jane["outreach"]["url"] == "https://acme.example/.well-known/outreach.txt"
    assert "errors" not in jane["outreach"]
    assert "outreach" not in by["ann@beta.example"].to_dict()      # no file, no key
    # One lookup per domain: acme answers on the first path, beta 404s on both.
    assert sorted(served) == ["https://acme.example/.well-known/outreach.txt",
                              "https://beta.example/.well-known/outreach.txt",
                              "https://beta.example/outreach.txt"]


def test_turning_profiles_off_skips_the_lookup(monkeypatch, served):
    _patch_engine(monkeypatch)
    engine.build_leads(Query(count=10, budget=0, company_profile=False))
    assert served == []


def test_a_lookup_that_fails_doesnt_stop_the_search(monkeypatch):
    _patch_engine(monkeypatch)

    def down(url, timeout):
        raise OSError("network down")
    monkeypatch.setattr(ot, "_open", down)
    leads = engine.build_leads(Query(count=10, budget=0))
    assert len(leads) == 3 and all(not ld.outreach for ld in leads)


# --- the workspace ------------------------------------------------------------------- #
def _lead(email, outreach=None, **kw):
    ld = Lead(first_name=kw.pop("first_name", "Jane"), email=email, organization="Acme",
              title=kw.pop("title", "VP of Finance"), seniority="vp", tier="safe", **kw)
    if outreach:
        ld.outreach = outreach
    return ld.to_dict()


RULES = ot.parse(ACME, domain="acme.example",
                 url="https://acme.example/.well-known/outreach.txt").summary()


@pytest.fixture
def db(tmp_path):
    d = DB(tmp_path / "w.db")
    yield d
    d.close()


def test_saving_a_lead_keeps_the_file_on_its_account(db):
    db.upsert_lead(_lead("jane@acme.example", RULES))
    row = db.query_one("SELECT outreach FROM accounts WHERE domain='acme.example'")
    assert json.loads(row["outreach"])["policy"] == "ask-first"
    # A newer reading replaces the old one; a lead without one leaves it alone.
    newer = dict(RULES, policy="no-cold-email")
    db.upsert_lead(_lead("john@acme.example", newer, first_name="John"))
    db.upsert_lead(_lead("ann@acme.example", first_name="Ann"))
    row = db.query_one("SELECT outreach FROM accounts WHERE domain='acme.example'")
    assert json.loads(row["outreach"])["policy"] == "no-cold-email"


def test_wanted_adds_to_the_fit_score_when_the_pitch_offers_it(db, set_setting):
    db.upsert_lead(_lead("jane@acme.example", RULES))
    model = scoring.get_model(db)
    set_setting("sender_context", "We make payroll software for 20-person teams.")
    techs, wanted = scoring.account_context(db)
    assert wanted == {"acme.example": ["payroll software"]}
    _, parts = scoring.explain(db.get_lead("jane@acme.example"), model,
                                   techs.get("acme.example"), wanted.get("acme.example"))
    assert ("outreach.txt wants payroll software", 15) in parts
    set_setting("sender_context", "We do SEO for dentists.")
    assert scoring.account_context(db)[1] == {}


def test_an_expired_file_cant_say_yes(db, set_setting):
    db.upsert_lead(_lead("jane@acme.example", dict(RULES, expires="2020-01-01", stale=True)))
    set_setting("sender_context", "Payroll software.")
    assert scoring.account_context(db)[1] == {}


def test_the_fit_model_accepts_outreach_wanted_points():
    assert scoring.normalize_model({"outreach_wanted": "30"})["outreach_wanted"] == 30
    assert scoring.DEFAULT_MODEL["outreach_wanted"] == 15


# --- the writer --------------------------------------------------------------------------- #
SENDER = {"name": "Sam", "org": "Paywise", "pitch": "We make payroll software for small teams."}


def test_wanted_becomes_the_strongest_fact():
    b = build_brief(_lead("vendors@acme.example", RULES), SENDER)
    f = b.fact("company.wanted")
    assert f is not None and f.value == "payroll software" and f.source == "outreach.txt"
    assert f.weight == max(x.weight for x in b.facts)


def test_the_keyless_writer_leads_with_it():
    b = build_brief(_lead("vendors@acme.example", RULES), SENDER)
    angle, _ = keyless.auto_angle(b)
    assert angle == "mutual-signal"
    v = keyless.values(b)
    [top] = {o[0] for o in keyless.best(L.OPENERS[angle], b, v)}
    assert top == "outreach-wanted"


def test_no_wanted_fact_when_the_pitch_doesnt_match():
    b = build_brief(_lead("vendors@acme.example", RULES),
                    dict(SENDER, pitch="We build websites for restaurants."))
    assert b.fact("company.wanted") is None


def test_the_brief_says_what_would_be_held():
    b = build_brief(_lead("jane@acme.example", RULES), dict(SENDER, pitch="SEO audits."))
    text = " ".join(b.gaps)
    assert "vendors@acme.example" in text
    assert "SEO as unwanted" in text
    assert "asks first" in text
    nocold = build_brief(_lead("jane@acme.example", dict(RULES, policy="no-cold-email")), SENDER)
    assert any("no cold email" in g for g in nocold.gaps)


def test_a_workspace_row_with_outreach_json_works(db):
    db.upsert_lead(_lead("vendors@acme.example", RULES))
    b = build_brief(db.get_lead("vendors@acme.example"), SENDER)
    assert b.wanted == ["payroll software"]


def test_a_contact_added_later_inherits_the_reading(db):
    db.upsert_lead(_lead("jane@acme.example", RULES))
    db.upsert_lead({"email": "vendors@acme.example", "organization": "Acme"})
    data = json.loads(db.get_lead("vendors@acme.example")["data"])
    assert data["outreach"]["policy"] == "ask-first"
    b = build_brief(db.get_lead("vendors@acme.example"), SENDER)
    assert b.wanted == ["payroll software"]


def test_people_can_be_filtered_by_outreach_txt(db, set_setting):
    from openleads.workspace import people
    db.upsert_lead(_lead("jane@acme.example", RULES))
    db.upsert_lead(_lead("ann@beta.example", dict(RULES, policy="no-cold-email",
                                                   wanted=["catering"]), first_name="Ann"))
    db.upsert_lead(_lead("bob@gamma.example", first_name="Bob"))
    set_setting("sender_context", "Payroll software for small teams.")

    def emails(**f):
        return sorted(r["email"] for r in people.search(db, f)["rows"])
    assert emails(outreach="any") == ["ann@beta.example", "jane@acme.example"]
    assert emails(outreach="none") == ["bob@gamma.example"]
    assert emails(outreach="no-cold-email") == ["ann@beta.example"]
    assert emails(outreach="ask-first") == ["jane@acme.example"]
    assert emails(outreach="wanted") == ["jane@acme.example"]
    assert people.matching_emails(db, {"outreach": "wanted"}) == ["jane@acme.example"]
    assert people.facets(db, {"outreach": "wanted"})["total"] == 1
    set_setting("sender_context", "Catering for office lunches.")
    assert emails(outreach="wanted") == ["ann@beta.example"]
