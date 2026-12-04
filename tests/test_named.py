"""customers-of: the customers a company names on its own site."""
import json

from openleads import cli_named, named

HOME = """<html><head><title>Acme | Scheduling for studios</title></head><body>
<nav><a href="/customers">Customers</a></nav>
<h2>Trusted by 5,000+ studios</h2>
<div class="logos">
  <picture><img src="/l/ot.png" alt="Orangetheory"></picture>
  <img src="/l/db.png" alt="Drybar logo">
  <div role="img" aria-label="Solidcore logo"><svg viewBox="0 0 1 1"><path d="M0"/></svg></div>
  <img src="/l/x.png" alt="pricing-icon-3.png">
  <a href="https://www.burnbootcamp.com/"><img src="/l/bbc.png" alt="Burn Boot Camp"></a>
</div>
<p>Plans for every size.</p>
<h2>Backed by the best investors</h2>
<div><img alt="Sequoia"><img alt="Accel"><img alt="Index Ventures"><img alt="Benchmark"><img alt="Greylock"></div>
<p>Integrates with</p>
<div><img alt="Stripe"><img alt="Zoom"></div>
<a href="/customers/northwind-dental">Northwind story</a>
<a href="/customers/fintech">Fintech</a>
<img alt="Mario P. — Mario’s AC &amp; Heating">
</body></html>"""

INDEX = """<html><body><h1>Customer stories</h1>
<a href="https://acme.example/customers/globex">Globex</a>
<a href="/customers/page">More</a></body></html>"""

STORY_NW = """<html><body><h1>How Northwind Dental fills its chairs</h1>
<p>Northwind Dental runs four clinics.</p><a href="https://northwinddental.com">Visit</a>
<a href="https://twitter.com/northwind">tw</a></body></html>"""

STORY_GLOBEX = """<html><body><h1>Globex grows</h1><p>Globex Corp uses Acme.</p></body></html>"""


def _fetcher(pages):
    calls = []

    def fetch(url):
        calls.append(url)
        return pages.get(url, "")
    fetch.calls = calls
    return fetch


SITE = {
    "https://acme.example": HOME,
    "https://acme.example/customers": INDEX,
    "https://acme.example/customers/northwind-dental": STORY_NW,
    "https://acme.example/customers/globex": STORY_GLOBEX,
    "https://orangetheory.com": "<title>Orangetheory Fitness | Workouts</title>",
    "https://solidcore.com": "<title>Pilates studio in Boston</title>",
    "https://globex.com": "<title>Globex | Industrial</title>",
}


def test_logo_wall_after_a_cue_keeps_names_and_skips_junk():
    got = named.logo_names(HOME, own="Acme")
    names = [n for n, _, _ in got]
    assert names[:4] == ["Orangetheory", "Drybar", "Solidcore", "Burn Boot Camp"]
    assert all("png" not in n for n in names)
    assert got[0][1].startswith("Trusted by 5,000+")
    assert dict((n, h) for n, _, h in got)["Burn Boot Camp"] == "https://www.burnbootcamp.com/"


def test_investor_and_integration_logos_are_not_customers():
    names = [n for n, _, _ in named.logo_names(HOME, own="Acme")]
    for not_customer in ("Sequoia", "Accel", "Benchmark", "Stripe", "Zoom"):
        assert not_customer not in names


def test_a_long_uncued_logo_strip_counts_and_a_short_one_does_not():
    strip = "<p>Product</p>" + "".join(f'<svg role="img" aria-label="{n}"></svg>'
                                         for n in ("OpenAI", "Vercel", "Ramp", "Figma", "Brex"))
    assert [n for n, _, _ in named.logo_names(strip)] == ["OpenAI", "Vercel", "Ramp", "Figma", "Brex"]
    assert named.logo_names("<p>Product</p><img alt='OpenAI'><img alt='Vercel'>") == []


def test_svg_title_is_a_label():
    page = "<p>Trusted by teams</p>" + "".join(f"<svg><title>{n}</title><path/></svg>" for n in ("Ramp", "Brex"))
    assert [n for n, _, _ in named.logo_names(page)] == ["Ramp", "Brex"]


def test_clean_name():
    assert named.clean_name("Anthropic logo") == "Anthropic"
    assert named.clean_name("Customer.io") == "Customer.io"
    assert named.clean_name("Hero Image") == ""
    assert named.clean_name("Headshot of Kat Crichton") == ""
    assert named.clean_name("Capterra Shortlist") == ""
    assert named.clean_name("Winter 2026 Easiest to Use") == ""
    assert named.clean_name("Acme", own="Acme") == ""


