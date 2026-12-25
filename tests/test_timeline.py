"""openleads log: what changed on a company's website, from archived copies (no network)."""
import json

import pytest

from openleads import cli, cli_log, timeline
from openleads.cache.store import MemoryCache

FILL = "<p>" + "We make software for teams. " * 30 + "</p>"


def home(h1, tools="", logos=()):
    wall = "<p>Trusted by</p>" + "".join(f'<img alt="{n} logo" src="/{n}.svg">' for n in logos) if logos else ""
    return f"<html><head><title>Acme</title>{tools}</head><body><h1>{h1}</h1>{FILL}{wall}<p>End.</p></body></html>"


def plans(**amounts):
    rows = "".join(f"<div><h3>{n}</h3><p>{a} <!-- -->per user/month</p></div>" for n, a in amounts.items())
    return f"<html><head><title>Pricing</title></head><body><h1>Pricing</h1>{rows}{FILL}</body></html>"


INTERCOM = '<script src="https://widget.intercom.io/widget/x"></script>'
CRISP = '<script src="https://client.crisp.chat/l.js"></script>'


class Archive:
    """Stands in for web.archive.org: {path: {timestamp: html}}."""

    def __init__(self, pages):
        self.pages, self.asked = pages, []

    def __call__(self, url, *a, **kw):
        self.asked.append(url)
        if "/cdx/" in url:
            path = url.split("url=acme.com/")[1].split("&")[0]
            rows = [[ts, f"https://acme.com/{path}", f"D{i}"] for i, ts in enumerate(sorted(self.pages.get(path, {})))]
            return json.dumps([["timestamp", "original", "digest"], *rows] if rows else [])
        ts, page = url.split("/web/")[1].split("id_/")
        got = self.pages[page.split("acme.com/")[1]][ts]
        if isinstance(got, Exception):
            raise got
        return got


@pytest.fixture
def archive(monkeypatch):
    def use(pages):
        a = Archive(pages)
        monkeypatch.setattr("openleads._http._open", a)
        monkeypatch.setattr("openleads._http._sleep", lambda s: None)
        return a
    return use


def ts(year, month=1):
    return f"{year}{month:02d}15000000"


# --- facts ------------------------------------------------------------------------------- #

def test_prices_and_the_plans_they_belong_to():
    amounts, named = timeline.pricing(plans(Free="$0", Basic="$8", Business="$14"))
    assert amounts == {"$": [0, 8, 14]} and named == {"Free": "$0", "Basic": "$8", "Business": "$14"}


def test_plan_name_on_the_same_line_as_the_price():
    assert timeline.pricing("<div>Plus $14 per user/month</div>")[1] == {"Plus": "$14"}


@pytest.mark.parametrize("text", [
    "We raised $20 million from people who believe in us and our plans for the future",
    "Save $200 per year when you pay annually", "Teams move $4B through our platform per month",
    "Get $500 in credits per user when you sign up with a friend today or tomorrow"])
def test_amounts_that_are_not_prices(text):
    assert timeline.pricing(f"<p>{text}</p>")[0] == {}


def test_a_tag_with_a_bracket_in_an_attribute():
    page = """<h3>Basic</h3><p><b data-x='<span style="a">$8</span>'>$8 per user/month</b></p>"""
    assert timeline.pricing(page) == ({"$": [8]}, {"Basic": "$8"})


def test_animated_headline_is_said_once():
    say = "The product system for teams"
    assert timeline.headline(f"<h1><span>{say}</span> <span>{say}</span> <span>{say} and</span></h1>") == say


def test_a_challenge_page_is_not_a_copy_of_the_site():
    assert timeline.facts("<title>Just a moment...</title>" + FILL, "home", "acme.com") == {"ok": False}


def test_the_frameworks_a_site_is_built_with_are_left_out():
    got = timeline.facts(home("Plan your product", INTERCOM + '<script id="__NEXT_DATA__"></script>'), "home", "acme.com")
    assert got["stack"] == ["Intercom"]


# --- changes ----------------------------------------------------------------------------- #

def shot(year, page="home", **kw):
    return timeline.Shot(page=page, ts=ts(year), url=f"https://acme.com/{'' if page == 'home' else page}", **kw)


