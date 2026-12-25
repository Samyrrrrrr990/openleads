"""One company's history as a page you can send someone (``openleads log --html``).

A single file with no scripts, fonts or requests of its own. Everything read from the
company's site is escaped, and every change links to the two archived copies behind it.
"""
from __future__ import annotations

from html import escape

REPO = "https://github.com/Samyrrrrrr990/openleads"
ARCHIVE = "https://web.archive.org/"
NAMES = {"pricing": "Pricing", "headline": "Headline", "customers": "Customers", "stack": "Tools"}

CSS = """
:root{color-scheme:light dark;--bg:#fcfcfc;--card:#fff;--line:#e4e4e7;--text:#18181b;--muted:#5f5f6a;
--pricing:#23964f;--headline:#1b4ed8;--customers:#b06f00;--stack:#6b6b74}
@media(prefers-color-scheme:dark){:root{--bg:#0b0b0d;--card:#141417;--line:#2a2a30;--text:#f4f4f5;
--muted:#a1a1aa;--pricing:#4cc47c;--headline:#8fb0ff;--customers:#e5ab45;--stack:#a1a1aa}}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--text);
font:16px/1.55 "Atkinson Hyperlegible Next",system-ui,-apple-system,"Segoe UI",sans-serif}
main{max-width:760px;margin:0 auto;padding:56px 20px 72px}h1{font-size:34px;line-height:1.15;margin:0 0 8px;
letter-spacing:-.02em;overflow-wrap:anywhere}.sub{color:var(--muted);margin:0 0 36px}
ol{list-style:none;margin:0;padding:0}li{display:grid;grid-template-columns:104px 1fr;gap:20px;padding:18px 0;
border-top:1px solid var(--line)}time{font-variant-numeric:tabular-nums;color:var(--muted);font-size:14px;
padding-top:2px}.kind{font-size:13px;font-weight:700}.text{margin:2px 0;font-size:18px;overflow-wrap:anywhere}
.was{margin:2px 0;color:var(--muted);overflow-wrap:anywhere}.src{font-size:14px;margin:6px 0 0}
a{color:inherit;text-underline-offset:3px}.src a{color:var(--muted);margin-right:14px}
footer{border-top:1px solid var(--line);margin-top:8px;padding-top:20px;color:var(--muted);font-size:14px}
code{font-family:ui-monospace,"SF Mono",Menlo,Consolas,monospace}
@media(max-width:560px){li{grid-template-columns:1fr;gap:4px}main{padding-top:36px}h1{font-size:28px}}
"""


def _link(url: str, text: str) -> str:
    return f'<a href="{escape(url)}" rel="noopener nofollow">{text}</a>' if url.startswith(ARCHIVE) else ""


def _entry(ch) -> str:
    was = ""
    if ch.was:
        was = f'<p class="was">Before: {escape(str(ch.was))}</p>'
    links = _link(ch.evidence, "Archived copy") + _link(ch.before, "The one before")
    return (f'<li><time datetime="{escape(ch.by)}">{escape(ch.by)}</time><div>'
            f'<span class="kind" style="color:var(--{ch.kind})">{NAMES[ch.kind]}</span>'
            f'<p class="text">{escape(ch.text)}</p>{was}<p class="src">{links}</p></div></li>')


def gallery(rows: list, canonical: str = "") -> str:
    """The index of several histories: ``[(site, changes, first year, last year)]``."""
    items = "\n".join(
        f'<li><time>{escape(a)} to {escape(b)}</time><div><p class="text"><a href="{escape(site)}/">{escape(site)}</a></p>'
        f'<p class="was">{n} change{"" if n == 1 else "s"}</p></div></li>' for site, n, a, b in rows)
    link = f'<link rel="canonical" href="{escape(canonical)}" />\n' if canonical else ""
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width, initial-scale=1" />
<title>git log for companies: pricing and headline history</title>
<meta name="description" content="When well-known companies changed their pricing and their headline, read from the Internet Archive, with an archived copy behind every line." />
{link}<style>{CSS}</style>
</head>
<body>
<main>
<h1>git log, for companies</h1>
<p class="sub">When they changed their pricing and what they say they do, with an archived copy behind every line. Any other company: <code>pipx run openleads log acme.com</code></p>
<ol>
{items}
</ol>
<footer><p>Made with <a href="{REPO}">OpenLeads</a>, free and open source. Copies are from the <a href="https://archive.org/" rel="noopener">Internet Archive</a>. None of these companies made or checked these pages.</p></footer>
</main>
</body>
</html>
"""


def render(res, canonical: str = "") -> str:
    """The page for one :class:`openleads.timeline.Timeline`."""
    site, n = escape(res.site), len(res.changes)
    said = f"{n} change{'' if n == 1 else 's'} in {res.shots} of {res.copies} archived copies, " \
           f"{escape(res.first[:7])} to {escape(res.last[:7])}"
    body = "\n".join(_entry(c) for c in res.changes) or \
        "<li><time></time><div>Nothing changed between the copies that could be read.</div></li>"
    link = f'<link rel="canonical" href="{escape(canonical)}" />\n' if canonical else ""
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width, initial-scale=1" />
<title>{site}: pricing and headline history</title>
<meta name="description" content="When {site} changed its pricing, headline, tools and customers, with an archived copy behind every line. {said}." />
{link}<style>{CSS}</style>
</head>
<body>
<main>
<h1>{site}</h1>
<p class="sub">{said}</p>
<ol>
{body}
</ol>
<footer>
<p>Dates are the first archived copy that shows a change, so the change itself may be earlier. Copies are from the <a href="https://web.archive.org/web/*/{site}" rel="noopener">Internet Archive</a>. This page isn't made by or connected to {site}.</p>
<p>Made with <a href="{REPO}">OpenLeads</a>: <code>pipx run openleads log {site}</code></p>
</footer>
</main>
</body>
</html>
"""
