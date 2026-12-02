"""News signals: a workspace company launches or reaches the front page on Hacker News,
matched by the story's own link, never by the company's name."""
from datetime import datetime, timedelta

import pytest

from openleads import signals
from openleads.signals import news

T0 = 1_796_000_000.0
DAY = 86400.0


def hit(i, title, url, points=100, comments=10):
    return {"objectID": str(i), "title": title, "url": url, "points": points,
            "num_comments": comments, "created_at": "2026-12-01T10:00:00Z"}


class Search:
    def __init__(self, hits=None, down=False):
        self.hits, self.down, self.calls = list(hits or []), down, []

    def __call__(self, url):
        self.calls.append(url)
        return None if self.down else {"hits": list(self.hits)}


@pytest.fixture()
def db(tmp_path, monkeypatch):
    monkeypatch.setenv("OPENLEADS_HOME", str(tmp_path))
    from openleads.db import DB
    d = DB(path=str(tmp_path / "ol.db"))
    d.execute("INSERT INTO accounts (domain, name, website) VALUES ('acme.com', 'Acme', "
              "'https://acme.com')")
    yield d
    d.close()


@pytest.mark.parametrize("url,ok", [
    ("https://acme.com/blog/postgres", True),
    ("https://www.acme.com", True),
    ("https://newsletter.acme.com/p/x", True),
    ("https://acmes.com/blog", False),             # the search is fuzzy; the host is not
    ("https://notacme.com", False),
    ("https://techcrunch.com/acme-raises", False),  # about them, not theirs
    ("", False),
])
def test_only_stories_on_the_company_own_site_count(url, ok):
    assert news.on_site(url, "acme.com") is ok


def test_launches_always_count_show_hn_needs_a_few_points_and_stories_the_front_page():
    assert news.counts(hit(1, "Launch HN: Acme (YC W26) - Payroll for robots", "", points=1))
    assert news.counts(hit(2, "Show HN: Hoglog - read logs fast", "", points=news.SHOW_POINTS))
    assert not news.counts(hit(3, "Show HN: Hoglog", "", points=1))
    assert news.counts(hit(4, "Moving off DuckDB", "", points=news.POINTS))
    assert not news.counts(hit(5, "Moving off DuckDB", "", points=news.POINTS - 1))


@pytest.mark.parametrize("title,item", [
    ("Show HN: Hoglog – read logs fast", "Show HN for Hoglog"),
    ("Show HN: Hoglog, a log viewer", "Show HN for Hoglog, a log viewer"),
    ("Launch HN: Resend (YC W23) - Email API", "Launch HN"),
    ("Moving our warehouse off DuckDB", "\"Moving our warehouse off DuckDB\" on Hacker News"),
])
def test_each_story_reads_as_words_an_email_can_use(title, item):
    assert news.item({"title": title}) == item


def test_a_story_becomes_one_signal_once_linked_to_its_discussion(db):
    search = Search([hit(11, "Moving our warehouse off DuckDB", "https://acme.com/blog/duckdb", 188),
                     hit(12, "Air Force news", "https://acmes.com/x", 500),
                     hit(13, "A small post", "https://acme.com/blog/small", 3)])
    out = news.check(db, fetch_json=search, now=T0)
    assert out["checked"] == 1 and out["signals"] == 1 and out["stories"] == 1
    (sig,) = signals.recent(db, kind="news")
    assert sig["title"] == "On Hacker News: Moving our warehouse off DuckDB (188 points)"
    assert sig["evidence"] == "https://news.ycombinator.com/item?id=11"
    assert sig["label"] == "On Hacker News"
    assert [s["id"] for s in sig["detail"]["stories"]] == ["11"]
    assert "acme.com" in search.calls[0] and "created_at_i%3E" in search.calls[0]
    # the next day the same story is old news
    assert news.check(db, fetch_json=search, now=T0 + DAY + 1)["signals"] == 0


def test_launches_lead_and_a_story_that_grows_later_still_counts(db):
    search = Search([hit(21, "Big post", "https://acme.com/a", 300),
                     hit(22, "Show HN: Hoglog - logs", "https://acme.com/hoglog", 2)])
    news.check(db, fetch_json=search, now=T0)
    assert [s["detail"]["stories"][0]["id"] for s in signals.recent(db, kind="news")] == ["21"]
    search.hits[1]["points"] = 40                   # the Show HN caught on overnight
    assert news.check(db, fetch_json=search, now=T0 + DAY + 1)["signals"] == 1
    newest = signals.recent(db, kind="news")[0]
    assert newest["detail"]["stories"][0]["item"] == "Show HN for Hoglog"


