"""What an AI agent over MCP may do: the constitution's [agents] section."""
import pytest

from openleads import mcp
from openleads.autopilot import constitution as C
from openleads.autopilot import scopes
from openleads.db import DB


@pytest.fixture(autouse=True)
def home(tmp_path, monkeypatch):
    monkeypatch.setenv("OPENLEADS_HOME", str(tmp_path))
    monkeypatch.setattr(mcp, "AGENT", "")
    DB().close()
    return tmp_path


@pytest.fixture
def law(home):
    def write(text):
        (home / "constitution.toml").write_text(text, encoding="utf-8")
    return write


def listed():
    resp = mcp.handle({"jsonrpc": "2.0", "id": 1, "method": "tools/list"})
    return {t["name"] for t in resp["result"]["tools"]}


def call(name, args=None):
    return mcp.handle({"jsonrpc": "2.0", "id": 2, "method": "tools/call",
                       "params": {"name": name, "arguments": args or {}}})["result"]


def test_every_tool_has_a_capability():
    names = {t["name"] for t in mcp.all_tools()}
    assert names <= set(scopes.TOOLS), sorted(names - set(scopes.TOOLS))
    assert set(scopes.TOOLS.values()) <= set(scopes.CAPABILITIES)


def test_without_the_section_an_agent_may_use_every_tool(law):
    assert listed() == {t["name"] for t in mcp.all_tools()}
    law("[budget]\nemails_per_day = 5\n")
    assert "approve_draft" in listed()


def test_the_default_scope_hides_and_refuses_the_rest(law):
    law('[agents]\ndefault = ["read", "draft"]\n')
    names = listed()
    assert {"get_constitution", "search_contacts", "draft_email"} <= names
    assert not names & {"approve_draft", "find_leads", "save_contacts", "run_workflow"}
    res = call("approve_draft", {"id": 1})
    assert res["isError"]
    text = res["content"][0]["text"]
    assert "approve_draft" in text and "send" in text and "read, draft" in text
    db = DB()
    try:
        row = db.query_one("SELECT actor, action, summary FROM ledger ORDER BY id DESC LIMIT 1")
    finally:
        db.close()
    assert row["action"] == "tool" and row["actor"] == "agent"
    assert "not allowed" in row["summary"]


def test_a_named_agent_gets_its_own_scope(law, monkeypatch):
    law('[agents]\ndefault = ["read"]\nresearcher = ["read", "find", "workspace"]\n')
    monkeypatch.setattr(mcp, "AGENT", "researcher")
    names = listed()
    assert {"find_leads", "save_contacts"} <= names and "approve_draft" not in names
    st = call("get_constitution")["structuredContent"]
    assert st["agent"] == {"name": "researcher", "may": ["read", "find", "workspace"]}


def test_read_is_always_allowed_and_unknown_names_only_read(law, monkeypatch):
    law('[agents]\nresearcher = ["find"]\n')
    assert C.load().agents["researcher"] == ("read", "find")
    monkeypatch.setattr(mcp, "AGENT", "")                      # no default: read only
    assert "find_leads" not in listed() and "search_contacts" in listed()
    monkeypatch.setattr(mcp, "AGENT", "stranger")              # not in the file: read only
    assert "find_leads" not in listed()


def test_a_broken_file_leaves_agents_read_only(law):
    law('[agents]\ndefault = ["read", "send"\n')
    names = listed()
    assert "approve_draft" not in names and "get_constitution" in names


@pytest.mark.parametrize("text,said", [
    ('[agents]\ndefault = ["read", "fly"]', 'isn\'t a capability'),
    ('[agents]\ndefault = "read"', "should be a list"),
    ('[agents]\n"two words" = ["read"]', "a single word"),
])
def test_mistakes_are_said_plainly(text, said):
    with pytest.raises(ValueError) as e:
        C._rules(C.toml_lite.parse(text))
    assert said in str(e.value)


def test_named_agents_are_ledgered_by_name(law, monkeypatch):
    law('[agents]\ndefault = ["read", "workspace"]\n')
    monkeypatch.setattr(mcp, "AGENT", "")
    db = DB()
    try:
        db.upsert_lead({"email": "jo@a.example"})
    finally:
        db.close()
    law('[agents]\nhelper = ["read", "workspace"]\n')
    monkeypatch.setattr(mcp, "AGENT", "helper")
    assert not call("tag_contacts", {"emails": ["jo@a.example"], "tags": ["x"]})["isError"]
    db = DB()
    try:
        assert db.scalar("SELECT actor FROM ledger ORDER BY id DESC LIMIT 1") == "agent (helper)"
    finally:
        db.close()


def test_the_rules_say_it_in_words(law):
    law('[agents]\ndefault = ["read", "draft"]\nresearcher = ["find"]\n')
    words = " ".join(C.load().plain())
    assert "AI agents over MCP may read and draft" in words
    assert "openleads mcp --as researcher" in words


def test_the_cli_passes_the_name(monkeypatch):
    from openleads import cli
    seen = []
    monkeypatch.setattr(mcp, "serve", lambda: seen.append(mcp.AGENT) or 0)
    assert cli.main(["mcp", "--as", "researcher"]) == 0
    assert seen == ["researcher"]
