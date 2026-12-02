"""outreach.txt from the outside: the CLI, the MCP tool and the web API."""
import json
import subprocess
import sys
import threading
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer

import pytest

from openleads import cli, mcp
from openleads.db import DB
from openleads.outreach import outreach_txt as ot
from openleads.web.server import Handler

ACME = ("Policy: ask-first\nContact: mailto:vendors@acme.example\n"
        "Wanted: payroll software\nUnwanted: SEO\nFrequency: 1/quarter\nExpires: 2099-01-01\n")


@pytest.fixture(autouse=True)
def home(monkeypatch, tmp_path):
    monkeypatch.setenv("OPENLEADS_HOME", str(tmp_path))
    return tmp_path


@pytest.fixture
def site(monkeypatch):
    """A tiny web: FILES[domain] is served; DOWN domains time out; the rest 404."""
    state = {"files": {"acme.example": ACME}, "down": set()}

    def fake(url, timeout):
        host = url.split("/")[2]
        if host in state["down"]:
            raise OSError("timed out")
        if url.endswith("/.well-known/outreach.txt") and host in state["files"]:
            return state["files"][host]
        raise ot.NotThere("404")
    monkeypatch.setattr(ot, "_open", fake)
    return state


# --- CLI ---------------------------------------------------------------------------------- #
def test_check_a_domain(site, capsys):
    assert cli.main(["outreach-txt", "check", "acme.example"], _tips=False) == 0
    out = capsys.readouterr().out
    assert "Policy: ask-first" in out and "vendors@acme.example" in out
    assert "No problems found." in out


def test_check_json(site, capsys):
    assert cli.main(["outreach-txt", "check", "https://acme.example/", "--json"], _tips=False) == 0
    d = json.loads(capsys.readouterr().out)
    assert d["found"] is True and d["frequency"] == "1/quarter" and d["explain"]


def test_check_a_domain_without_one(site, capsys):
    assert cli.main(["outreach-txt", "check", "plain.example"], _tips=False) == 0
    assert "has no outreach.txt" in capsys.readouterr().out


def test_check_an_unreachable_domain_says_so(site, capsys):
    site["down"].add("slow.example")
    assert cli.main(["outreach-txt", "check", "slow.example"], _tips=False) == 1
    err = capsys.readouterr().err
    assert "couldn't reach slow.example: timed out" in err


def test_check_a_local_file_reports_errors(tmp_path, capsys):
    p = tmp_path / "outreach.txt"
    p.write_text("Policy: maybe\nWanted: payroll\n")
    assert cli.main(["outreach-txt", "check", "--file", str(p)], _tips=False) == 1
    out = capsys.readouterr().out
    assert "Policy must be open, ask-first or no-cold-email" in out
    assert "no Expires date" in out


def test_check_a_file_that_isnt_one(tmp_path, capsys):
    p = tmp_path / "index.html"
    p.write_text("<!doctype html><html></html>")
    assert cli.main(["outreach-txt", "check", "--file", str(p)], _tips=False) == 1
    assert "isn't an outreach.txt" in capsys.readouterr().err


def test_new_with_options_prints_a_valid_file(capsys):
    assert cli.main(["outreach-txt", "new", "--domain", "acme.example", "--policy", "ask-first",
                     "--contact", "vendors@acme.example", "--wanted", "payroll software, SOC 2",
                     "--frequency", "1/quarter", "--expires", "2027-12-31"], _tips=False) == 0
    text = capsys.readouterr().out
    assert text.startswith("# https://acme.example/.well-known/outreach.txt\n")
    f = ot.parse(text)
    assert f.policy == "ask-first" and f.mailto_contacts == ["vendors@acme.example"]
    assert f.wanted == ["payroll software", "SOC 2"] and f.expires == "2027-12-31"
    assert not f.errors and not f.warnings


def test_new_writes_a_file(tmp_path, capsys):
    out = tmp_path / "o.txt"
    assert cli.main(["outreach-txt", "new", "--policy", "no-cold-email", "-o", str(out)],
                    _tips=False) == 0
    assert "Policy: no-cold-email" in out.read_text()
    assert "Publish it at" in capsys.readouterr().err


def test_new_rejects_a_bad_value(capsys):
    assert cli.main(["outreach-txt", "new", "--frequency", "3/fortnight"], _tips=False) == 2
    assert "1/quarter" in capsys.readouterr().err


def test_bare_command_shows_usage(capsys):
    assert cli.main(["outreach-txt"], _tips=False) == 2
    assert "check" in capsys.readouterr().err


def test_it_is_listed_in_help_all(capsys):
    assert cli.main(["help", "all"], _tips=False) == 0
    assert "  outreach-txt " in capsys.readouterr().out


