"""The browser tools (site/xray, site/unmask) give the same answers as the commands they are
ported from. Needs Node; those tests are skipped without it."""
import base64
import json
import shutil
import subprocess
from pathlib import Path

import pytest

from openleads import unmask, xray

ROOT = Path(__file__).resolve().parent.parent
NODE = shutil.which("node")
needs_node = pytest.mark.skipif(not NODE, reason="needs Node")


@pytest.mark.parametrize("name", ["saas.json", "senders.json"])
def test_the_site_ships_the_same_rules(name):
    assert (ROOT / "site/data" / name).read_bytes() == (ROOT / "openleads" / name).read_bytes(), (
        f"cp openleads/{name} site/data/{name}")


def node(script: str, data):
    out = subprocess.run([NODE, "-e", script], input=json.dumps(data), capture_output=True, text=True, timeout=60)
    assert out.returncode == 0, out.stderr
    return json.loads(out.stdout)


RECORDS = {
    "acme.com TXT": ["linear-domain-verification=1", "\"cursor-domain-verification-ab=2\"", "MS=ms123", "docusign=9",
                     "acme-domain-verification=x", "dtm-domain-verification=1", "neat-pulse-domain-verification-X=1",
                     "ZOOM_verify_abc", "notion_verify_82^x", "work-os-admin-danger-domain-verification-x=1", "hello",
                     "v=MCPv1; k=ed25519; p=abc", "constructor-verification=1", "00D5g000004ABCD=x",
                     "v=spf1 include:mail.zendesk.com include:spf1.acme.com redirect=_spf.google.com"],
    "spf1.acme.com TXT": ["v=spf1 include:sendgrid.net include:spf1.acme.com include:x.unknown.example -all"],
    "acme.com MX": ["1 aspmx.l.google.com.", "5 acme-com.mail.protection.outlook.com."],
    "_dmarc.acme.com TXT": ["v=DMARC1; rua=mailto:a@ag.dmarcian.com,mailto:b@acme.com"],
    "help.acme.com CNAME": ["acme.zendesk.com."], "status.acme.com CNAME": ["x.stspg-customer.com."]}
KIND = {"TXT": 16, "MX": 15, "CNAME": 5}


def answer(name, kind):
    return {"Status": 0, "Answer": [{"type": KIND[kind], "data": v} for v in RECORDS.get(f"{name} {kind}", [])]}


@needs_node
@pytest.mark.parametrize("site", ["https://www.Acme.com/pricing?x=1", "nothing.example", "acme"])
def test_xray_agrees(site):
    script = f"""const m = require({json.dumps(str(ROOT / 'site/xray/xray.js'))});
      const rules = require({json.dumps(str(ROOT / 'site/data/saas.json'))});
      const d = JSON.parse(require('fs').readFileSync(0, 'utf8')), kind = {json.dumps(KIND)};
      const ask = async (n, t) => ({{Status: 0, Answer: (d.records[`${{n}} ${{t}}`] || []).map((v) => ({{type: kind[t], data: v}}))}});
      m.scan(d.site, rules, ask).then((r) => console.log(JSON.stringify(r)));"""
    assert node(script, {"site": site, "records": RECORDS}) == xray.scan(site, ask=answer).to_dict()


HTML = """<style>a{color:red}</style><p>Hi {{first_name}}, w\u200bo\u200brld &amp; more at acme.example</p>
<a href="https://x.gmtrack.net/c/1?a=1&amp;b=2">acme.example</a> <a href='https://acme.example/x'>see</a>
<a href="mailto:a@b.example">mail</a><img src="https://x.gmtrack.net/o.gif" width=1 height="1">
<img style="display:none" src="https://img.other.example/p.png"><img src="https://ci3.googleusercontent.com/x" width="1">"""
B64 = base64.encodebytes(HTML.encode()).decode()
MAILS = [
    f"From: \"Jo R\" <jo@getacme.example>\nTo: x@y.example\nSubject: =?utf-8?B?UmU6IEhp?= =?utf-8?Q?_th=C3=A9re?=\nReply-To: b@other.co.uk\n"
    f"Content-Type: multipart/alternative; boundary=\"b.1+\"\n\npreamble\n--b.1+\nContent-Type: text/plain\n\nhello\n--b.1+\n"
    f"Content-Type: text/html; charset=utf-8\nContent-Transfer-Encoding: base64\n\n{B64}\n--b.1+--\nafter\n",
    "From: news@shop.example (The Shop)\r\nSubject: Sale\r\nList-Unsubscribe: <https://shop.example/u>,\r\n <mailto:u@shop.example>\r\n"
    "List-Unsubscribe-Post: List-Unsubscribe=One-Click\r\nX-SG-EID: abc\r\nAuthentication-Results: mx; spf=pass; dkim=fail\r\n"
    "DKIM-Signature: v=1; a=x;\r\n d=sendgrid.net; s=1\r\nContent-Type: text/html\r\nContent-Transfer-Encoding: quoted-printable\r\n\r\n"
    "<a href=3D\"https://u1.ct.sendgrid.net/ls/click?x=3D1\">Shop=\r\n now</a> caf=C3=A9\r\n",
    "From: Ann <ann@corp.example>\nTo: b@c.example\nSubject: Re: lunch\nIn-Reply-To: <1@c.example>\n\nSee https://maps.corp.example/x and unsubscribe\n",
    "From: a@b.example\nContent-Type: multipart/mixed; boundary=q\n\n--q\nContent-Type: text/plain; name=\"notes.txt\"\n\nhttps://x.gmtrack.net/1\n"
    "--q\nContent-Type: message/rfc822\n\nFrom: z@z.example\nContent-Type: text/plain\n\nplain body https://www.z.example/\n--q--\n",
    "From: =?utf-8?B?W0FjbWVdIFNhbGVz?= <sales@acme.example>\nReply-To: =?utf-8?Q?=22R=22_=3Cr=40else.example=3E?=\nSubject: x\n\nhi\n",
    "just some words",
]


def _strip(rep: dict) -> dict:
    return {**{k: v for k, v in rep.items() if k not in ("looked_up", "hosts")}, "error": bool(rep["error"])}


@needs_node
@pytest.mark.parametrize("raw", MAILS)
def test_unmask_agrees(raw):
    script = f"""const m = require({json.dumps(str(ROOT / 'site/unmask/unmask.js'))});
      const rules = require({json.dumps(str(ROOT / 'site/data/senders.json'))});
      const raw = Buffer.from(JSON.parse(require('fs').readFileSync(0, 'utf8')), 'utf8').toString('latin1');
      console.log(JSON.stringify(m.read(raw, rules)));"""
    got = node(script, raw)
    want = unmask.read(raw)
    assert _strip(got) == _strip(want.to_dict())
    assert want.error or got["hosts"] == unmask.link_hosts(raw)
