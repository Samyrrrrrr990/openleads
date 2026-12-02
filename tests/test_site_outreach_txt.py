"""The outreach.txt page (site/outreach-txt/ot.js) reads files exactly like the Python
parser, so the page, the CLI and the sender never disagree. Needs Node; skipped without it."""
import json
import shutil
import subprocess
from pathlib import Path

import pytest

from openleads.outreach import outreach_txt as ot

JS = Path(__file__).resolve().parent.parent / "site" / "outreach-txt" / "ot.js"
NODE = shutil.which("node")

FILES = [
    "Policy: ask-first\nContact: mailto:Vendors@Acme.com\nWanted: payroll software, SOC 2\n"
    "Unwanted: SEO\nFrequency: 1/quarter\nExpires: 2099-12-31\n",
    "# comment\n\nPOLICY: No-Cold-Email\nExpires: 2099-01-01T00:00:00Z\n",
    "Policy: maybe\nContact: vendors@acme.com\nContact: https://acme.com/partners\n"
    "Frequency: 3/fortnight\nExpires: 2027-02-30\nAgent: http://x\nCanonical: ftp://x\n",
    "Policy: open\nPolicy: ask-first\nFrequency: 2/months\nFrequency: 1/day\nWanted: a,, b ,\n",
    "Wanted: payroll\nExpires: 2020-01-01\n",
    "just some words\nWanted: x\n",
    "Future-Field: yes\n",
    "<!doctype html><html><body>404</body></html>",
    "",
    "Contact: mailto:a%40b.com?subject=hi\nContact: mailto:not-an-email\n",
]


def _js(files):
    script = (f"const m = require({json.dumps(str(JS))});"
              "const files = JSON.parse(require('fs').readFileSync(0, 'utf8'));"
              "console.log(JSON.stringify(files.map(t => { const f = m.parse(t);"
              " return f && {...f, explain: m.explain(f)}; })));")
    out = subprocess.run([NODE, "-e", script], input=json.dumps(files), capture_output=True,
                         text=True, check=True, timeout=60)
    return json.loads(out.stdout)


def _py(text):
    f = ot.parse(text)
    if f is None:
        return None
    return {"policy": f.policy, "contacts": f.contacts, "wanted": f.wanted, "unwanted": f.unwanted,
            "frequency": list(f.frequency) if f.frequency else None, "agents": f.agents,
            "expires": f.expires, "canonical": f.canonical, "errors": f.errors,
            "warnings": f.warnings, "explain": ot.explain(f)}


@pytest.mark.skipif(NODE is None, reason="needs Node to run the page's script")
def test_the_page_parses_like_python():
    for text, got in zip(FILES, _js(FILES)):
        assert got == _py(text), text


@pytest.mark.skipif(NODE is None, reason="needs Node to run the page's script")
def test_the_page_writes_like_python():
    fields = {"domain": "acme.com", "policy": "ask-first", "contacts": ["vendors@acme.com"],
              "wanted": "payroll software, SOC 2", "unwanted": "SEO", "frequency": "1/quarter",
              "expires": "2027-12-31"}
    script = (f"const m = require({json.dumps(str(JS))});"
              f"process.stdout.write(m.render({json.dumps(fields)}));")
    out = subprocess.run([NODE, "-e", script], capture_output=True, text=True, check=True,
                         timeout=60)
    assert out.stdout == ot.render(fields)