def test_python_dash_m_returns_the_exit_code(tmp_path):
    r = subprocess.run([sys.executable, "-m", "openleads", "outreach-txt", "new", "--frequency",
                        "nope"], check=False, capture_output=True, text=True, timeout=60,
                       env={"OPENLEADS_HOME": str(tmp_path), "PATH": "/usr/bin:/bin"})
    assert r.returncode == 2


# --- MCP ------------------------------------------------------------------------------------- #
def _tool(name, **args):
    r = mcp.handle({"jsonrpc": "2.0", "id": 1, "method": "tools/call",
                    "params": {"name": name, "arguments": args}})["result"]
    assert r["isError"] is False, r["content"][0]["text"]
    return r["structuredContent"]


def test_the_mcp_tool_is_listed_read_only():
    tools = mcp.handle({"jsonrpc": "2.0", "id": 1, "method": "tools/list"})["result"]["tools"]
    t = {x["name"]: x for x in tools}["check_outreach_txt"]
    assert t["annotations"]["readOnlyHint"] is True and t["inputSchema"]["required"] == ["domain"]


def test_the_mcp_tool_answers_may_i_email_this(site):
    d = _tool("check_outreach_txt", domain="acme.example", to="jane@acme.example")
    assert d["found"] is True and d["decision"]["action"] == "hold"
    assert d["decision"]["suggest"] == "vendors@acme.example"
    ok = _tool("check_outreach_txt", domain="acme.example", to="vendors@acme.example",
               message="payroll for small teams")
    assert ok["decision"]["action"] == "send"
    seo = _tool("check_outreach_txt", domain="acme.example", to="vendors@acme.example",
                message="we fix SEO")
    assert seo["decision"]["rule"] == "unwanted"
    again = _tool("check_outreach_txt", domain="acme.example", to="vendors@acme.example",
                  follow_up=True)
    assert again["decision"]["rule"] == "policy"
    none = _tool("check_outreach_txt", domain="", to="ann@plain.example")
    assert none["found"] is False and none["decision"]["action"] == "send"


# --- web API ----------------------------------------------------------------------------------- #
@pytest.fixture
def base():
    httpd = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    t = threading.Thread(target=httpd.serve_forever, daemon=True)
    t.start()
    yield f"http://127.0.0.1:{httpd.server_address[1]}"
    httpd.shutdown()
    httpd.server_close()


def _req(base, path, body=None):
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(base + path, data=data, method="POST" if data else "GET",
                                 headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=10) as r:
            return r.status, json.loads(r.read())
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read())


def test_checking_from_the_app_keeps_the_reading(site, base, set_setting):
    db = DB()
    db.upsert_lead({"email": "jane@acme.example", "first_name": "Jane", "organization": "Acme",
                    "title": "VP of Finance", "tier": "safe"})
    db.close()
    set_setting("sender_context", "Payroll software for small teams.")
    _, d = _req(base, "/api/people/get?email=jane@acme.example")
    assert d["outreach"] is None                                   # never read yet
    code, r = _req(base, "/api/outreach-txt/check", {"email": "jane@acme.example"})
    assert code == 200 and r["found"] is True and r["decision"]["rule"] == "contact"
    _, d = _req(base, "/api/people/get?email=jane@acme.example")
    o = d["outreach"]
    assert o["policy"] == "ask-first" and o["wanted_match"] == ["payroll software"]
    assert o["decision"]["action"] == "hold" and "vendors@acme.example" in o["decision"]["reason"]
    assert o["suggest_known"] is False
    assert "outreach" not in d["account"]                           # not sent twice
    assert d["contact"]["fit_score"] >= 15
    # The company takes the file down: checking again clears it everywhere.
    del site["files"]["acme.example"]
    _, r = _req(base, "/api/outreach-txt/check", {"domain": "acme.example"})
    assert r["found"] is False
    _, d = _req(base, "/api/people/get?email=jane@acme.example")
    assert d["outreach"] is None
    db = DB()
    try:
        assert "outreach" not in json.loads(db.get_lead("jane@acme.example")["data"])
    finally:
        db.close()


def test_an_unreachable_site_changes_nothing(site, base):
    site["down"].add("acme.example")
    code, r = _req(base, "/api/outreach-txt/check", {"domain": "acme.example"})
    assert code == 200 and r["unreachable"] == "timed out" and r["found"] is False


def test_render_from_the_app(base):
    code, r = _req(base, "/api/outreach-txt/render",
                   {"fields": {"policy": "open", "wanted": "payroll software",
                               "expires": "2027-12-31"}})
    assert code == 200 and "Wanted: payroll software" in r["text"]
    assert any("payroll software" in line for line in r["explain"])
    code, r = _req(base, "/api/outreach-txt/render", {"fields": {"policy": "sometimes"}})
    assert code == 400
