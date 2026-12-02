"""
``openleads commons``: the open dataset of company email formats.

    openleads commons pull        download it; formats fill gaps in what you've seen
    openleads commons status      how many formats you have, and from where
    openleads commons export      what this install has seen that the Commons could use
"""
from __future__ import annotations

import json
import sys

from openleads import commons, ui
from openleads.db import DB


def add_parser(sub) -> None:
    cm = sub.add_parser("commons", help="the open dataset of company email formats",
                        description="The Commons: an open dataset of company email formats "
                                    "(acme.com uses {first}.{last}). No names or addresses, "
                                    "and never a domain with fewer than three people seen.")
    acts = cm.add_subparsers(dest="cm_action", metavar="<pull|status|export>")
    pl = acts.add_parser("pull", help="download the dataset",
                         description="Download the Commons and keep a copy in your workspace. "
                                     "When OpenLeads has seen no address at a company, it builds "
                                     "one from the Commons format and says so.")
    pl.add_argument("--from", dest="source", metavar="URL",
                    help="an https URL or file instead of the commons_url setting")
    acts.add_parser("status", help="how many formats you have, and from where")
    ex = acts.add_parser("export", help="what this install would share (nothing is sent)",
                         description="The formats this install has seen for three or more "
                                     "different people at one company. Nothing leaves your "
                                     "machine; this only shows what the Commons could use.")
    ex.add_argument("--json", action="store_true", help="print JSON")
    ex.add_argument("--into", metavar="CSV", help="merge into a dataset file (maintainers)")
    ex.add_argument("--source", default="benchmark", help="who the rows come from (with --into)")
    cm.set_defaults(func=cmd_commons, cm_action=None)


def cmd_commons(args) -> int:
    db = DB()
    try:
        if args.cm_action == "pull":
            return _pull(db, args.source)
        if args.cm_action == "export":
            if args.into:
                return _merge(db, args.into, args.source)
            return _export(db, args.json)
        return _status(db)
    finally:
        db.close()


def _pull(db, source) -> int:
    try:
        out = commons.pull(db, source)
    except (OSError, ValueError) as e:
        print(f"[!] couldn't read the Commons from {source or commons.url()}: {e}",
              file=sys.stderr)
        print("    What you had before is unchanged.", file=sys.stderr)
        return 1
    n = out["formats"]
    print(ui.c(f"Pulled {n} format{'s' if n != 1 else ''}", ui.GREEN)
          + ui.c(f" from {out['url']}"
                 + (f" ({out['skipped']} rows skipped: they broke the rules)"
                    if out["skipped"] else "") + ".", ui.GREY))
    return 0


def _status(db) -> int:
    s = commons.status(db)
    if not s["formats"]:
        print("No Commons formats yet. Get them: openleads commons pull")
        return 0
    print(f"{s['formats']} formats for {s['domains']} companies, pulled {s['pulled']} "
          f"from {s['url']}")
    return 0


def _merge(db, path: str, source: str) -> int:
    try:
        out = commons.merge(path, commons.export(db), source=source)
    except ValueError as e:
        print(f"[!] {e}", file=sys.stderr)
        return 2
    print(f"{path}: {out['rows']} formats ({out['added']} new, {out['updated']} updated)")
    return 0


def _export(db, as_json: bool) -> int:
    rows = commons.export(db)
    summary = commons.export_summary(db)
    if as_json:
        print(json.dumps({"formats": rows, **summary}, indent=2))
        return 0
    if not rows:
        print(f"Nothing to share yet: {summary['domains']} companies seen, none with three "
              "different people.")
        return 0
    print(ui.c("What the Commons could use from this install", ui.BOLD)
          + ui.c(" (nothing is sent)", ui.GREY))
    for r in rows:
        print(f"  {r['domain']:<32} {r['format']:<16} {r['people']} people")
    print(ui.c(f"\n  {summary['too_few_people']} more companies stay private: fewer than "
               "three people seen.", ui.FAINT))
    return 0