def test_a_price_change_names_the_plan():
    c, = timeline.changes([shot(2022, "pricing", prices={"$": [8, 12]}, plans={"Basic": "$8", "Business": "$12"}),
                           shot(2023, "pricing", prices={"$": [8, 14]}, plans={"Basic": "$8", "Business": "$14"})])
    assert (c.kind, c.text, c.was, c.now) == ("pricing", "Business $12 to $14", "$8, $12", "$8, $14")
    assert (c.by, c.after) == ("2023-01-15", "2022-01-15")
    assert c.evidence == f"https://web.archive.org/web/{ts(2023)}/https://acme.com/pricing"


def test_a_value_that_flickers_once_is_not_a_change():
    assert timeline.changes([shot(y, headline=h) for y, h in
                             ((2020, "Plan work"), (2021, "Try our beta"), (2022, "Plan work"))]) == []


def test_two_currencies_are_never_compared():
    assert timeline.changes([shot(2021, "pricing", prices={"$": [8]}), shot(2022, "pricing", prices={"€": [9]}),
                             shot(2023, "pricing", prices={"$": [8]})]) == []


def test_a_tool_must_be_gone_twice_to_count_as_removed():
    once = [shot(2020, stack=["Intercom"]), shot(2021, stack=["Intercom"]), shot(2022, stack=[])]
    assert timeline.changes(once) == []
    c, = timeline.changes(once + [shot(2023, stack=[])])
    assert (c.by, c.removed, c.text) == ("2022-01-15", ["Intercom"], "removed Intercom")


def test_a_copy_without_a_logo_wall_says_nothing_about_customers():
    c, = timeline.changes([shot(2020, customers=["Ramp"]), shot(2021, customers=[]),
                           shot(2022, customers=["Ramp", "Vercel"])])
    assert c.added == ["Vercel"] and c.removed == []


# --- reading ------------------------------------------------------------------------------ #

def test_read_puts_it_together_and_a_second_run_reads_nothing_again(archive):
    a = archive({"": {ts(2021): home("Track your issues", INTERCOM), ts(2022): home("Track your issues", INTERCOM),
                      ts(2023): home("Plan your product", CRISP), ts(2024): home("Plan your product", CRISP)},
                 "pricing": {ts(2021): plans(Basic="$8"), ts(2024): plans(Basic="$10")}})
    cache = MemoryCache()
    r = timeline.read("https://www.acme.com/about", cache=cache)
    assert [(c.kind, c.text) for c in r.changes] == [
        ("pricing", "Basic $8 to $10"), ("headline", '"Plan your product"'), ("stack", "added Crisp; removed Intercom")]
    assert (r.shots, r.copies, r.first, r.last, r.error) == (6, 6, "2021-01-15", "2024-01-15", "")
    assert r.today["pricing"] == "$10" and r.today["stack"] == ["Crisp"]
    before = len(a.asked)
    again = timeline.read("acme.com", cache=cache)
    assert again.changes == r.changes and len(a.asked) == before


def test_a_wide_gap_is_narrowed_down(archive):
    months = {ts(2022, m): plans(Basic="$8" if m < 9 else "$10") for m in range(1, 13)}
    archive({"pricing": months})
    r = timeline.read("acme.com", kinds=("pricing",), shots=2, probes=5)
    c, = r.changes
    assert (c.after, c.by) == ("2022-08-15", "2022-09-15")
    assert r.shots < r.copies


def test_copies_that_fail_are_counted_not_guessed(archive):
    archive({"": {ts(2021): home("Track your issues"), ts(2022): OSError("reset"), ts(2023): home("Plan your product")}})
    r = timeline.read("acme.com")
    assert r.unread == 1 and "didn't load" in r.partial and len(r.changes) == 1


def test_errors_say_which_kind(archive, monkeypatch):
    archive({})
    assert "no copies of acme.com" in timeline.read("acme.com").error
    assert "doesn't look like a website" in timeline.read("acme").error
    monkeypatch.setattr("openleads._http._open", lambda *a, **k: (_ for _ in ()).throw(OSError("down")))
    assert "didn't answer" in timeline.read("acme.com").error


# --- the command --------------------------------------------------------------------------- #

