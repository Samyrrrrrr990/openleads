"""Hiring signals: new postings on a workspace company's public job board."""
import pytest

from openleads import signals
from openleads.db import DB
from openleads.signals import hiring

T0 = 1_795_564_800.0          # 2026-11-25


@pytest.fixture
def db(tmp_path):
    d = DB(tmp_path / "w.db")
    d.execute("INSERT INTO accounts (domain, name, website) VALUES (?,?,?)",
              ("acme.com", "Acme", "https://acme.com"))
    yield d
    d.close()


def gh(*jobs):
    return {"jobs": [{"id": n, "title": t, "absolute_url": f"https://boards.greenhouse.io/acme/jobs/{n}",
                      "location": {"name": "Austin"}, "first_published": "2026-11-30T10:00:00-05:00"}
                     for n, t in jobs]}


class Web:
    """Pages by URL; job-board API answers by URL; counts every request."""

    def __init__(self, pages=None, api=None):
        self.pages = pages or {}
        self.api = api or {}
        self.asked = []

    def text(self, url):
        self.asked.append(url)
        return self.pages.get(url)

    def json(self, url):
        self.asked.append(url)
        return self.api.get(url)


HOME = '<a href="https://boards.greenhouse.io/acme">Jobs</a>'
API = "https://boards-api.greenhouse.io/v1/boards/acme/jobs"


def run(db, web, now=T0, **kw):
    return hiring.check(db, fetch_text=web.text, fetch_json=web.json, now=now, **kw)


# --- finding the board ------------------------------------------------------------------ #
@pytest.mark.parametrize("html,board", [
    ('<a href="https://boards.greenhouse.io/acme">', "greenhouse:acme"),
    ('<a href="https://job-boards.greenhouse.io/acme/jobs/123">', "greenhouse:acme"),
    ('<script src="https://boards.greenhouse.io/embed/job_board/js?for=acme"></script>',
     "greenhouse:acme"),
    ('<a href="https://jobs.lever.co/acme-inc/abc">', "lever:acme-inc"),
    ('<a href="https://jobs.eu.lever.co/acme">', "lever-eu:acme"),
    ('<a href="https://jobs.ashbyhq.com/acme/embed">', "ashby:acme"),
    ('<a href="https://apply.workable.com/acme/">', "workable:acme"),
    ('<a href="https://apply.workable.com/j/81B46579FE">', ""),
    ('<a href="/about">About</a>', ""),
])
def test_board_links(html, board):
    assert hiring.find_board(html) == board


def test_the_most_linked_board_wins():
    html = ('<a href="https://jobs.lever.co/old">' + '<a href="https://jobs.ashbyhq.com/acme/1">'
            '<a href="https://jobs.ashbyhq.com/acme/2">')
    assert hiring.find_board(html) == "ashby:acme"


def test_careers_links_on_the_same_site_only():
    html = ('<a href="/careers">Careers</a><a href="https://other.com/jobs">x</a>'
            '<a href="https://acme.com/company/join-us#open">Join</a><a href="/blog">b</a>')
    assert hiring.careers_links(html, "https://acme.com/") == [
        "https://acme.com/careers", "https://acme.com/company/join-us"]


# --- reading postings ------------------------------------------------------------------- #
def test_postings_from_each_board():
    [g] = hiring.jobs_from("greenhouse", gh((7, "Account Executive")))
    assert g == {"id": "7", "title": "Account Executive",
                 "url": "https://boards.greenhouse.io/acme/jobs/7", "location": "Austin",
                 "team": "", "posted": "2026-11-30", "sales": True}
    [lv] = hiring.jobs_from("lever", [{"id": "a1", "text": "Engineer", "hostedUrl": "https://jobs.lever.co/acme/a1",
                                       "categories": {"location": "Remote", "team": "R&D"},
                                       "createdAt": 1_795_564_800_000}])
    assert (lv["id"], lv["posted"], lv["team"], lv["sales"]) == ("a1", "2026-11-25", "R&D", False)
    ash = hiring.jobs_from("ashby", {"jobs": [
        {"id": "x", "title": "SDR", "jobUrl": "u", "location": "NYC", "team": "Sales",
         "publishedAt": "2026-11-29T00:00:00+00:00"},
        {"id": "hidden", "title": "Secret", "jobUrl": "u", "isListed": False}]})
    assert [j["id"] for j in ash] == ["x"] and ash[0]["sales"]
    [wk] = hiring.jobs_from("workable", {"jobs": [{"shortcode": "ABC", "title": "Designer",
                                                  "url": "https://apply.workable.com/j/ABC",
                                                  "city": "Berlin", "country": "Germany",
                                                  "published_on": "2026-11-28"}]})
    assert (wk["id"], wk["location"], wk["posted"]) == ("ABC", "Berlin, Germany", "2026-11-28")
    assert hiring.jobs_from("greenhouse", {"error": "no board"}) is None


