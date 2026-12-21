"""Start from your website: `openleads customers acme.com` reads the site, names who
buys from it (each with the words on the site that point to it), finds them, saves
them to a list and, if asked, queues first emails for approval."""
import json

import pytest

from openleads import cli_customers, customers
from openleads.customers import Audience, CustomerPlan, Site
from openleads.models import Lead

DENTAL = """<html><head><title>ToothBook | Online booking for dental practices</title>
<meta name="description" content="ToothBook fills empty chairs with online booking and
reminders built for independent dental practices. Set up in a day.">
<script>var developers = "ignore me";</script><style>.x{}</style></head>
<body><nav><a href="/pricing">Pricing</a> <a href="/industries/orthodontics">Ortho</a>
<a href="https://other.com/for-dentists">elsewhere</a></nav>
<h1>Fill every chair</h1>
<p>Trusted by 2,000+ dental practices across the US.</p>
<h2>Orthodontists love it too</h2>
<p>Our API lets developers sync appointments.</p>
<footer>We're a marketing agency? No. Contact us.</footer>
</body></html>"""


def site_of(html, domain="toothbook.com", extra=None):
    pages = {f"https://{domain}": html}
    pages.update(extra or {})
    return customers.parse_site(domain, pages)


# --- reading a site ---------------------------------------------------------------- #
@pytest.mark.parametrize("raw,want", [
    ("https://www.Acme.com/pricing?x=1", "acme.com"), ("acme.com", "acme.com"),
    ("http://app.acme.io:8080/", "app.acme.io"), ("ops@acme.com", "acme.com"),
])
def test_clean_domain(raw, want):
    assert customers.clean_domain(raw) == want


def test_visible_text_skips_scripts_styles_and_page_chrome():
    s = site_of(DENTAL)
    text = s.text
    assert "ignore me" not in text and ".x{}" not in text
    assert "Contact us" not in text                       # footer is chrome
    assert "Trusted by 2,000+ dental practices across the US." in s.lines
    assert s.headings[:2] == ["Fill every chair", "Orthodontists love it too"]
    assert s.title.startswith("ToothBook")


def test_reads_pages_about_who_its_for_on_the_same_site_only():
    links = customers.extra_pages(DENTAL, "toothbook.com")
    assert links == ["https://toothbook.com/industries/orthodontics", "https://toothbook.com/pricing"]


def test_read_site_follows_those_links(monkeypatch):
    fetched = []

    def get_text(url, **kw):
        fetched.append(url)
        return {"https://toothbook.com": DENTAL,
                "https://toothbook.com/industries/orthodontics": "<h1>Built for orthodontists</h1>",
                }.get(url)
    monkeypatch.setattr("openleads._http.get_text", get_text)
    s = customers.read_site("https://www.toothbook.com/")
    assert s.domain == "toothbook.com" and not s.error
    assert "Built for orthodontists" in s.headings
    assert fetched[0] == "https://toothbook.com"


def test_an_unreadable_site_says_so(monkeypatch):
    monkeypatch.setattr("openleads._http.get_text", lambda url, **kw: None)
    p = customers.plan("blocked.com", use_model=False)
    assert p.error and "blocked.com" in p.error and not p.audiences
    assert customers.read_site("not a site").error


# --- the rules --------------------------------------------------------------------- #
def test_rules_find_the_buyer_and_quote_the_site():
    auds = customers.rule_audiences(site_of(DENTAL))
    assert auds[0].who == "dentists" and auds[0].local
    assert auds[0].quote in site_of(DENTAL).text          # verbatim from the page
    assert "dental" in auds[0].quote.lower()


def test_a_passing_mention_is_not_a_market():
    auds = customers.rule_audiences(site_of(DENTAL))
    # "Our API lets developers sync appointments" is one body mention, no cue.
    assert "developers" not in [a.who for a in auds]