def test_the_command(archive, capsys):
    archive({"pricing": {ts(2021): plans(Basic="$8"), ts(2024): plans(Basic="$10")}})
    assert cli.main(["log", "acme.com", "--only", "pricing"]) == 0
    out = capsys.readouterr().out
    assert "Basic $8 to $10" in out and "2024-01-15" in out and "web.archive.org/web/2024" in out
    assert cli.main(["log", "acme.com", "--json"]) == 0
    assert json.loads(capsys.readouterr().out)["changes"][0]["was"] == "$8"
    assert cli.main(["log", "acme.com", "--since", "soon"]) == 2


@pytest.mark.parametrize("said, want", [
    ("history of linear.app", ("linear.app", "")), ("pricing history of notion.so?", ("notion.so", "pricing")),
    ("when did linear.app change its pricing", ("linear.app", "pricing")),
    ("what's changed at www.acme.com", ("acme.com", "")), ("history of dentists", None), ("find dentists", None)])
def test_asking_in_words(said, want):
    assert cli_log.log_request(said) == want


def test_the_page_escapes_what_a_website_said():
    from openleads import timeline_page
    from openleads.timeline import Change, Timeline
    bad = Change("headline", "2025-01-02", "2024-12-01", '"<script>x</script>"', was="<b>old</b>",
                 evidence="https://web.archive.org/web/20250102/https://a.com/", before="javascript:alert(1)")
    page = timeline_page.render(Timeline("a.com", [bad], shots=2, copies=9, first="2024-12-01", last="2025-01-02"))
    assert "<script" not in page and "<b>old" not in page and "javascript:" not in page
    assert "1 change in 2 of 9 archived copies, 2024-12 to 2025-01" in page
    assert 'href="https://web.archive.org/web/20250102/https://a.com/"' in page


def test_a_copy_that_did_not_load_is_not_waited_for_again(monkeypatch):
    from openleads import timeline
    from openleads.cache.store import MemoryCache
    asked = []
    monkeypatch.setattr("openleads._http.get_text", lambda url, **k: asked.append(url))
    cache = MemoryCache()
    for _ in range(2):
        assert timeline._shot("home", ("20240101000000", "https://a.com/"), "a.com", cache) is None
    assert len(asked) == 1


def test_a_long_price_list_says_what_moved():
    from openleads.timeline import price_text
    assert price_text("$", [0, 8], [0, 10]) == "$0, $10"
    assert price_text("$", [0, 5, 10, 20, 50], [5, 10, 20, 40]) == "added $40; removed $50"


def test_free_coming_and_going_is_not_a_price_change():
    from openleads.timeline import Shot, changes
    shots = [Shot("pricing", f"202{i}0101000000", "https://a.com/pricing", prices={"$": p})
             for i, p in enumerate(([0, 8], [0, 8], [8], [8], [0, 9], [0, 9]))]
    assert [c.text for c in changes(shots)] == ["$0, $9"]


def test_a_title_that_only_names_the_site_is_no_headline():
    from openleads.timeline import _bare
    assert all(_bare(t, "https://www.figma.com/") for t in ("Figma", "figma.com", "Welcome to FIGMA.COM", "Figma - Login"))
    assert not _bare("Figma: the collaborative interface design tool", "https://www.figma.com/")


def test_a_free_plan_never_gets_a_price():
    from openleads.timeline import plan_moves
    assert plan_moves({"Free": "$0", "Pro": "$8"}, {"Free": "$4,500", "Pro": "$10"}) == ["Pro $8 to $10"]


def test_an_amount_you_must_spend_is_not_a_price():
    from openleads.timeline import pricing
    page = ("<p>Pro</p><p>$8.75 per user/month</p><p>If you plan to spend at least $5,000 USD, we can invoice you "
            "annually.</p><p>Includes $10 in credits per month</p><p>Teams with more than $300 per month</p>")
    assert pricing(page)[0] == {"$": [8.75]}


def test_two_plans_with_one_name_are_not_a_price_rise():
    from openleads.timeline import plan_moves
    assert plan_moves({"Copilot": "$10"}, {"Copilot": "$100"}, "$10, $39, $100") == []
    assert plan_moves({"Basic": "$8"}, {"Basic": "$10"}, "$0, $10, $16") == ["Basic $8 to $10"]