def test_story_links_skip_categories_and_paging():
    links = named.story_links(HOME + INDEX, "acme.example")
    assert [s for _, s in links] == ["northwind-dental", "globex"]


def test_name_in_text_and_slug_name():
    assert named.name_in_text("researchgate", ["Why ResearchGate moved", "researchgate"]) == "ResearchGate"
    assert named.name_in_text("ycombinator", ["Y Combinator uses it"]) == "Y Combinator"
    assert named.slug_name("retention-com") == "Retention.com"
    assert named.slug_name("dental-intelligence") == "Dental Intelligence"


def test_linked_domain_matches_the_name_not_any_link():
    assert named.linked_domain("Northwind Dental", STORY_NW, "acme.example") == "northwinddental.com"
    assert named.linked_domain("Globex", '<a href="https://twitter.com/globex">x</a>', "acme.example") == ""


def test_title_check_needs_a_distinctive_name():
    words = {"oscar", "october", "boom"}
    assert named.distinctive("Orangetheory", words)
    assert not named.distinctive("October", words)
    assert not named.distinctive("Oscar", words)
    assert named.distinctive("Burn Boot Camp", words)
    assert not named.distinctive("Prime IV Hydration and Wellness", words)
    assert named.title_says("The Lash Lounge", "<title>Eyelash Extensions | The Lash Lounge</title>")
    assert named.title_says("Orangetheory", "<title>Orangetheory Fitness</title>")
    assert named.title_says("Anthropic", "<title>Home \\ Anthropic</title>")
    assert not named.title_says("Lightspeed", "<title>Options, Stocks, Futures Trading Platform, Lightspeed</title>")
    assert named.distinctive("Kalshi", words) and not named.distinctive("Brex", words)
    assert not named.title_says("Solidcore", "<title>Pilates studio | [solidcore] fitness</title>")


def test_read_puts_it_together(monkeypatch):
    monkeypatch.setattr(named, "_WORDS", {"oscar"})
    fetch = _fetcher(SITE)
    res = named.read("https://www.acme.example/", fetch=fetch)
    by = {n.name: n for n in res.names}
    assert res.pages == ["https://acme.example", "https://acme.example/customers"]
    nw = by["Northwind Dental"]
    assert (nw.found, nw.domain, nw.domain_from) == ("case study", "northwinddental.com", "case study link")
    assert nw.source == "https://acme.example/customers/northwind-dental"
    assert (by["Globex"].domain, by["Globex"].domain_from) == ("globex.com", "its own site's title")
    assert by["Orangetheory"].domain == "orangetheory.com"
    assert by["Orangetheory"].domain_from == "its own site's title"
    assert by["Solidcore"].domain == ""                     # its title doesn't say the name
    assert by["Burn Boot Camp"].domain == "burnbootcamp.com"
    assert by["Burn Boot Camp"].domain_from == "logo link"
    assert by["Mario’s AC & Heating"].found == "testimonial"
    assert "Acme" not in by and "Fintech" not in by and "Sequoia" not in by
    assert "https://drybar.com" in fetch.calls and "https://oscar.com" not in fetch.calls


def test_read_without_title_checks_opens_no_other_sites():
    fetch = _fetcher(SITE)
    named.read("acme.example", fetch=fetch, check_titles=False)
    assert all(u.startswith("https://acme.example") for u in fetch.calls)


def test_read_reports_an_unreadable_site():
    assert named.read("acme.example", fetch=_fetcher({})).error == "couldn't read https://acme.example"
    assert named.read("not a site", fetch=_fetcher({})).error


def test_save_adds_companies_list_and_notes(tmp_path, monkeypatch):
    monkeypatch.setenv("OPENLEADS_HOME", str(tmp_path))
    from openleads.db import DB
    from openleads.workspace import companies, lists, notes
    res = named.read("acme.example", fetch=_fetcher(SITE), check_titles=False)
    db = DB(str(tmp_path / "t.db"))
    try:
        out = named.save(res, db)
        assert out["list"] == "Named by acme.example" and out["saved"] == 2 and out["new"] == 2
        assert companies.get(db, "northwinddental.com")["name"] == "Northwind Dental"
        lst = lists.by_name(db, "Named by acme.example", "companies")
        assert set(lists.members(db, lst["id"])) == {"northwinddental.com", "burnbootcamp.com"}
        body = notes.for_ref(db, "company", "northwinddental.com")[0]["body"]
        assert "acme.example/customers/northwind-dental" in body
        assert named.save(res, db)["new"] == 0              # again: nothing duplicated
    finally:
        db.close()