def test_describing_yourself_is_not_describing_your_buyer():
    html = ("<title>Northside</title><h1>We're a marketing agency in Leeds</h1>"
            "<p>We're a marketing agency that builds websites for restaurants and cafés.</p>"
            "<p>Restaurant marketing that fills tables.</p>")
    whos = [a.who for a in customers.rule_audiences(site_of(html, "northside.co.uk"))]
    assert whos[0] == "restaurants" and "marketing agencies" not in whos


def test_a_product_named_for_them_counts():
    html = ("<title>Follow Up | The real estate CRM top teams run on</title>"
            "<h1>Real Estate CRM</h1><p>Connect every lead source.</p>")
    assert customers.rule_audiences(site_of(html, "fub.com"))[0].who == "real estate agents"


def test_developer_tools_name_the_language():
    html = ("<title>Pyq: queues for Python developers</title><h1>Built for developers</h1>"
            "<p>pip install pyq. Works with Python 3.8+. Python first.</p>")
    a = customers.rule_audiences(site_of(html, "pyq.dev"))[0]
    assert a.who == a.search == "python developers" and not a.local


def test_rules_say_when_the_site_names_no_buyer(monkeypatch):
    p = customers.plan_from_site(site_of("<title>Hello</title><p>Welcome to our home.</p>"),
                                 use_model=False)
    assert p.audiences == [] and any("setup ai" in n for n in p.notes)


# --- places ------------------------------------------------------------------------ #
def test_local_buyers_need_a_place_and_take_one():
    p = customers.plan_from_site(site_of(DENTAL), use_model=False)
    assert p.audiences[0].needs_place and not p.runnable()
    assert any("--in" in n for n in p.notes)
    customers.set_place(p, "Austin")
    assert p.audiences[0].search == "dentists in Austin" and p.runnable()
    assert not any("need a place" in n for n in p.notes)


def test_the_sites_own_address_is_the_default_place():
    html = DENTAL.replace("</head>", '<script type="application/ld+json">{"@type": '
                          '"Organization", "name": "ToothBook", "address": {"addressLocality": '
                          '"Denver"}}</script></head>')
    p = customers.plan_from_site(site_of(html), use_model=False)
    assert p.audiences[0].search == "dentists in Denver"
    assert "Denver" in p.notes[0] and "--in" in p.notes[0]
    p2 = customers.plan_from_site(site_of(html), place="Leeds", use_model=False)
    assert p2.audiences[0].search == "dentists in Leeds"


# --- the model --------------------------------------------------------------------- #
def test_grounded_ignores_case_and_punctuation_but_not_words():
    s = site_of(DENTAL)
    assert customers.grounded("trusted by 2,000+ Dental Practices across the US", s)
    assert customers.grounded("“Trusted by 2,000+ dental practices”", s)
    assert not customers.grounded("Trusted by 5,000 hospitals worldwide", s)
    assert not customers.grounded("dental", s)                  # too short to prove anything


def test_model_answers_without_a_quote_on_the_page_are_dropped():
    raw = {"product": "Booking for dentists", "pitch": "We fill empty dental chairs",
           "audiences": [
               {"who": "dentists", "search": "dentists in Austin", "local": True,
                "quote": "Trusted by 2,000+ dental practices across the US."},
               {"who": "hospitals", "search": "hospitals", "local": True,
                "quote": "Hospitals everywhere rely on us"},
               {"who": "orthodontists", "search": "orthodontists", "local": True,
                "quote": "Orthodontists love it too"},
               {"who": "x", "search": "x", "quote": "Fill every chair"},
               {"who": "y", "search": "y", "quote": "Fill every chair"}]}
    product, pitch, auds, dropped = customers._clean_model(raw, site_of(DENTAL))
    assert [a.who for a in auds] == ["dentists", "orthodontists", "x"]     # three at most
    assert auds[0].search == "dentists"                    # its place is ours to add
    assert dropped == 1 and pitch.endswith(".")


