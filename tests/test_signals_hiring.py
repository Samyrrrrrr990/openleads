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
    assert out == {"checked": 1, "with_board": 1, "no_board": 0, "unreachable": 0, "signals": 0,
                   "hn": 0}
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


# --- Hacker News "Who is hiring" ---------------------------------------------------------- #
LATEST = ("https://hn.algolia.com/api/v1/search_by_date?tags=story,author_whoishiring"
          "&query=hiring&hitsPerPage=5")
THREAD = "https://hn.algolia.com/api/v1/items/900"


def hn(*posts, title="Ask HN: Who is hiring? (December 2026)", at=T0 - 86400):
    stories = {"hits": [{"objectID": "899", "title": "Ask HN: Who wants to be hired? (December 2026)",
                         "created_at_i": at},
                        {"objectID": "900", "title": title, "created_at_i": at}]}
    tree = {"id": 900, "children": [{"id": cid, "text": text, "author": "x", "children": []}
                                    for cid, text in posts]}
    return {LATEST: stories, THREAD: tree}


ACME_AE = ('Acme | Account Executive | NYC or REMOTE | <a href="https:&#x2F;&#x2F;acme.com&#x2F;'
           'jobs">https://acme.com/jobs</a><p>We sell to dentists.')


def test_a_post_in_who_is_hiring_is_a_hiring_signal(db):
    web = Web({"https://acme.com": "<p>no board</p>"},
              hn((901, ACME_AE), (902, 'Other | Engineer | <a href="https://other.io">x</a>')))
    out = run(db, web)
    assert out["hn"] == 1 and out["signals"] == 1
    [s] = signals.recent(db)
    assert s["title"] == "Hiring for sales: Account Executive (Hacker News)"
    assert s["evidence"] == "https://news.ycombinator.com/item?id=901"
    assert s["detail"]["source"] == "hn" and s["detail"]["sales"] == ["Account Executive"]
    assert run(db, web, now=T0 + 86400)["signals"] == 0            # once per post


def test_the_post_must_link_the_company_own_site(db):
    named_only = 'Acme | Account Executive | <a href="https://acme.io">acme.io</a>'
    web = Web({"https://acme.com": "<p>x</p>"}, hn((903, named_only)))
    assert run(db, web)["signals"] == 0                             # same name, other company


def test_a_subdomain_link_counts(db):
    post = 'Acme | Backend Engineer | REMOTE | <a href="https://careers.acme.com/x">apply</a>'
    web = Web({"https://acme.com": "<p>x</p>"}, hn((904, post)))
    run(db, web)
    [s] = signals.recent(db)
    assert s["title"] == "Hiring: Backend Engineer (Hacker News)"


def test_only_the_current_who_is_hiring_thread(db):
    web = Web({"https://acme.com": "<p>x</p>"}, hn((905, ACME_AE), at=T0 - 60 * 86400))
    assert run(db, web)["hn"] == 0                                  # last month's thread
    web = Web({"https://acme.com": "<p>x</p>"},
              hn((906, ACME_AE), title="Ask HN: Freelancer? Seeking freelancer?"))
    assert run(db, web)["hn"] == 0


def test_no_thread_is_quiet(db):
    out = run(db, Web({"https://acme.com": "<p>x</p>"}))
    assert out["hn"] == 0 and out["signals"] == 0


@pytest.mark.parametrize("line,role,sales", [
    ("PostHog | Full-Time | Technical CSMs, SRE, PM (Observability), AI Research Engineer, "
     "Technical Support Engineers | REMOTE (all remote) | PostHog makes your product self-driving.",
     "Technical CSMs, SRE and 3 more", False),
    ("Shepherd | AI-native commercial insurance platform | SF", "", False),
    ("Acme | NYC | Account Executive, SDR | $120k", "Account Executive and SDR", True),
    ("Tasig | Founding engineer, as an owner | Remote", "Founding engineer", False),
])
def test_roles_from_a_post_line(line, role, sales):
    assert hiring._hn_role(line) == (role, sales)


def test_a_free_mail_apply_address_matches_nobody(db):
    db.execute("INSERT INTO accounts (domain, name) VALUES ('gmail.com', 'Gmail')")
    post = 'Tiny Co | Engineer | Email <a href="mailto:founder@gmail.com">founder@gmail.com</a>'
    web = Web({"https://acme.com": "<p>x</p>"}, hn((907, post)))
    assert run(db, web)["hn"] == 0
