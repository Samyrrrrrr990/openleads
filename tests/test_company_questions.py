"""xray, log and unmask asked in words, in the app and over MCP (no network)."""
import pytest

from openleads import cli_ask, mcp, timeline, xray
from openleads.autopilot import scopes
from openleads.timeline import Change, Timeline

SCAN = xray.Scan("acme.com", [xray.Product("Linear", "Dev tools", "linear-domain-verification=1", "TXT acme.com")])
LINE = Timeline("acme.com", [Change("pricing", "2025-05-10", "2025-01-02", "Pro $8 to $10", now="$10", was="$8",
                                    evidence="https://web.archive.org/web/1/https://acme.com")], shots=3, copies=9,
                first="2024-01-01", last="2025-05-10")
MAIL = "From: Jo <jo@acme.example>\nTo: me@b.example\nSubject: Hi\nMessage-ID: <1@acme.example>\n\nHello there\n"


@pytest.fixture(autouse=True)
def offline(monkeypatch):
    monkeypatch.setattr(xray, "scan", lambda site, **k: SCAN)
    monkeypatch.setattr(timeline, "read", lambda site, **k: LINE)
    monkeypatch.setattr("openleads._http.get_json", lambda *a, **k: None)


def test_the_app_answers_in_sentences():
    from openleads.web import workspace_api
    out = workspace_api.ask_plan(None, {"text": "what software does acme.com use"})
    assert out["kind"] == "answer" and "names 1 product. Dev tools: Linear." in out["answer"]
    out = workspace_api.ask_plan(None, {"text": "when did acme.com change its pricing"})
    assert "By 2025-05-10, pricing: Pro $8 to $10." in out["answer"]


@pytest.mark.parametrize("said, prints", [
    ("what software does acme.com use?", "Linear"), ("when did acme.com change its pricing", "Pro $8 to $10")])
def test_the_command_line_understands(said, prints, capsys):
    assert cli_ask.cmd_ask(said.split()) == 0
    assert prints in capsys.readouterr().out


def test_agents_get_the_evidence():
    assert mcp._call_tool("company_software", {"site": "acme.com"})["products"][0]["record"].startswith("linear-")
    assert mcp._call_tool("company_history", {"site": "acme.com", "only": "pricing"})["changes"][0]["by"] == "2025-05-10"
    assert "jo@acme.example" in str(mcp._call_tool("unmask_email", {"source": MAIL}))
    for bad in (("company_software", {}), ("company_history", {"site": "a.com", "only": "mood"}), ("unmask_email", {})):
        with pytest.raises(ValueError):
            mcp._call_tool(*bad)


def test_a_new_tool_is_never_counted_as_sending():
    assert all(t["name"] in scopes.TOOLS for t in mcp.TOOLS)
