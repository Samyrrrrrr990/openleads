"""The Signal trigger: a workflow that runs when something changes at a company."""
from datetime import datetime, timedelta

import pytest

from openleads import signals
from openleads.automate.workflow import executor, nodes, runner, store
from openleads.automate.workflow.runtime import RUN, TEST

NOW = datetime(2026, 12, 2, 10, 0)


@pytest.fixture()
def db(tmp_path, monkeypatch):
    monkeypatch.setenv("OPENLEADS_HOME", str(tmp_path))
    from openleads.db import DB
    d = DB(path=str(tmp_path / "ol.db"))
    d.upsert_lead({"email": "ada@acme.com", "first_name": "Ada", "organization": "Acme"})
    d.upsert_lead({"email": "bob@acme.com", "first_name": "Bob", "organization": "Acme"})
    d.upsert_lead({"email": "cy@beta.com", "first_name": "Cy", "organization": "Beta"})
    yield d
    d.close()


def _sig(db, kind, domain, title, ts, **detail):
    signals.record(db, {"kind": kind, "key": f"{kind}:{domain}:{title}", "domain": domain,
                        "name": domain.split(".")[0].title(), "title": title, "detail": detail,
                        "evidence": f"https://{domain}/evidence"}, ts=ts)


def G(*params_nodes, **trigger):
    return {"name": "wf", "active": True,
            "nodes": [{"id": "t", "type": "trigger.signal", "params": trigger},
                      {"id": "tag", "type": "tag", "params": {"tags": "signal"}}],
            "edges": [{"from": "t", "from_port": "out", "to": "tag"}]}


def run(g, db, mode=RUN, now=NOW):
    store.save(db, g)
    return executor.run(store.get(db, "wf"), db=db, mode=mode, services={}, now=now)


def out_of(res):
    return {r["id"]: r for r in res["nodes"]}["t"]["out"]["out"]


def test_signal_trigger_is_in_the_catalog_and_fires_on_every_wake_up():
    assert "trigger.signal" in {c["type"] for c in nodes.catalog()}
    g = {"nodes": [{"id": "t", "type": "trigger.signal", "params": {}}]}
    assert runner.due_triggers(g, {}, NOW) == ["t"]


def test_company_signals_pass_on_the_contacts_saved_there(db):
    from openleads.workspace import tags
    t = NOW.timestamp()
    _sig(db, "hiring", "acme.com", "Hiring for sales: Account Executive", t - 3600,
         jobs=[{"title": "Account Executive", "sales": True}], sales=["Account Executive"])
    res = run(G(kind="hiring"), db)
    assert out_of(res) == 2
    assert tags.for_contact(db, "ada@acme.com") == ["signal"]
    assert tags.for_contact(db, "cy@beta.com") == []
    assert run(G(kind="hiring"), db, now=NOW + timedelta(hours=1))["status"] == "empty"


def test_kind_and_words_narrow_it(db):
    t = NOW.timestamp()
    _sig(db, "stack", "acme.com", "Added Crisp, removed Intercom", t - 60,
         added=["Crisp"], removed=["Intercom"])
    _sig(db, "hiring", "beta.com", "Hiring: Designer", t - 50, jobs=[{"title": "Designer"}])
    assert out_of(run(G(kind="any", match="intercom"), db)) == 2      # Acme's two people


def test_the_first_run_looks_back_only_so_far(db):
    t = NOW.timestamp()
    _sig(db, "hiring", "acme.com", "Hiring: Old role", t - 30 * 86400)
    assert run(G(kind="any", lookback_days=7), db)["status"] == "empty"


def test_places_new_on_the_map_pass_on_the_business(db):
    t = NOW.timestamp()
    signals.record(db, {"kind": "opening", "key": "opening:node/1", "domain": "brightsmiles.com",
                        "name": "Bright Smiles", "title": "Bright Smiles is new on the map",
                        "detail": {"website": "https://brightsmiles.com", "address": "12 Main St",
                                   "phone": "+1 512 555 0100"},
                        "evidence": "https://www.openstreetmap.org/node/1"}, ts=t - 60)
    store.save(db, G(kind="opening"))
    res = executor.run(store.get(db, "wf"), db=db, mode=TEST, services={}, now=NOW)
    [item] = {r["id"]: r for r in res["nodes"]}["t"]["samples"]["out"]
    assert item["organization"] == "Bright Smiles" and item["domain"] == "brightsmiles.com"
    assert item["signal"] == "you just opened" and not item.get("email")


def test_a_test_run_doesnt_use_up_the_signals(db):
    t = NOW.timestamp()
    _sig(db, "hiring", "acme.com", "Hiring: Engineer", t - 60, jobs=[{"title": "Engineer"}])
    store.save(db, G(kind="any"))
    executor.run(store.get(db, "wf"), db=db, mode=TEST, services={}, now=NOW)
    assert out_of(run(G(kind="any"), db)) == 2


