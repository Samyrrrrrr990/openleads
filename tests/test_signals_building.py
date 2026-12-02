"""Building signals: a workspace company publishes a new public repo, found through the
GitHub organization its own homepage links to."""
from datetime import datetime, timedelta, timezone

import pytest

from openleads import signals
from openleads.signals import building

T0 = 1_796_000_000.0
DAY = 86400.0


def iso(ts):
    return datetime.fromtimestamp(ts, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def repo(i, name, at=T0 - 300 * DAY, org="Acme", fork=False, archived=False, desc=""):
    return {"id": i, "name": name, "full_name": f"{org}/{name}", "fork": fork,
            "archived": archived, "description": desc, "language": "Python",
            "html_url": f"https://github.com/{org}/{name}", "created_at": iso(at)}


HOME = '<a href="https://github.com/Acme">GitHub</a> <a href="https://github.com/Acme/sdk">SDK</a>'


class Web:
    def __init__(self, pages, apis, limited=False):
        self.pages, self.apis, self.limited, self.calls = pages, apis, limited, []

    def text(self, url):
        self.calls.append(url)
        return self.pages.get(url.rstrip("/"))

    def json(self, url):
        self.calls.append(url)
        if self.limited:
            return 403, None
        org = url.split("/orgs/")[1].split("/")[0]
        if org not in self.apis:
            return 404, None
        return 200, self.apis[org]


def run(db, web, **kw):
    return building.check(db, fetch_text=web.text, fetch_json=web.json, **kw)


@pytest.fixture()
def db(tmp_path, monkeypatch):
    monkeypatch.setenv("OPENLEADS_HOME", str(tmp_path))
    from openleads.db import DB
    d = DB(path=str(tmp_path / "ol.db"))
    d.execute("INSERT INTO accounts (domain, name, website) VALUES ('acme.com', 'Acme', "
              "'https://acme.com')")
    yield d
    d.close()


@pytest.mark.parametrize("html,org", [
    (HOME, "Acme"),
    ('<a href="https://github.com/acme-inc/">x</a><a href="https://github.com/features">y</a>',
     "acme-inc"),
    ('<a href="https://www.github.com/Acme?tab=repos">x</a>', "Acme"),
    ('<a href="https://github.com/sponsors/someone">x</a><a href="https://github.com/login">', ""),
    ('<a href="https://gist.github.com/Acme/abc">x</a>', ""),
    ("<p>no links</p>", ""),
])
def test_the_org_comes_from_the_company_own_homepage(html, org):
    assert building.org_from(html) == org


def test_the_first_look_is_a_baseline_then_new_repos_are_signals(db):
    repos = [repo(1, "sdk"), repo(2, "docs")]
    web = Web({"https://acme.com": HOME}, {"Acme": repos})
    out = run(db, web, now=T0)
    assert out == {**out, "checked": 1, "baseline": 1, "signals": 0}
    repos.insert(0, repo(3, "agent-kit", at=T0 + DAY, desc="Build agents on Acme"))
    repos.insert(0, repo(4, "someones-fork", at=T0 + DAY, fork=True))
    out = run(db, web, now=T0 + 8 * DAY)
    assert out["signals"] == 1
    [s] = signals.recent(db)
    assert s["kind"] == "building"
    assert s["title"] == "Published agent-kit on GitHub: Build agents on Acme"
    assert s["evidence"] == "https://github.com/Acme/agent-kit"
    assert s["detail"]["org"] == "Acme" and s["detail"]["repos"][0]["name"] == "agent-kit"
    assert run(db, web, now=T0 + 16 * DAY)["signals"] == 0


def test_several_repos_make_one_signal_and_old_ones_are_not_news(db):
    repos = [repo(1, "sdk")]
    web = Web({"https://acme.com": HOME}, {"Acme": repos})
    run(db, web, now=T0)
    repos[:0] = [repo(5, "cli", at=T0 + DAY), repo(4, "mcp", at=T0 + 2 * DAY),
                 repo(3, "examples", at=T0 + 3 * DAY), repo(2, "moved-in", at=T0 - 90 * DAY)]
    run(db, web, now=T0 + 8 * DAY)
    [s] = signals.recent(db)
    assert s["title"] == "Published 3 repos on GitHub: examples, mcp and 1 more"


def test_no_org_link_means_no_lookup(db):
    web = Web({"https://acme.com": "<p>hello</p>"}, {"Acme": [repo(1, "sdk")]})
    out = run(db, web, now=T0)
    assert out["no_org"] == 1 and not any("api.github.com" in c for c in web.calls)


def test_a_person_account_is_not_an_org(db):
    web = Web({"https://acme.com": HOME}, {})                       # /orgs/Acme is a 404
    out = run(db, web, now=T0)
    assert out["no_org"] == 1 and out["checked"] == 0


def test_the_rate_limit_stops_the_run(db):
    db.execute("INSERT INTO accounts (domain, name) VALUES ('beta.io', 'Beta')")
    web = Web({"https://acme.com": HOME, "https://beta.io": HOME}, {}, limited=True)
    out = run(db, web, now=T0)
    assert out["limited"] is True and out["checked"] == 0
    assert sum("api.github.com" in c for c in web.calls) == 1


def test_a_company_comes_up_about_weekly(db):
    web = Web({"https://acme.com": HOME}, {"Acme": [repo(1, "sdk")]})
    assert run(db, web, now=T0)["checked"] == 1
    assert run(db, web, now=T0 + 3600)["checked"] == 0               # not due yet
    assert run(db, web, now=T0 + 8 * DAY)["checked"] == 1


def test_the_scheduler_checks_hourly_and_can_be_turned_off(db, monkeypatch, set_setting):
    from openleads.automate import scheduler
    monkeypatch.setattr(building, "check", lambda db, **kw: {"checked": 0})
    t0 = datetime(2026, 12, 2, 9, 0)
    assert scheduler.building_step(db, now=t0) == {"checked": 0}
    assert scheduler.building_step(db, now=t0 + timedelta(minutes=30)) is None
    set_setting("signals_building", "false")
    assert scheduler.building_step(db, now=t0 + timedelta(hours=3)) is None


def test_the_email_opens_with_the_repo(db):
    from openleads.automate.workflow.nodes import signal_fields, signal_phrase
    from openleads.outreach import compose
    detail = {"org": "Acme", "repos": [{"name": "agent-kit", "full_name": "Acme/agent-kit"}]}
    assert signal_phrase("building", detail) == "you just published agent-kit on GitHub"
    lead = {"email": "ada@acme.com", "first_name": "Ada", "organization": "Acme",
            "domain": "acme.com", **signal_fields({"kind": "building", "title": "x"}, detail)}
    assert "agent-kit" in compose.draft(lead).body


def test_workflows_can_start_from_a_new_repo():
    from openleads.automate.workflow import describe
    trig, words = describe._signal_trigger("when a company publishes a new repo, create a task")
    assert trig["params"] == {"kind": "building"} and words == "when a company publishes a new repo"


def test_the_cli(db, monkeypatch, capsys):
    from openleads import cli
    repos = [repo(1, "sdk")]
    web = Web({"https://acme.com": HOME}, {"Acme": repos})
    monkeypatch.setattr(building, "_fetch_text", web.text)
    monkeypatch.setattr(building, "_fetch_json", web.json)
    monkeypatch.setattr("openleads.db.db_path", lambda: db.path)
    assert cli.main(["signals", "repos", "acme.com"]) == 0
    assert "1 looked at for the first time" in capsys.readouterr().out
    repos.insert(0, repo(2, "agent-kit", at=datetime.now().timestamp() - DAY))
    assert cli.main(["signals", "repos", "acme.com"]) == 0
    assert "Published agent-kit on GitHub" in capsys.readouterr().out