def test_a_model_reads_the_site_when_one_is_connected(monkeypatch):
    monkeypatch.setattr(customers, "_model_read", lambda site: (
        "Booking for dentists", "We fill empty dental chairs.",
        [Audience("orthodontists", "orthodontists", "Orthodontists love it too", local=True)],
        "claude:sonnet", 2))
    p = customers.plan_from_site(site_of(DENTAL), place="Austin")
    assert p.by == "claude:sonnet" and p.audiences[0].search == "orthodontists in Austin"
    assert any("Dropped 2" in n for n in p.notes)
    assert p.pitch == "We fill empty dental chairs."


def test_rules_take_over_when_nothing_the_model_said_checks_out(monkeypatch):
    monkeypatch.setattr(customers, "_model_read",
                        lambda site: ("x", "y", [], "claude:sonnet", 3))
    p = customers.plan_from_site(site_of(DENTAL), place="Austin")
    assert p.by == "rules" and p.audiences[0].who == "dentists"
    assert any("couldn't be checked" in n for n in p.notes)


def test_rule_pitch_is_a_whole_sentence():
    p = customers.plan_from_site(site_of(DENTAL), use_model=False)
    assert p.pitch == ("ToothBook fills empty chairs with online booking and reminders built "
                       "for independent dental practices.")


# --- finding, saving, drafting ------------------------------------------------------ #
@pytest.fixture()
def db(tmp_path, monkeypatch):
    monkeypatch.setenv("OPENLEADS_HOME", str(tmp_path))
    from openleads.db import DB
    d = DB(path=str(tmp_path / "ol.db"))
    yield d
    d.close()


def fake_leads(monkeypatch, by_query):
    seen = []

    def build(q, cache=None, db=None, on_progress=None, **kw):
        seen.append((q.text, q.location or "", q.count, q.verified_only))
        for key, leads in by_query.items():
            if q.text.startswith(key):
                return list(leads)
        return []
    monkeypatch.setattr("openleads.engine.build_leads", build)
    return seen


def lead(email, org="Smile Co", first="Ada"):
    return Lead(first_name=first, email=email, organization=org, tier="safe",
                title="Owner", website="https://" + email.split("@")[1])


def plan_for(*auds):
    return CustomerPlan(domain="toothbook.com", pitch="We fill empty dental chairs.",
                        audiences=list(auds))


def test_find_runs_each_search_saves_a_list_and_skips_your_own_domain(db, monkeypatch):
    seen = fake_leads(monkeypatch, {
        "dentist": [lead("ada@smile.com"), lead("me@toothbook.com"), lead("bo@grin.com")],
        "orthodont": [lead("bo@grin.com"), lead("cy@brace.com")]})
    p = plan_for(Audience("dentists", "dentists in Austin", "q", local=True),
                 Audience("orthodontists", "orthodontists in Austin", "q", local=True),
                 Audience("vets", "vets", "q", local=True, needs_place=True))
    res = customers.find(p, count=5, db=db)
    assert [ld.email for ld in res["leads"]] == ["ada@smile.com", "bo@grin.com", "cy@brace.com"]
    assert res["by_audience"] == {"dentists": 2, "orthodontists": 1}
    assert len(seen) == 2 and all(s[2] == 5 and s[3] for s in seen)   # needs_place skipped
    assert res["saved"] == {"list": "Customers for toothbook.com", "saved": 3, "new": 3}
    from openleads.workspace import lists
    lst = lists.by_name(db, "Customers for toothbook.com")
    assert sorted(lists.members(db, lst["id"])) == ["ada@smile.com", "bo@grin.com",
                                                    "cy@brace.com"]