def test_a_company_comes_up_about_daily_and_a_failed_lookup_is_counted(db):
    search = Search([])
    assert news.check(db, fetch_json=search, now=T0)["checked"] == 1
    assert news.check(db, fetch_json=search, now=T0 + 3600)["checked"] == 0
    assert news.check(db, fetch_json=search, now=T0 + DAY)["checked"] == 1
    assert news.check(db, fetch_json=Search(down=True), domains=["acme.com"],
                      now=T0 + DAY)["unreachable"] == 1


def test_the_budget_caps_lookups(db):
    for i in range(5):
        db.execute("INSERT INTO accounts (domain, name) VALUES (?, ?)", (f"c{i}.com", f"C{i}"))
    search = Search([])
    assert news.check(db, fetch_json=search, now=T0, budget=2)["queries"] == 2
    assert len(search.calls) == 2


def test_the_scheduler_asks_hourly_and_can_be_turned_off(db, monkeypatch, set_setting):
    from openleads.automate import scheduler
    monkeypatch.setattr(news, "check", lambda db, **kw: {"checked": 0})
    t0 = datetime(2026, 12, 2, 9, 0)
    assert scheduler.news_step(db, now=t0) == {"checked": 0}
    assert scheduler.news_step(db, now=t0 + timedelta(minutes=30)) is None
    set_setting("signals_news", "false")
    assert scheduler.news_step(db, now=t0 + timedelta(hours=3)) is None


def test_the_email_opens_with_the_story(db):
    from openleads.automate.workflow.nodes import signal_fields, signal_phrase
    from openleads.outreach import compose
    detail = {"stories": [{"id": "1", "title": "Show HN: Hoglog - logs", "item": "Show HN for Hoglog"}]}
    assert signal_phrase("news", detail) == "your Show HN for Hoglog"
    lead = {"email": "ada@acme.com", "first_name": "Ada", "organization": "Acme",
            "domain": "acme.com", **signal_fields({"kind": "news", "title": "x"}, detail)}
    body = compose.draft(lead).body
    assert "Saw Acme's Show HN for Hoglog" in body


def test_one_click_drafts_work_for_news(db):
    from openleads.signals import act
    db.execute("INSERT INTO leads (email, first_name, organization, domain) VALUES "
               "('ada@acme.com', 'Ada', 'Acme', 'acme.com')")
    news.check(db, fetch_json=Search([hit(31, "Launch HN: Acme (YC W26) - Payroll",
                                          "https://acme.com", 9)]), now=T0)
    (sig,) = signals.recent(db, kind="news")
    out = act.draft(db, sig["id"], now=T0)
    assert len(out["queued"]) == 1
    body = db.query_one("SELECT body FROM drafts WHERE id=?", (out["queued"][0]["id"],))["body"]
    assert "Launch HN" in body


@pytest.mark.parametrize("text", [
    "when a company is on Hacker News, write an email",
    "when a company launches on HN create a task",
    "whenever a company in my workspace hits the front page, email them",
    "when a company posts a Show HN, write to them",
])
def test_workflows_can_start_from_hacker_news(text):
    from openleads.automate.workflow import describe
    trig, words = describe._signal_trigger(text)
    assert trig["params"] == {"kind": "news"} and words == "when a company is on Hacker News"


def test_the_cli(db, monkeypatch, capsys):
    from openleads import cli
    monkeypatch.setattr(news, "_fetch_json", Search([hit(41, "Moving off DuckDB",
                                                         "https://acme.com/blog", 120)]))
    monkeypatch.setattr("openleads.db.db_path", lambda: db.path)
    assert cli.main(["signals", "news", "acme.com"]) == 0
    out = capsys.readouterr().out
    assert "Checked 1 company" in out and "Moving off DuckDB (120 points)" in out
    assert "news.ycombinator.com/item?id=41" in out


@pytest.mark.parametrize("url,ok", [
    ("https://huggingface.co/blog/huggingface/state-of-os", True),
    ("https://huggingface.co", True),
    ("https://huggingface.co/nari-labs/Qwen3.8-27B-GGUF", False),   # a user's model
    ("https://huggingface.co/spaces/someone/demo", False),
    ("https://someone.github.io/project", False),
    ("https://github.blog/changelog", True),
])
def test_on_sites_that_host_their_users_work_only_the_company_own_pages_count(url, ok):
    domain = "github.blog" if "github.blog" in url else (
        "github.io" if "github.io" in url else "huggingface.co")
    assert news.on_site(url, domain) is ok