@pytest.mark.parametrize("kind,detail,phrase", [
    ("hiring", {"jobs": [{"title": "Engineer"}, {"title": "Account Executive", "sales": True}]},
     "you're hiring for Account Executive"),
    ("hiring", {"jobs": [{"title": "Engineer"}]}, "you're hiring for Engineer"),
    ("stack", {"added": ["Crisp"], "removed": ["Intercom"]}, "you just added Crisp"),
    ("stack", {"added": [], "removed": ["Intercom"]}, "you moved off Intercom"),
    ("opening", {}, "you just opened"),
])
def test_the_signal_reads_as_a_phrase_for_templates(kind, detail, phrase):
    assert nodes.signal_phrase(kind, detail) == phrase


def test_templates_can_say_what_changed():
    from openleads.workspace import templates
    values = templates.context_for({"email": "ada@acme.com", "first_name": "Ada",
                                    "signal": "you're hiring for Account Executive"})
    text, missing = templates.render("Saw {{signal|your news}}, {{first_name}}.", values)
    assert text == "Saw you're hiring for Account Executive, Ada." and not missing
    text, _ = templates.render("Saw {{signal|your news}}.", templates.context_for({}))
    assert text == "Saw your news."


def test_sales_matches_sales_roles_without_the_word(db):
    t = NOW.timestamp()
    _sig(db, "hiring", "acme.com", "Started hiring: Account Executive", t - 60,
         jobs=[{"title": "Account Executive", "sales": True}], sales=["Account Executive"],
         first=True)
    _sig(db, "hiring", "beta.com", "Started hiring: Designer", t - 50,
         jobs=[{"title": "Designer", "sales": False}], sales=[], first=True)
    assert out_of(run(G(kind="hiring", match="sales"), db)) == 2      # Acme's two, not Beta's


# --- what the email writer does with it ------------------------------------------------- #
@pytest.fixture()
def home(tmp_path, monkeypatch):
    monkeypatch.setenv("OPENLEADS_HOME", str(tmp_path))
    from openleads import settings
    settings.set("sender_name", "Sam")
    settings.set("sender_context", "We help sales teams ramp new reps faster.")


def _item(**signal):
    return {"email": "ada@acme.com", "first_name": "Ada", "organization": "Acme",
            "title": "VP Sales", **signal}


def test_a_hiring_signal_becomes_the_opening_line(home):
    from openleads.writing import build_brief, write_email
    item = _item(signal_kind="hiring", signal_role="Account Executive",
                 signal_title="Hiring for sales: Account Executive",
                 signal_evidence="https://jobs.ashbyhq.com/acme/1")
    s = build_brief(item).signal("hiring")
    assert s["detail"] == "Account Executive" and s["source"] == "their job board"
    d = write_email(item)
    assert d.angle == "mutual-signal"
    assert "is hiring for an Account Executive" in d.body


def test_stack_and_opening_signals_open_the_email_too(home):
    from openleads.writing import write_email
    d = write_email(_item(signal_kind="stack", signal_change="added Crisp",
                          signal_title="Added Crisp, removed Intercom"))
    assert d.angle == "mutual-signal" and "just added Crisp" in d.body
    d = write_email({"email": "hello@brightsmiles.com", "organization": "Bright Smiles",
                     "signal_kind": "opening", "signal_title": "Bright Smiles is new on the map"})
    assert "opening" in d.body.lower() and "Bright Smiles" in d.body


def test_a_role_starting_with_a_vowel_gets_an():
    from openleads.writing.keyless import article
    assert article("Account Executive") == "an" and article("SDR") == "an"
    assert article("Designer") == "a" and article("Head of Sales") == "a"


def test_the_signal_templates_run(db):
    from openleads.automate.workflow import templates
    from openleads.workspace import drafts as draftsmod
    from openleads.workspace import tasks
    t = NOW.timestamp()
    _sig(db, "hiring", "acme.com", "Hiring for sales: Account Executive", t - 3600,
         jobs=[{"title": "Account Executive", "sales": True}], sales=["Account Executive"])
    _sig(db, "launch", "beta.com", "Set up careers.beta.com, a careers site", t - 3600,
         names=[{"name": "careers.beta.com", "hint": "a careers site"}])
    for key, name in (("hiring-for-sales", "hire"), ("new-site-or-repo", "look")):
        g = {**templates.instantiate(key, name=name), "active": True}
        store.save(db, g)
        for trig in [n["id"] for n in g["nodes"] if n["type"] == "trigger.signal"]:
            executor.run(store.get(db, name), db=db, mode=RUN, services={}, now=NOW,
                         triggers=[trig])
    waiting = draftsmod.waiting(db)
    assert len(waiting) == 1 and waiting[0]["email"].endswith("@acme.com")    # one per company
    assert "Account Executive" in waiting[0]["body"]
    [task] = [x for x in tasks.list_tasks(db, bucket="open") if "beta" in (x.get("contact") or "")]
    assert task["title"] == "Beta: Set up careers.beta.com, a careers site"
    assert task["note"] == "https://beta.com/evidence"                    # the signal link