# --- the check -------------------------------------------------------------------------- #
def test_first_look_is_a_baseline_then_new_postings_are_signals(db):
    web = Web({"https://acme.com": HOME}, {API: gh((1, "Engineer"))})
    out = run(db, web)
    assert out == {"checked": 1, "with_board": 1, "no_board": 0, "unreachable": 0, "signals": 0}
    web.api[API] = gh((1, "Engineer"), (2, "Account Executive"), (3, "SDR"), (4, "Designer"))
    out = run(db, web, now=T0 + 86400)
    assert out["signals"] == 1
    [s] = signals.recent(db)
    assert s["kind"] == "hiring" and s["name"] == "Acme"
    assert s["title"] == "Hiring for sales: Account Executive, SDR and 1 more"
    assert s["evidence"] == "https://boards.greenhouse.io/acme/jobs/2"
    assert s["detail"]["count"] == 3 and s["detail"]["sales"] == ["Account Executive", "SDR"]
    assert s["detail"]["board_url"] == "https://boards.greenhouse.io/acme"
    assert run(db, web, now=T0 + 2 * 86400)["signals"] == 0        # nothing new: nothing said


def test_the_board_is_remembered_for_a_month(db):
    web = Web({"https://acme.com": HOME}, {API: gh((1, "Engineer"))})
    run(db, web)
    run(db, web, now=T0 + 7 * 86400)
    assert web.asked.count("https://acme.com") == 1
    run(db, web, now=T0 + 31 * 86400)
    assert web.asked.count("https://acme.com") == 2


def test_the_board_can_be_on_the_careers_page(db):
    web = Web({"https://acme.com": '<a href="/careers">Careers</a>',
               "https://acme.com/careers": '<iframe src="https://jobs.ashbyhq.com/acme/embed">'},
              {"https://api.ashbyhq.com/posting-api/job-board/acme": {"jobs": []}})
    out = run(db, web)
    assert out["with_board"] == 1 and db.kv_get("hiring_board:acme.com")["board"] == "ashby:acme"


def test_no_board_found_is_said_and_not_guessed(db):
    web = Web({"https://acme.com": "<p>hello</p>"})
    out = run(db, web)
    assert out["no_board"] == 1 and not any("greenhouse" in u or "lever" in u for u in web.asked)


def test_an_unreachable_board_changes_nothing(db):
    web = Web({"https://acme.com": HOME}, {API: gh((1, "Engineer"))})
    run(db, web)
    web.api.pop(API)
    out = run(db, web, now=T0 + 86400)
    assert out["unreachable"] == 1 and out["signals"] == 0
    web.api[API] = gh((1, "Engineer"))
    assert run(db, web, now=T0 + 2 * 86400)["signals"] == 0


def test_first_postings_after_none(db):
    web = Web({"https://acme.com": HOME}, {API: {"jobs": []}})
    run(db, web)
    web.api[API] = gh((9, "Founding Engineer"))
    run(db, web, now=T0 + 86400)
    [s] = signals.recent(db)
    assert s["title"] == "Started hiring: Founding Engineer" and s["detail"]["first"] is True


def test_signals_land_on_the_company_timeline(db):
    from openleads.workspace import activity
    web = Web({"https://acme.com": HOME}, {API: gh((1, "Engineer"))})
    run(db, web)
    web.api[API] = gh((1, "Engineer"), (2, "Designer"))
    run(db, web, now=T0 + 86400)
    [row] = [r for r in activity.timeline(db, "account", "acme.com") if r["kind"] == "signal"]
    assert row["summary"] == "Hiring: Designer"


# --- where it shows up ------------------------------------------------------------------ #
def test_cli_hiring(db, monkeypatch, capsys):
    from openleads import cli
    monkeypatch.setattr("openleads.db.db_path", lambda: db.path)
    calls = []
    monkeypatch.setattr(hiring, "check", lambda d, **kw: calls.append(kw) or {
        "checked": 3, "with_board": 2, "no_board": 1, "unreachable": 0, "signals": 0})
    assert cli.main(["signals", "hiring", "acme.com"]) == 0
    out = capsys.readouterr().out
    assert "Checked 3 companies" in out and "2 have a public job board" in out
    assert calls == [{"domains": ["acme.com"]}]


def test_scheduled_runs_check_job_boards_once_a_week(db, monkeypatch):
    from datetime import datetime, timedelta

    from openleads import settings
    from openleads.automate import scheduler
    calls = []
    monkeypatch.setattr(hiring, "check", lambda d, **kw: calls.append(1) or {"checked": 1})
    t0 = datetime(2026, 12, 2, 9, 0)
    assert scheduler.hiring_step(db, now=t0) == {"checked": 1}
    assert scheduler.hiring_step(db, now=t0 + timedelta(days=2)) is None
    assert scheduler.hiring_step(db, now=t0 + timedelta(days=8)) == {"checked": 1}
    settings.set("signals_hiring", False)
    assert scheduler.hiring_step(db, now=t0 + timedelta(days=30)) is None
    assert len(calls) == 2
