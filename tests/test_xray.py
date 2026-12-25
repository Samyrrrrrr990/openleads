"""openleads xray / uses: the software a company's public DNS names (no network)."""
import csv
import json

import pytest

from openleads import cli, cli_xray, xray


def zone(records):
    """A resolver over ``{(name, type): [values]}``."""
    kinds = {"TXT": 16, "MX": 15, "CNAME": 5}

    def ask(name, kind):
        ask.asked.append((name, kind))
        return {"Status": 0, "Answer": [{"type": kinds[kind], "data": v} for v in records.get((name, kind), [])]}
    ask.asked = []
    return ask


@pytest.mark.parametrize("value, want", [
    ("linear-domain-verification=abc", ("Linear", "Dev tools", True)),
    ("cursor-domain-verification-vncvvm=abc", ("Cursor", "Dev tools", True)),
    ("docusign=1234", ("DocuSign", "Work and docs", True)),
    ("ZOOM_verify_Ji3VecODDwjBgU1GccqGAC", ("Zoom", "Work and docs", True)),
    ("notion_verify_82^tYP%}6Q65", ("Notion", "Work and docs", True)),
    ("atlassian-sending-domain-verification=x", ("Atlassian", "Work and docs", True)),
    ("mixpanel-domain-verify=x", ("Mixpanel", "Sales and marketing", True)),
    ("hubspot-developer-verification=x", ("HubSpot (developer)", "Dev tools", True)),
    ("MS=ms12345678", ("Microsoft (domain verified)", "Email and office", True)),
    ("TAILSCALE-FAWYbK3UOL8Tf83rkJoc", ("Tailscale", "Dev tools", True)),
    ("1password-site-verification=X", ("1Password", "Security and IT", True)),
    ("neat-pulse-domain-verification-8GMn8nv=x", ("Neat Pulse", "Work and docs", True)),
    ("_wallet-connect-dns-verification=x", ("WalletConnect", "Dev tools", True)),
    ("astra-target-verification=x", ("Astra Security", "Security and IT", True)),
    ("purelymail_ownership_proof=x", ("Purelymail", "Email and office", True)),
    ("propelauth-domain-verification=x", ("PropelAuth", "Dev tools", True)),
    ("snowflake-site-verification=x", ("Snowflake", "Dev tools", True)),
    ("constructor-verification=1", ("Constructor", "Other", False)),
    ("v=MCPv1; k=ed25519; p=abc", ("MCP registry", "AI", True)),
    ("work-os-admin-danger-domain-verification-xx=1", ("WorkOS", "Dev tools", True)),
    ("dtm-domain-verification=x", ("", "", False)),          # a record, but whose?
    ("6c43f0e4-7a6e-41f1-b393-a467b815c9ab", None), ("some words we wrote here", None)])
def test_reading_a_txt_record(value, want):
    assert xray.from_txt(value) == want


def test_hosts_match_the_whole_domain_only():
    assert xray.from_host("acme.zendesk.com.") == ("Zendesk", "Support")
    assert xray.from_host("mailserver.purelymail.com.") == ("Purelymail", "Email sending")
    assert xray.from_host("notzendesk.com") is None


def test_the_lists_are_well_formed():
    data = xray.rules()
    for name, cat in [*data["tokens"].values(), *data["hosts"].values()]:
        assert name and cat in xray.CATEGORIES, (name, cat)


ACME = {("acme.com", "TXT"): ["linear-domain-verification=1", "acme-domain-verification=me", "dtm-domain-verification=1",
                              "v=spf1 include:mail.zendesk.com include:spf1.acme.com ~all"],
        ("spf1.acme.com", "TXT"): ["v=spf1 include:sendgrid.net include:spf.unknown.example -all"],
        ("acme.com", "MX"): ["1 aspmx.l.google.com."],
        ("_dmarc.acme.com", "TXT"): ["v=DMARC1; p=reject; rua=mailto:x@ag.dmarcian.com,mailto:me@acme.com"],
        ("status.acme.com", "CNAME"): ["abc.stspg-customer.com."], ("help.acme.com", "CNAME"): ["acme.zendesk.com."]}


