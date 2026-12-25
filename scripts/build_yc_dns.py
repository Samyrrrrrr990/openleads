#!/usr/bin/env python3
"""Count the software Y Combinator companies have set up, from public DNS, for site/xray/.

    python3 scripts/build_yc_dns.py

Writes site/data/yc-dns.json (totals only, no company is named) and the table in
site/xray/index.html between the yc markers. About a minute; answers are cached for a week.
"""
import json
import re
import sys
from collections import Counter
from datetime import date
from html import escape
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
# Records most sites have for ads, search or app links: they say little about the software.
QUIET = {"Google (site verified)", "Microsoft (domain verified)", "Apple", "Meta", "LinkedIn", "TikTok (developer)",
         "TikTok", "Pinterest", "GlobalSign", "HubSpot (developer)", "MCP registry"}
SHOWN = 24


def main() -> None:
    from openleads import xray
    from openleads.cache.store import Cache
    cache = Cache()
    try:
        scans = xray.scan_many(xray.yc_companies(cache), cache=cache)
    finally:
        cache.close()
    count = Counter(p.name for _, s in scans for p in s.products if p.known)
    n, today = len(scans), date.today().isoformat()
    data = {"date": today, "companies": n, "products": dict(count.most_common())}
    (ROOT / "site/data/yc-dns.json").write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")

    def pct(name):
        return f"{count[name] / n:.0%}"
    rows = [(k, v) for k, v in count.most_common() if k not in QUIET][:SHOWN]
    top = rows[0][1]
    bars = "\n".join(f'<tr><td>{escape(k)}</td><td>{v / n:.1%}</td><td>{v:,}</td>'
                     f'<td><i style="width:{100 * v / top:.1f}%"></i></td></tr>' for k, v in rows)
    body = f"""
    <h2>What {n:,} Y Combinator companies have set up</h2>
    <p>Every active company in the public YC directory whose DNS answered, checked on {today}. {pct("Google Workspace")} get their mail from Google and {pct("Microsoft 365")} name Microsoft 365. {pct("Anthropic")} have verified their domain with Anthropic, {pct("OpenAI")} with OpenAI and {pct("Cursor")} with Cursor. {count["MCP registry"]} have published a key for the MCP registry.</p>
    <table class="tl-bars">
      <thead><tr><th scope="col">Product</th><th scope="col">Share</th><th scope="col">Companies</th><th scope="col"><span class="sr-only">Bar</span></th></tr></thead>
      <tbody>
{bars}
      </tbody>
    </table>
    <p class="tl-quiet">Read these as floors. A company shows up only if it verified its domain, and products ask for that at different points: some for every team, some only for single sign-on. So a gap between two products isn't a gap in users. Records for ads, search and app stores are left out. <a href="../data/yc-dns.json">All the totals</a>, or see the companies with <code>openleads uses anthropic</code>.</p>
    """
    page = ROOT / "site/xray/index.html"
    html = page.read_text(encoding="utf-8")
    html = re.sub(r"(<!-- yc:start -->).*?(<!-- yc:end -->)", lambda m: m.group(1) + body + m.group(2), html, flags=re.S)
    page.write_text(html, encoding="utf-8")
    print(f"{n} companies, {len(count)} products")


if __name__ == "__main__":
    main()