def test_drafts_wait_for_approval_once_each_and_skip_opt_outs(db, monkeypatch):
    fake_leads(monkeypatch, {"dentist": [lead("ada@smile.com"), lead("bo@grin.com"),
                                         lead("cy@brace.com", first="Cy")]})
    p = plan_for(Audience("dentists", "dentists in Austin", "q", local=True))
    customers.find(p, db=db)
    db.suppress("bo@grin.com", "unsubscribed")
    out = customers.draft(p, db)
    assert sorted(q["email"] for q in out["queued"]) == ["ada@smile.com", "cy@brace.com"]
    assert out["skipped"] == 1 and "waiting for your approval" in out["message"]
    from openleads.workspace import drafts
    waiting = drafts.waiting(db)
    assert {w["source"] for w in waiting} == {"ask"}
    assert any("We fill empty dental chairs" in w["body"] for w in waiting)
    assert db.scalar("SELECT COUNT(*) FROM touches") == 0          # nothing sent
    again = customers.draft(p, db)
    assert again["queued"] == [] and again["already"] == 2


def test_your_own_pitch_wins_over_the_sites(db, monkeypatch):
    from openleads import settings
    fake_leads(monkeypatch, {"dentist": [lead("ada@smile.com")]})
    monkeypatch.setattr(settings, "get", lambda k, d=None: "We run your front desk."
                        if k == "sender_context" else d)
    p = plan_for(Audience("dentists", "dentists in Austin", "q", local=True))
    customers.find(p, db=db)
    customers.draft(p, db)
    from openleads.workspace import drafts
    body = drafts.waiting(db)[0]["body"]
    assert "We run your front desk" in body and "empty dental chairs" not in body


def test_drafting_before_finding_says_so(db):
    assert "Find them first" in customers.draft(plan_for(), db)["message"]


# --- the command ------------------------------------------------------------------- #
@pytest.mark.parametrize("text,want", [
    ("find customers for acme.com", ("acme.com", "")),
    ("customers for https://www.acme.com/ in Austin", ("acme.com", "Austin")),
    ("find 20 clients for resend.com", ("resend.com", "")),
    ("who would buy from getjobber.com?", ("getjobber.com", "")),
    ("acme.com", ("acme.com", "")),
    ("https://linear.app", ("linear.app", "")),
    ("find dentists in Austin", None),
    ("emails at stripe.com", None),
    ("node.js developers", None),
])
def test_requests_that_mean_start_from_this_site(text, want):
    assert cli_customers.from_request(text) == want


def stub_site(monkeypatch, html=DENTAL):
    monkeypatch.setattr(customers, "read_site",
                        lambda domain, cache=None, timeout=10: site_of(html, domain))


def test_cli_plan_shows_buyers_quotes_and_steps(monkeypatch, capsys):
    from openleads import cli
    stub_site(monkeypatch)
    assert cli.main(["customers", "toothbook.com", "--in", "Austin", "--plan", "--no-model",
                     "--write"], _tips=False) == 0
    out = capsys.readouterr().out
    assert "Who buys it" in out and "1. dentists" in out
    assert "\u201cToothBook | Online booking for dental practices\u201d" in out
    assert 'Find      10 dentists in Austin, deliverable emails only' in out
    assert 'Save      them to the list "Customers for toothbook.com"' in out
    assert "3. Write     a first email to each, for your approval (nothing sends)" in out
    assert "saying: \u201cToothBook fills empty chairs" in out and "4." not in out


def test_cli_without_a_terminal_needs_yes(monkeypatch, capsys):
    from openleads import cli
    stub_site(monkeypatch)
    ran = []
    monkeypatch.setattr(customers, "find", lambda *a, **k: ran.append(1))
    assert cli.main(["customers", "toothbook.com", "--in", "Austin", "--no-model"],
                    _tips=False) == 0
    assert "Add --yes" in capsys.readouterr().out and not ran


def test_cli_json_runs_with_yes(monkeypatch, capsys, tmp_path):
    from openleads import cli
    monkeypatch.setenv("OPENLEADS_HOME", str(tmp_path))
    stub_site(monkeypatch)
    fake_leads(monkeypatch, {"dentist": [lead("ada@smile.com")]})
    assert cli.main(["customers", "toothbook.com", "--in", "Austin", "--no-model", "--yes",
                     "--json"], _tips=False) == 0
    data = json.loads(capsys.readouterr().out)
    assert data["plan"]["audiences"][0]["who"] == "dentists"
    assert data["result"]["count"] == 1 and data["result"]["saved"]["list"] == \
        "Customers for toothbook.com"


