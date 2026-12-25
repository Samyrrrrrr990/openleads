"""openleads.toml, plan and apply: a pipeline kept as files (no network)."""
import csv
import json

import pytest

from openleads import ascode, cli
from openleads.models import CSV_FIELDS

TOML = '''
[find.dentists]
query = "dentists in Austin"
count = 5

[watch]
companies = ["https://www.linear.app/pricing", "notion.so"]
'''
ALLOWED = (True, "")
THEN = {"headline": "Plan it", "pricing": {"shown": "$8, $12", "plans": {"Basic": "$8", "Business": "$12"}},
        "customers": ["Acme", "Bolt"], "software": ["Linear", "Slack"]}


def row(email, first="A"):
    return {**{k: "" for k in CSV_FIELDS}, "Email": email, "First Name": first}


def run(root, cfg, now=THEN, leads=("a@x.com",), today="2026-12-24", allowed=ALLOWED):
    p = ascode.plan(root, cfg, looker=lambda d, k: now, finder=lambda **k: [row(e) for e in leads], allowed=allowed)
    return p, ascode.apply(root, cfg, p, today)


def test_the_config():
    cfg = ascode.parse(TOML)
    assert cfg.companies == ["linear.app", "notion.so"] and cfg.changes == ascode.WATCHABLE
    assert cfg.finds == {"dentists": {"query": "dentists in Austin", "count": 5, "verified_only": True}}


@pytest.mark.parametrize("text, says", [
    ("", "nothing to do"), ("[find.x]\ncount = 3", "needs a query"), ("[finds]\na = 1", "isn't a section"),
    ('[find.x]\nquery = "a"\ncount = 0', "from 1 to"), ('[find.X]\nquery = "a"', "lower-case"),
    ('[find.x]\nquery = "a"\nlimit = 2', "no setting called limit"), ('[watch]\ncompanies = ["acme"]', "websites"),
    ('[watch]\ncompanies = ["a.com"]\nchanges = ["mood"]', "can be"),
    ('[watch]\ncompanies = ["a.com"]\n[output]\nfolder = "../x"', "inside the repository")])
def test_config_mistakes_say_what_to_fix(text, says):
    with pytest.raises(ascode.ConfigError, match=says):
        ascode.parse(text)


def test_plan_writes_nothing_and_apply_writes_it(tmp_path):
    cfg = ascode.parse(TOML)
    p = ascode.plan(tmp_path, cfg, looker=lambda d, k: THEN, finder=lambda **k: [row("a@x.com")], allowed=ALLOWED)
    assert [s.sign for s in p.steps] == ["+", "+", "+"] and not list(tmp_path.iterdir())
    written = ascode.apply(tmp_path, cfg, p, "2026-12-24")
    assert written == ["pipeline/leads/dentists.csv", "pipeline/companies/linear.app.json",
                       "pipeline/companies/notion.so.json", "pipeline/CHANGES.md"]
    p, written = run(tmp_path, cfg)
    assert [s.sign for s in p.steps] == ["=", "=", "="] and written == []


def test_leads_are_added_and_never_dropped(tmp_path):
    cfg = ascode.parse(TOML)
    run(tmp_path, cfg, leads=("b@x.com", "a@x.com"))
    p, _ = run(tmp_path, cfg, leads=("A@x.com", "c@x.com"))
    assert p.steps[0].text == "1 new lead (3 in all)"
    with (tmp_path / "pipeline/leads/dentists.csv").open(encoding="utf-8", newline="") as f:
        assert [r["Email"] for r in csv.DictReader(f)] == ["a@x.com", "b@x.com", "c@x.com"]