def test_named_request():
    assert cli_named.named_request("who uses linear.app") == "linear.app"
    assert cli_named.named_request("who are intercom.com's customers?") == "intercom.com"
    assert cli_named.named_request("posthog.com’s customers") == "posthog.com"
    assert cli_named.named_request("customers named on https://www.mindbodyonline.com") == "mindbodyonline.com"
    assert cli_named.named_request("customers for acme.com") is None
    assert cli_named.named_request("who would buy from acme.com") is None


def test_cli_json(monkeypatch, capsys, tmp_path):
    monkeypatch.setenv("OPENLEADS_HOME", str(tmp_path))
    real = named.read
    monkeypatch.setattr(named, "read", lambda d, cache=None, check_titles=True:
                        real(d, fetch=_fetcher(SITE), check_titles=False))
    from openleads import cli
    assert cli.main(["customers-of", "acme.example", "--json"]) == 0
    data = json.loads(capsys.readouterr().out)
    assert data["site"] == "acme.example" and data["saved"] is None
    assert any(n["name"] == "Northwind Dental" for n in data["names"])


def test_cli_table(monkeypatch, capsys, tmp_path):
    monkeypatch.setenv("OPENLEADS_HOME", str(tmp_path))
    real = named.read
    monkeypatch.setattr(named, "read", lambda d, cache=None, check_titles=True:
                        real(d, fetch=_fetcher(SITE), check_titles=False))
    from openleads import cli
    assert cli.main(["customers-of", "acme.example"]) == 0
    out = capsys.readouterr().out
    assert "Customers acme.example names on its site" in out
    assert "northwinddental.com" in out and "--save" in out


def test_a_logo_with_a_case_study_takes_its_link(monkeypatch):
    home = ('<p>Trusted by teams</p><img alt="Northwind Dental"><img alt="Drybar">'
            '<a href="/customers/northwind-dental">Read</a>')
    fetch = _fetcher({"https://acme.example": home,
                      "https://acme.example/customers/northwind-dental": STORY_NW})
    res = named.read("acme.example", fetch=fetch, check_titles=False)
    nw = [n for n in res.names if n.name == "Northwind Dental"]
    assert len(nw) == 1
    assert (nw[0].found, nw[0].domain, nw[0].context) == ("case study", "northwinddental.com", "Trusted by teams")


def test_a_name_that_is_a_domain_is_its_site():
    home = '<p>Trusted by</p><img alt="Crypto.com"><img alt="Frame.io logo">'
    res = named.read("acme.example", fetch=_fetcher({"https://acme.example": home}), check_titles=False)
    assert [(n.name, n.domain, n.domain_from) for n in res.names] == [
        ("Crypto.com", "crypto.com", "its name"), ("Frame.io", "frame.io", "its name")]


def _stub_read(monkeypatch):
    real = named.read
    monkeypatch.setattr(named, "read", lambda d, cache=None, check_titles=True:
                        real(d, fetch=_fetcher(SITE), check_titles=False))


def test_saying_who_uses_routes_here(monkeypatch, capsys, tmp_path):
    monkeypatch.setenv("OPENLEADS_HOME", str(tmp_path))
    _stub_read(monkeypatch)
    from openleads import cli
    assert cli.main(["who uses acme.example"], _tips=False) == 0
    assert "Customers acme.example names on its site" in capsys.readouterr().out


def test_mcp_named_customers(monkeypatch, tmp_path):
    from openleads import mcp
    from openleads.autopilot import scopes
    monkeypatch.setenv("OPENLEADS_HOME", str(tmp_path))
    _stub_read(monkeypatch)
    out = mcp.call_tool("named_customers", {"site": "acme.example"})
    assert out["saved"] is None and any(n["domain"] == "northwinddental.com" for n in out["names"])
    out = mcp.call_tool("named_customers", {"site": "acme.example", "save": True})
    assert out["saved"]["list"] == "Named by acme.example"
    assert scopes.capability("named_customers") == "find"
    tool = next(t for t in mcp.all_tools() if t["name"] == "named_customers")
    assert tool["annotations"]["readOnlyHint"] is False


def test_new_commands_get_no_moved_tip():
    from openleads import cli
    assert "customers-of" not in cli.HOME_OF and "lookalike" not in cli.HOME_OF
    assert "customers-of" in cli.RELATED["customers"]
