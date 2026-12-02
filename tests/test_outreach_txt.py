"""outreach.txt: parsing, topic matching, the send rules, the generator and fetching."""
import time
import urllib.error

import pytest

from openleads.outreach import outreach_txt as ot

EXAMPLE = """\
# https://example.com/.well-known/outreach.txt
Policy: ask-first
Contact: mailto:vendors@example.com
Wanted: payroll software, SOC 2 auditors
Unwanted: SEO, lead generation, offshore development
Frequency: 1/quarter
Agent: https://example.com/mcp
Expires: 2099-12-31
"""

NOW = time.mktime((2026, 12, 1, 12, 0, 0, 0, 0, -1))
DAY = 86400


# --- parse ---------------------------------------------------------------------- #
def test_parse_reads_every_field():
    f = ot.parse(EXAMPLE, domain="example.com")
    assert f.policy == "ask-first"
    assert f.contacts == ["mailto:vendors@example.com"]
    assert f.mailto_contacts == ["vendors@example.com"]
    assert f.wanted == ["payroll software", "SOC 2 auditors"]
    assert f.unwanted == ["SEO", "lead generation", "offshore development"]
    assert f.frequency == (1, "quarter")
    assert f.agents == ["https://example.com/mcp"]
    assert f.expires == "2099-12-31"
    assert f.errors == [] and f.warnings == []


def test_field_names_ignore_case_and_unknown_fields_are_skipped():
    f = ot.parse("POLICY: No-Cold-Email\ncontact: mailto:Hi@Example.com\nColour: blue\n")
    assert f.policy == "no-cold-email"
    assert f.mailto_contacts == ["hi@example.com"]
    assert f.errors == []


def test_repeated_list_fields_add_up_and_crlf_is_fine():
    f = ot.parse("Wanted: a, b\r\nWanted: c\r\nContact: mailto:x@e.com\r\n"
                 "Contact: https://e.com/vendors\r\n")
    assert f.wanted == ["a", "b", "c"]
    assert f.contacts == ["mailto:x@e.com", "https://e.com/vendors"]
    assert f.web_contacts == ["https://e.com/vendors"]


def test_a_missing_policy_means_open():
    f = ot.parse("Contact: mailto:x@e.com\n")
    assert f.policy == ""
    assert f.effective_policy == "open"


@pytest.mark.parametrize("text", [
    "<!doctype html><html><body>Not found</body></html>",
    "<html>\nPolicy: open\n</html>",
    "",
    "just some words\nwith no fields\n",
])
def test_html_and_text_without_fields_is_not_a_file(text):
    assert ot.parse(text) is None


def test_bad_values_are_reported_and_ignored():
    f = ot.parse("Policy: maybe\nFrequency: lots\nContact: ftp://e.com\n"
                 "Expires: someday\nAgent: http://e.com/mcp\nPolicy: open\n")
    assert f.policy == "open"           # the valid later line still counts
    assert f.frequency is None and f.contacts == [] and f.expires == "" and f.agents == []
    joined = " ".join(f.errors)
    for bit in ("Policy", "Frequency", "Contact", "Expires", "Agent"):
        assert bit in joined


def test_a_second_policy_is_a_warning_and_the_first_wins():
    f = ot.parse("Policy: no-cold-email\nPolicy: open\n")
    assert f.policy == "no-cold-email"
    assert any("Policy" in w for w in f.warnings)


def test_no_expires_is_a_warning():
    f = ot.parse("Policy: open\n")
    assert any("Expires" in w for w in f.warnings)


def test_a_line_without_a_colon_is_an_error():
    f = ot.parse("Policy: open\nthis line has none\n")
    assert any("line 2" in e for e in f.errors)


def test_too_big_files_are_refused():
    assert ot.parse("Policy: open\n" + "# x\n" * 20000) is None


def test_canonical_mismatch_is_a_warning():
    f = ot.parse("Policy: open\nCanonical: https://other.com/.well-known/outreach.txt\n",
                 domain="example.com", url="https://example.com/.well-known/outreach.txt")
    assert any("Canonical" in w for w in f.warnings)


def test_stale_after_expires():
    f = ot.parse("Policy: open\nWanted: x\nExpires: 2026-01-01\n")
    assert f.is_stale(NOW)
    assert ot.parse("Expires: 2027-01-01T00:00:00Z\nPolicy: open\n").is_stale(NOW) is False


def test_round_trips_through_a_dict():
    f = ot.parse(EXAMPLE, domain="example.com", url="https://example.com/.well-known/outreach.txt")
    g = ot.OutreachTxt.from_dict(f.to_dict(NOW))
    assert g.to_dict(NOW) == f.to_dict(NOW)
    assert f.to_dict(NOW)["stale"] is False