def test_a_company_that_changed(tmp_path):
    cfg = ascode.parse('[watch]\ncompanies = ["a.com"]')
    run(tmp_path, cfg)
    now = {**THEN, "headline": "Plan and build", "software": ["Linear", "OpenAI", "Slack"],
           "pricing": {"shown": "$10, $12", "plans": {"Basic": "$10", "Business": "$12"}}}
    p, _ = run(tmp_path, cfg, now, today="2026-12-25")
    assert p.steps[0].sign == "~" and p.steps[0].text == (
        'headline: "Plan it" to "Plan and build"; pricing: Basic $8 to $10; software: added OpenAI')
    changes = (tmp_path / "pipeline/CHANGES.md").read_text(encoding="utf-8")
    assert changes.index("2026-12-25") < changes.index("2026-12-24") and changes.count("# Changes") == 1


def test_gone_takes_two_looks_and_a_page_that_failed_says_nothing():
    said, state = ascode.differences(THEN, {"customers": ["Acme"]})
    assert said == [] and state["customers"] == ["Acme", "Bolt"] and state["missing"] == {"customers": ["Bolt"]}
    assert ascode.differences(state, {}) == ([], state)
    assert ascode.differences(state, {"customers": ["Acme", "Bolt"]}) == ([], THEN)
    said, state = ascode.differences(state, {"customers": ["Acme"]})
    assert said == ["customers: removed Bolt"] and state["customers"] == ["Acme"] and "missing" not in state


def test_a_price_in_another_currency_is_not_a_change():
    said, _ = ascode.differences(THEN, {"pricing": {"shown": "\u20ac9", "plans": {"Basic": "\u20ac9"}}})
    assert said == []


def test_two_runs_in_one_day_share_a_heading(tmp_path):
    cfg = ascode.parse('[watch]\ncompanies = ["a.com"]')
    run(tmp_path, cfg)
    run(tmp_path, cfg, {**THEN, "headline": "New"})
    text = (tmp_path / "pipeline/CHANGES.md").read_text(encoding="utf-8")
    assert text.count("## 2026-12-24") == 1 and text.count("- **a.com**") == 2


def test_a_website_cannot_write_markup_or_mention_people():
    p = ascode.Plan([ascode.Step("~", "a.com", 'headline: "x" to "<img src=x> @octocat [y](http://z)\n# hi"')])
    out = ascode.markdown(p)
    assert "@octocat" not in out and "<img" not in out and "[y](" not in out and out.count("\n") == 1


@pytest.mark.parametrize("env, seen, ok", [
    ({}, "public", True), ({"GITHUB_ACTIONS": "true"}, "private", True), ({"GITHUB_ACTIONS": "true"}, "internal", True),
    ({"GITHUB_ACTIONS": "true"}, "public", False), ({"GITHUB_ACTIONS": "true"}, "", False)])
def test_people_are_never_written_in_a_public_repository(env, seen, ok):
    assert ascode.may_hold_people(env, lambda e: seen)[0] is ok


def test_a_public_repository_still_watches_companies(tmp_path):
    p, written = run(tmp_path, ascode.parse(TOML), allowed=(False, "this repository is public"))
    assert p.steps[0].sign == "!" and "public" in p.steps[0].text
    assert not (tmp_path / "pipeline/leads").exists() and "pipeline/companies/linear.app.json" in written


def test_the_commands(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(ascode, "look", lambda d, k: THEN)
    monkeypatch.delenv("GITHUB_OUTPUT", raising=False)
    where = ["--dir", str(tmp_path)]
    assert cli.main(["plan", *where]) == 2 and "--init" in capsys.readouterr().err
    assert cli.main(["plan", "--init", *where]) == 0
    flow = (tmp_path / ".github/workflows/openleads.yml").read_text(encoding="utf-8")
    assert "openleads/pipeline@v" in flow and "{" not in flow
    assert cli.main(["plan", *where]) == 0
    assert "2 changes. Nothing was written" in capsys.readouterr().out and not (tmp_path / "pipeline").exists()
    out = tmp_path / "out"
    monkeypatch.setenv("GITHUB_OUTPUT", str(out))
    assert cli.main(["apply", *where, "--summary", str(tmp_path / "news.md"), "--json"]) == 0
    assert len(json.loads(capsys.readouterr().out)["written"]) == 3
    assert out.read_text() == "changes=2\nfolder=pipeline\n" and "linear.app" in (tmp_path / "news.md").read_text()