def test_cli_unreadable_site_points_to_find(monkeypatch, capsys):
    from openleads import cli
    monkeypatch.setattr(customers, "read_site",
                        lambda domain, cache=None, timeout=10: Site(domain, error="couldn't read"))
    assert cli.main(["customers", "blocked.com", "--no-model"], _tips=False) == 1
    assert "openleads find" in capsys.readouterr().err


def test_saying_it_routes_to_customers(monkeypatch, capsys):
    from openleads import cli
    stub_site(monkeypatch)
    assert cli.main(["find customers for toothbook.com in Austin"], _tips=False) == 0
    out = capsys.readouterr().out
    assert "dentists in Austin" in out and "Add --yes" in out


def test_customers_is_in_the_short_help():
    from openleads import cli
    epilog = cli.build_parser().epilog
    assert "openleads yoursite.com" in epilog and "\n  customers " in epilog


# --- MCP ------------------------------------------------------------------------- #
def test_mcp_tool_plans_then_finds(monkeypatch, tmp_path):
    from openleads import mcp
    monkeypatch.setenv("OPENLEADS_HOME", str(tmp_path))
    stub_site(monkeypatch)
    out = mcp.call_tool("customers_for_site", {"site": "https://toothbook.com", "place": "Austin"})
    assert out["plan"]["audiences"][0]["search"] == "dentists in Austin"
    assert "run=true" in out["next"] and "leads" not in out
    seen = fake_leads(monkeypatch, {"dentist": [lead("ada@smile.com")]})
    out = mcp.call_tool("customers_for_site", {"site": "toothbook.com", "place": "Austin",
                                               "run": True, "count": 3})
    assert out["count"] == 1 and out["leads"][0]["email"] == "ada@smile.com"
    assert out["saved"]["list"] == "Customers for toothbook.com"
    assert seen[0][2] == 3


def test_mcp_tool_is_a_find_capability():
    from openleads import mcp
    from openleads.autopilot import scopes
    assert scopes.capability("customers_for_site") == "find"
    assert any(t["name"] == "customers_for_site" for t in mcp.all_tools())


def test_rule_quote_is_the_sentence_that_names_the_buyer():
    from openleads.customers import _sentence_at
    line = ("Shopmonkey helps independent and multi-location auto repair shops streamline "
            "operations, manage repairs, and grow their business. Book a free demo today.")
    assert _sentence_at(line, line.index("auto repair")).endswith("grow their business.")
    assert _sentence_at("Trusted by U.S. dentists. Call us.", 11) == "Trusted by U.S. dentists."


def test_product_line_keeps_whole_sentences():
    from openleads.customers import Site, _product_line
    first = ("Shopmonkey helps independent and multi-location auto repair shops streamline "
             "operations, manage repairs, and grow their business.")
    site = Site(domain="x.com", description=first + " Book a free demo today.")
    assert _product_line(site) == first + " Book a free demo today."
    site = Site(domain="x.com", description=first + " " + "Long words here. " * 6)
    line = _product_line(site)
    assert line.startswith(first) and line.endswith("here.") and len(line) <= 200


def test_brand_takes_the_name_out_of_a_long_title():
    from openleads.customers import brand
    assert brand("Housecall Pro - The #1 all-in-one solution for your home services business",
                 "housecallpro.com") == "Housecall Pro"
    assert brand("NexHealth | Software for Dental and Medical Practices", "nexhealth.com") == \
        "NexHealth"
    assert brand("Shopmonkey", "shopmonkey.io") == "Shopmonkey"


def test_box_truncation_adds_no_escape_codes_to_plain_text():
    from openleads import ui
    assert "\033" not in ui._truncate_visible("x" * 80, 20)