# --- topics ----------------------------------------------------------------------- #
@pytest.mark.parametrize("text,hit", [
    ("We do lead generation for agencies", True),
    ("Lead-Generation services, fast", True),
    ("a lead on generation Z", False),
    ("our SEO audit", True),
    ("seos", True),
    ("Seoul office", False),
])
def test_topics_match_as_phrases(text, hit):
    assert bool(ot.topics_in(["lead generation", "SEO"], text)) is hit


def test_topics_in_returns_the_topics_that_matched():
    assert ot.topics_in(["payroll software", "SOC 2 auditors"],
                        "Looking at SOC 2 auditor options") == ["SOC 2 auditors"]


# --- is_cold ---------------------------------------------------------------------- #
@pytest.mark.parametrize("lead,cold", [
    (None, True),
    ({}, True),
    ({"stage": "approaching", "status": "sent"}, True),
    ({"stage": "not_interested"}, True),
    ({"status": "replied"}, False),
    ({"stage": "meeting"}, False),
    ({"stage": "customer"}, False),
    ({"stage": "interested"}, False),
])
def test_is_cold(lead, cold):
    assert ot.is_cold(lead) is cold


# --- decide ------------------------------------------------------------------------ #
def _f(text):
    return ot.parse(text, domain="example.com")


def test_no_file_means_send():
    d = ot.decide(None, to="ada@example.com", text="hi")
    assert d.action == "send" and d.rule == ""


def test_no_cold_email_holds_and_lasts():
    d = ot.decide(_f("Policy: no-cold-email\n"), to="ada@example.com", text="hi")
    assert d.action == "hold" and d.rule == "policy" and not d.temporary
    assert "no cold email" in d.reason and "example.com" in d.reason


def test_no_cold_email_also_covers_the_contact_address():
    d = ot.decide(_f("Policy: no-cold-email\nContact: mailto:v@example.com\n"),
                  to="v@example.com", text="hi")
    assert d.action == "hold"


def test_warm_contacts_are_never_held():
    lead = {"status": "replied"}
    d = ot.decide(_f("Policy: no-cold-email\n"), to="ada@example.com", text="hi", lead=lead)
    assert d.action == "send" and d.rule == "warm"


def test_contact_routes_cold_email_and_suggests_the_address():
    f = _f("Contact: mailto:vendors@example.com\n")
    d = ot.decide(f, to="ada@example.com", text="hi")
    assert d.action == "hold" and d.rule == "contact"
    assert d.suggest == "vendors@example.com"
    assert ot.decide(f, to="Vendors@Example.com", text="hi").action == "send"


def test_a_web_only_contact_holds_with_the_page():
    d = ot.decide(_f("Contact: https://example.com/vendors\n"), to="ada@example.com", text="hi")
    assert d.action == "hold" and d.rule == "contact"
    assert d.suggest == "https://example.com/vendors"


def test_unwanted_topics_hold():
    d = ot.decide(_f("Unwanted: SEO, lead generation\n"), to="ada@example.com",
                  text="Subject: quick idea\nWe could help with your SEO.")
    assert d.action == "hold" and d.rule == "unwanted" and "SEO" in d.reason
    ok = ot.decide(_f("Unwanted: SEO\n"), to="ada@example.com", text="payroll for your team")
    assert ok.action == "send"


def test_ask_first_allows_one_email_and_no_follow_ups():
    f = _f("Policy: ask-first\n")
    assert ot.decide(f, to="ada@example.com", text="hi", step=1).action == "send"
    d = ot.decide(f, to="ada@example.com", text="hi", step=2)
    assert d.action == "hold" and d.rule == "policy" and not d.temporary


def test_frequency_holds_for_now_and_says_when():
    f = _f("Frequency: 1/quarter\n")
    assert ot.decide(f, to="a@example.com", text="hi", sent_recently=0, now=NOW).action == "send"
    d = ot.decide(f, to="a@example.com", text="hi", sent_recently=1,
                  oldest_recent=NOW - 10 * DAY, now=NOW)
    assert d.action == "hold" and d.rule == "frequency" and d.temporary
    assert ot.TEMPORARY_MARK in d.reason
    assert "1 email" in d.reason and "quarter" in d.reason


def test_stale_files_still_say_no():
    f = _f("Policy: no-cold-email\nExpires: 2020-01-01\n")
    assert ot.decide(f, to="a@example.com", text="hi", now=NOW).action == "hold"


def test_open_with_nothing_else_sends():
    assert ot.decide(_f("Policy: open\nWanted: x\n"), to="a@example.com", text="hi").action == "send"


def test_held_kind_reads_details():
    assert ot.held_kind("held: example.com's outreach.txt says no cold email") == "lasting"
    assert ot.held_kind(f"held: x's outreach.txt allows 1 email per week; {ot.TEMPORARY_MARK} 3 Dec") == "temporary"
    assert ot.held_kind("held: pre-send hook said no") is None
    assert ot.held_kind("") is None


