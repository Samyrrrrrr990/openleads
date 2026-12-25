#!/usr/bin/env python3
"""Write site/log/: one page per company with its history from the Internet Archive.

    python3 scripts/build_history.py linear.app figma.com:2015  # read these (from a year on)
    python3 scripts/build_history.py --cached linear.app        # draw it again, reading next to nothing
    python3 scripts/build_history.py --index                    # only the index

Each page is what ``openleads log SITE --html`` writes. Copies already read are cached, so
running it again only reads new ones. Look at a page before committing it.
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
OUT = ROOT / "site" / "log"
BASE = "https://samyrrrrrr990.github.io/openleads/log/"


def build(asked: str, shots: int = 12, probes: int = 8) -> str:
    from openleads import timeline, timeline_page
    from openleads.cache.store import Cache
    site, _, since = asked.partition(":")      # figma.com:2015, once Figma owned the name
    cache = Cache()
    try:
        res = timeline.read(site, cache=cache, since=since, kinds=("pricing", "headline"), shots=shots, probes=probes)
    finally:
        cache.close()
    if res.error or not res.changes:
        return f"{site}: skipped ({res.error or 'no changes'})"
    folder = OUT / res.site
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "index.html").write_text(timeline_page.render(res, canonical=f"{BASE}{res.site}/"), encoding="utf-8")
    (folder / "history.json").write_text(timeline.dumps(res) + "\n", encoding="utf-8")
    return f"{site}: {len(res.changes)} changes in {res.shots} of {res.copies} copies"


def index() -> None:
    from openleads import timeline_page
    rows = []
    for f in sorted(OUT.glob("*/history.json")):
        d = json.loads(f.read_text(encoding="utf-8"))
        rows.append((d["site"], len(d["changes"]), d["first"][:4], d["last"][:4]))
    (OUT / "index.html").write_text(timeline_page.gallery(rows, canonical=BASE), encoding="utf-8")
    print(f"index: {len(rows)} companies")


if __name__ == "__main__":
    for name in [a for a in sys.argv[1:] if not a.startswith("-")]:
        print(build(name, *((2, 0) if "--cached" in sys.argv else ())), flush=True)
    if "--index" in sys.argv:
        index()