def test_a_named_trade_beats_contractors():
    from openleads.customers import Site, rule_audiences
    site = Site(domain="housecallpro.com", title="Home Services Business Management Software",
                description="Housecall Pro is a top-rated software solution for home service "
                            "businesses.",
                headings=["Electrical Contractor Software", "HVAC Software"],
                lines=["Electricians grow monthly revenue by an average of 38%.",
                       "The HVAC software built for growing teams."])
    who = [a.who for a in rule_audiences(site)]
    assert "electricians" in who and "HVAC companies" in who
    assert "contractors" not in who


def test_home_services_alone_is_still_contractors():
    from openleads.customers import Site, rule_audiences
    site = Site(domain="x.com", description="Software built for home service businesses.")
    assert [a.who for a in rule_audiences(site)] == ["contractors"]


def test_one_trade_searches_that_trade_only():
    from openleads.sources import local
    assert local.category_selectors("HVAC companies") == [("craft", "hvac"),
                                                          ("craft", "heating_engineer")]
    assert local.category_selectors("plumbers") == [("craft", "plumber")]
    assert local.category_selectors("electrical contractors") == [("craft", "electrician")]
    assert ("office", "construction_company") in local.category_selectors("contractors")


# --- more like this one ------------------------------------------------------------ #
CLINIC = """<html><head><title>Northwind Dental | Family dentistry in Austin, TX</title>
<meta name="description" content="Gentle family dentistry, cleanings and implants."></head>
<body><h1>Your neighborhood dentist</h1><p>Book a cleaning online.</p></body></html>"""


def test_lookalike_says_what_the_business_is_and_where():
    p = customers.lookalike_plan(site_of(CLINIC, "northwind-dental.com"))
    assert p.kind == "lookalike" and p.place == "Austin"
    assert [a.search for a in p.audiences] == ["dentists in Austin"]
    assert "Family dentistry in Austin, TX" in p.audiences[0].quote
    assert customers.plan_list(p) == "Like northwind-dental.com"


def test_lookalike_of_software_for_dentists_is_not_dentists():
    # ToothBook sells to dentists; it isn't one.
    p = customers.lookalike_plan(site_of(DENTAL))
    assert not p.audiences and "Couldn't tell" in p.notes[0]


def test_lookalike_needs_a_place_without_one_and_takes_in():
    html = CLINIC.replace(" in Austin, TX", "")
    p = customers.lookalike_plan(site_of(html, "northwind-dental.com"))
    assert p.audiences[0].needs_place
    p = customers.lookalike_plan(site_of(html, "northwind-dental.com"), place="Dallas")
    assert p.audiences[0].search == "dentists in Dallas"


def test_lookalike_people_are_not_a_kind_of_business():
    html = ("<title>Acme | The issue tracker for AI startups and developers</title>"
            "<p>We are founders building for developers.</p>")
    assert not customers.lookalike_plan(site_of(html, "acme.dev")).audiences


@pytest.mark.parametrize("text,want", [
    ("find more like northwind-dental.com", ("northwind-dental.com", "")),
    ("companies like acme.com in Dallas", ("acme.com", "Dallas")),
    ("lookalikes of https://www.acme.com", ("acme.com", "")),
    ("find 20 more customers like acme.com", ("acme.com", "")),
    ("find customers for acme.com", None),
    ("I like pizza", None),
])
def test_requests_that_mean_more_like_this(text, want):
    assert cli_customers.like_request(text) == want


def test_city_in_text():
    assert customers.city_in_text("Yoga Classes & Events in Austin, TX") == "Austin"
    assert customers.city_in_text("Based in San Antonio, Texas") == "San Antonio"
    assert customers.city_in_text("Built for teams in every city") == ""