# --- wanted ------------------------------------------------------------------------ #
def test_wanted_matches_what_you_sell_unless_stale():
    f = _f("Wanted: payroll software\nExpires: 2099-01-01\n")
    assert ot.wanted_matches(f, "We make payroll software for startups", now=NOW) == ["payroll software"]
    old = _f("Wanted: payroll software\nExpires: 2020-01-01\n")
    assert ot.wanted_matches(old, "We make payroll software", now=NOW) == []


# --- render (the generator) -------------------------------------------------------- #
def test_render_writes_a_file_that_parses_back():
    text = ot.render({"policy": "ask-first", "contacts": ["vendors@example.com", "https://example.com/v"],
                      "wanted": ["payroll software"], "unwanted": ["SEO", "lead generation"],
                      "frequency": "1/quarter", "expires": "2027-12-31", "domain": "example.com"})
    assert text.startswith("# https://example.com/.well-known/outreach.txt")
    f = ot.parse(text)
    assert f.policy == "ask-first"
    assert f.contacts == ["mailto:vendors@example.com", "https://example.com/v"]
    assert f.unwanted == ["SEO", "lead generation"]
    assert f.frequency == (1, "quarter") and f.expires == "2027-12-31"
    assert f.errors == []


def test_render_refuses_bad_values():
    with pytest.raises(ValueError):
        ot.render({"policy": "sometimes"})
    with pytest.raises(ValueError):
        ot.render({"frequency": "often"})
    with pytest.raises(ValueError):
        ot.render({"contacts": ["not an address"]})


def test_render_defaults_expires_to_a_year_out():
    f = ot.parse(ot.render({"policy": "open"}, now=NOW))
    assert f.expires.startswith("2027-12-01")


# --- explain ----------------------------------------------------------------------- #
def test_explain_says_what_each_line_means():
    lines = ot.explain(_f(EXAMPLE))
    text = " ".join(lines)
    assert "vendors@example.com" in text and "follow-ups" in text and "quarter" in text


# --- lookup (network, cached) ------------------------------------------------------- #
class _Cache:
    def __init__(self):
        self.d = {}

    def get(self, ns, key, max_stale=0):
        return self.d.get((ns, key))

    def set(self, ns, key, value):
        self.d[(ns, key)] = value


def test_lookup_fetches_the_well_known_path_and_caches(monkeypatch):
    calls = []

    def fake(url, timeout):
        calls.append(url)
        return EXAMPLE
    monkeypatch.setattr(ot, "_open", fake)
    cache = _Cache()
    f = ot.lookup("Example.com", cache=cache)
    assert f.policy == "ask-first" and f.url == "https://example.com/.well-known/outreach.txt"
    assert ot.lookup("example.com", cache=cache).policy == "ask-first"
    assert calls == ["https://example.com/.well-known/outreach.txt"]


def test_lookup_falls_back_to_the_root_path(monkeypatch):
    def fake(url, timeout):
        if "/.well-known/" in url:
            raise ot.NotThere("404")
        return "Policy: no-cold-email\n"
    monkeypatch.setattr(ot, "_open", fake)
    f = ot.lookup("example.com", cache=_Cache())
    assert f.policy == "no-cold-email" and f.url == "https://example.com/outreach.txt"


def test_a_missing_file_is_remembered(monkeypatch):
    calls = []

    def fake(url, timeout):
        calls.append(url)
        raise ot.NotThere("404")
    monkeypatch.setattr(ot, "_open", fake)
    cache = _Cache()
    assert ot.lookup("example.com", cache=cache) is None
    assert ot.lookup("example.com", cache=cache) is None
    assert len(calls) == 2            # both paths once, then the cached "none"


def test_a_network_failure_is_not_remembered(monkeypatch):
    calls = []

    def fake(url, timeout):
        calls.append(url)
        raise urllib.error.URLError("timed out")
    monkeypatch.setattr(ot, "_open", fake)
    cache = _Cache()
    assert ot.lookup("example.com", cache=cache) is None
    assert ot.lookup("example.com", cache=cache) is None
    assert len(calls) == 2            # tried again: a timeout says nothing about the file


def test_html_answers_are_not_files(monkeypatch):
    monkeypatch.setattr(ot, "_open", lambda url, timeout: "<html><body>Home</body></html>")
    assert ot.lookup("example.com", cache=_Cache()) is None


@pytest.mark.parametrize("domain", ["", "gmail.com", "not a domain", "localhost"])
def test_lookup_skips_what_cant_have_a_file(monkeypatch, domain):
    monkeypatch.setattr(ot, "_open", lambda *a: pytest.fail("no fetch expected"))
    assert ot.lookup(domain, cache=_Cache()) is None


def test_redirects_must_stay_on_the_domain():
    ok = ot._same_site
    assert ok("example.com", "https://www.example.com/.well-known/outreach.txt")
    assert ok("www.example.com", "https://example.com/.well-known/outreach.txt")
    assert not ok("example.com", "https://evil.com/.well-known/outreach.txt")
    assert not ok("example.com", "http://example.com/.well-known/outreach.txt")
    assert not ok("example.com", "https://example.com.evil.com/x")