def test_a_scan_reads_every_place_and_keeps_the_record():
    s = xray.scan("https://www.acme.com/x", ask=zone(ACME))
    got = {p.name: (p.where, p.record) for p in s.products}
    assert got["Linear"] == ("TXT acme.com", "linear-domain-verification=1")
    assert got["Zendesk"] == ("SPF acme.com", "include:mail.zendesk.com")
    assert got["SendGrid"] == ("SPF spf1.acme.com", "include:sendgrid.net")
    assert got["Google Workspace"][0] == "MX acme.com" and got["dmarcian"][0] == "DMARC acme.com"
    assert got["Atlassian Statuspage"] == ("CNAME status.acme.com", "status.acme.com -> abc.stspg-customer.com")
    assert "Acme" not in got and s.unread == 1


def test_a_light_scan_asks_two_questions():
    ask = zone(ACME)
    assert {"Linear", "Zendesk", "Google Workspace"} <= set(xray.scan("acme.com", deep=False, ask=ask).names)
    assert ask.asked == [("acme.com", "TXT"), ("acme.com", "MX")]


def test_an_spf_loop_ends():
    ask = zone({("a.com", "TXT"): ["v=spf1 include:x.a.com -all"], ("x.a.com", "TXT"): ["v=spf1 include:x.a.com -all"]})
    assert xray.scan("a.com", ask=ask).products == []


def test_errors_are_not_empty_answers():
    assert "no answer" in xray.scan("acme.com", ask=lambda n, k: None).error
    assert "isn't registered" in xray.scan("acme.com", ask=lambda n, k: {"Status": 3}).error
    assert "doesn't look like" in xray.scan("acme").error


def test_product_names_people_type():
    assert xray.product_named("open ai") == "OpenAI" and xray.product_named("hubspot") == "HubSpot"
    assert xray.product_named("statuspage") == "statuspage" or xray.product_named("atlassian") == "Atlassian"
    assert xray.product_named("walletconnect") == "WalletConnect"
    assert xray.product_named("Unknown Tool") == "Unknown Tool"


@pytest.fixture
def dns(monkeypatch):
    def use(records):
        ask = zone(records)
        monkeypatch.setattr(xray, "_ask", lambda name, kind, cache=None: ask(name, kind))
        return ask
    return use


def test_xray_command(dns, capsys):
    dns({**ACME, ("b.com", "TXT"): ["linear-domain-verification=2", "openai-domain-verification=3"]})
    assert cli.main(["xray", "acme.com", "--evidence"]) == 0
    assert "TXT acme.com: linear-domain-verification=1" in capsys.readouterr().out
    assert cli.main(["xray", "acme.com", "b.com"]) == 0
    out = capsys.readouterr().out
    both, only = out.split("Only acme.com")
    assert "Linear" in both and "Zendesk" in only and "OpenAI" in only.split("Only b.com")[1]
    assert cli.main(["xray", "acme.com", "--json"]) == 0
    assert json.loads(capsys.readouterr().out)["unread"] == 1


def test_uses_command_over_a_file(dns, capsys, tmp_path):
    dns({("a.com", "TXT"): ["linear-domain-verification=1"], ("b.com", "TXT"): ["docusign=1"]})
    listed = tmp_path / "c.csv"
    listed.write_text("Company,Website\nAye,https://a.com\nBee,b.com\nBee,b.com\n", encoding="utf-8")
    out = tmp_path / "o.csv"
    assert cli.main(["uses", "linear", "--in", str(listed), "-o", str(out)]) == 0
    assert "1 of 2 companies" in capsys.readouterr().out
    rows = list(csv.DictReader(out.open(encoding="utf-8")))
    assert [(r["company"], r["domain"], r["record"]) for r in rows] == [("Aye", "a.com", "linear-domain-verification=1")]
    assert cli.main(["uses", "--top", "--in", str(listed), "--json"]) == 0
    assert json.loads(capsys.readouterr().out) == {"companies": 2, "products": {"Linear": 1, "DocuSign": 1}}
    assert cli.main(["uses"]) == 2 and cli.main(["uses", "x", "--in", str(tmp_path / "none")]) == 2


@pytest.mark.parametrize("said, want", [
    ("what software does openai.com use?", "openai.com"), ("xray stripe.com", "stripe.com"),
    ("which tools are www.ramp.com using", "ramp.com"), ("what does a dentist use", None), ("find dentists", None)])
def test_asking_in_words(said, want):
    assert cli_xray.xray_request(said) == want