def test_cli_lookalike_finds_and_saves_to_its_own_list(monkeypatch, capsys, tmp_path):
    from openleads import cli
    monkeypatch.setenv("OPENLEADS_HOME", str(tmp_path))
    stub_site(monkeypatch, CLINIC)
    seen = fake_leads(monkeypatch, {"dentists in Austin": [lead("ada@smile.com"),
                                                           lead("me@northwind-dental.com")]})
    assert cli.main(["lookalike", "northwind-dental.com", "--yes", "--json"], _tips=False) == 0
    out = json.loads(capsys.readouterr().out)
    assert out["plan"]["kind"] == "lookalike"
    assert [x["email"] for x in out["result"]["leads"]] == ["ada@smile.com"]
    assert out["result"]["saved"]["list"] == "Like northwind-dental.com"
    assert seen[0][0].startswith("dentists in Austin")


def test_lookalike_write_needs_your_own_pitch(db, monkeypatch):
    p = customers.lookalike_plan(site_of(CLINIC, "northwind-dental.com"))
    fake_leads(monkeypatch, {"dentists in Austin": [lead("ada@smile.com")]})
    customers.find(p, 5, db=db)
    out = customers.draft(p, db)
    assert not out["queued"] and "openleads setup" in out["message"]


def test_saying_more_like_routes_to_lookalike(monkeypatch, capsys):
    from openleads import cli
    stub_site(monkeypatch, CLINIC)
    assert cli.main(["find more like northwind-dental.com"], _tips=False) == 0
    out = capsys.readouterr().out
    assert "What it is" in out and "Like northwind-dental.com" in out


def test_mcp_lookalikes(monkeypatch, tmp_path):
    from openleads import mcp
    from openleads.autopilot import scopes
    monkeypatch.setenv("OPENLEADS_HOME", str(tmp_path))
    stub_site(monkeypatch, CLINIC)
    out = mcp.call_tool("find_lookalikes", {"site": "northwind-dental.com"})
    assert out["plan"]["audiences"][0]["search"] == "dentists in Austin"
    fake_leads(monkeypatch, {"dentists in Austin": [lead("ada@smile.com")]})
    out = mcp.call_tool("find_lookalikes", {"site": "northwind-dental.com", "run": True})
    assert out["saved"]["list"] == "Like northwind-dental.com"
    assert scopes.capability("find_lookalikes") == "find"


def test_not_your_average_studio_is_a_studio():
    html = ("<title>Wild Heart Yoga | Yoga Classes in Austin, TX</title><meta name='description' content='Wild Heart Yoga "
            "is a warm yoga studio in Austin offering classes.'><h2>Wild Heart isn\u2019t your "
            "average yoga studio.</h2>")
    p = customers.lookalike_plan(site_of(html, "wildheart.com"))
    assert [a.search for a in p.audiences] == ["gyms in Austin"]


def test_lookalike_asks_for_one_more_so_the_customer_itself_costs_nothing(db, monkeypatch):
    p = customers.lookalike_plan(site_of(CLINIC, "northwind-dental.com"))
    seen = fake_leads(monkeypatch, {"dentists in Austin": [
        lead("me@northwind-dental.com"), lead("a@one.com"), lead("b@two.com")]})
    res = customers.find(p, 2, db=db)
    assert seen[0][2] == 3 and [x.email for x in res["leads"]] == ["a@one.com", "b@two.com"]


def test_a_software_companys_office_isnt_where_its_customers_are():
    page = """<html><head><title>GymDesk | Gym management software</title>
    <meta name="description" content="The all-in-one platform built for gyms.">
    <script type="application/ld+json">{"@type":"Organization","name":"GymDesk","address":
    {"@type":"PostalAddress","addressLocality":"Missoula","addressRegion":"MT"}}</script></head>
    <body><h1>Run your gym</h1><p>Everything your gym needs in one place.</p></body></html>"""
    p = customers.plan_from_site(site_of(page, "gymdesk.com"), use_model=False)
    assert p.audiences and p.audiences[0].needs_place and "Missoula" not in " ".join(p.notes)
    # A local agency does sell near home.
    agency = page.replace("Gym management software", "Marketing agency for gyms").replace(
        "The all-in-one platform built for gyms.", "Marketing built for gyms.")
    p = customers.plan_from_site(site_of(agency, "gymads.com"), use_model=False)
    assert p.place == "Missoula"
