"""
``openleads constitution`` and ``openleads ledger``: the limits every send obeys, and
the record that shows it did.

    openleads constitution            what's in force, and today's budget
    openleads constitution init       write a starter constitution.toml to edit
    openleads ledger                  the latest entries: sends, holds, agent tool calls
    openleads ledger verify           check the hash chain from the first entry
"""
from __future__ import annotations

import json
import sys
import time

from openleads import ui
from openleads.autopilot import constitution, ledger
from openleads.db import DB


def add_parser(sub) -> None:
    c = sub.add_parser("constitution", help="the limits every send obeys, whoever asks",
                       description="constitution.toml holds limits OpenLeads checks before "
                                   "every email, under you, schedules, workflows and AI agents: "
                                   "a daily budget, who first emails may go to, phrases that "
                                   "hold an email, and reply words that hand a conversation to "
                                   "a person.")
    c.add_argument("--json", action="store_true", help="print JSON")
    ca = c.add_subparsers(dest="c_action", metavar="<init>")
    init = ca.add_parser("init", help="write a starter constitution.toml to edit")
    init.add_argument("--force", action="store_true", help="replace an existing file")
    c.set_defaults(func=cmd_constitution, c_action=None)

    lg = sub.add_parser("ledger", help="the hash-chained record of every send and agent action",
                        description="Every real send, hold and AI agent tool call, each entry "
                                    "carrying the hash of the one before, so nothing can be "
                                    "edited, removed or reordered without `verify` saying where.")
    lg.add_argument("--json", action="store_true", help="print JSON")
    lg.add_argument("--limit", type=int, default=20, help="how many to show (default 20)")
    la = lg.add_subparsers(dest="lg_action", metavar="<verify>")
    la.add_parser("verify", help="check the chain from the first entry")
    lg.set_defaults(func=cmd_ledger, lg_action=None)


def cmd_constitution(args) -> int:
    if args.c_action == "init":
        return _init(args.force)
    db = DB()
    try:
        st = constitution.status(db)
    finally:
        db.close()
    if args.json:
        print(json.dumps(st, indent=2))
        return 1 if st.get("error") else 0
    if not st["in_force"]:
        print("No constitution yet: the usual limits apply (warm-up, suppression, outreach.txt).")
        print(ui.c("  openleads constitution init   writes one to edit", ui.GREY))
        return 0
    if st.get("error"):
        print(ui.c("Sending is stopped.", ui.RED) + f" {st['file']} has a mistake:")
        print(f"  {st['error']}")
        return 1
    print(ui.c("In force", ui.GREEN) + ui.c(f"  {st['file']}", ui.GREY))
    for line in st["plain"]:
        print(f"  · {line}")
    auto = st.get("autonomy")
    if auto:
        color = ui.GREEN if auto["level"] == "send" else ui.AMBER
        word = "Sending on its own." if auto["level"] == "send" else "Proposing."
        text = auto["plain"]
        if text.startswith("Proposing: "):
            text = text[len("Proposing: "):]
        print(ui.c(word, color) + " " + text[:1].upper() + text[1:])
    left = st["budget_left_today"]
    if left is not None:
        print(ui.c(f"Today: {st['sent_today']} sent, {left} left.", ui.GREY))
    return 0


def _init(force: bool) -> int:
    path = constitution.path()
    if path.exists() and not force:
        print(f"[!] {path} already exists. Edit it, or pass --force to replace it.",
              file=sys.stderr)
        return 1
    path.write_text(constitution.STARTER, encoding="utf-8")
    print(ui.c("Wrote", ui.GREEN) + f" {path}")
    print(ui.c("  Edit it, then check it with: openleads constitution", ui.GREY))
    return 0


def cmd_ledger(args) -> int:
    db = DB()
    try:
        if args.lg_action == "verify":
            return _verify(db, args.json)
        rows = ledger.recent(db, limit=args.limit)
        if args.json:
            print(json.dumps({"entries": rows}, indent=2))
            return 0
        if not rows:
            print("The ledger is empty. Real sends and AI agent actions are recorded here.")
            return 0
        for r in reversed(rows):
            when = time.strftime("%Y-%m-%d %H:%M", time.localtime(r["ts"]))
            d = r["detail"] or {}
            who = "(erased)" if d.get("erased") else d.get("email") or ""
            print(ui.c(f"{r['id']:>5}  {when}  {r['actor']:<9}", ui.GREY)
                  + f"{r['action']:<13} {ledger.headline(r)}"
                  + (ui.c(f"  {who}", ui.GREY) if who else ""))
        return 0
    finally:
        db.close()


def _verify(db, as_json: bool) -> int:
    v = ledger.verify(db)
    if as_json:
        print(json.dumps(v, indent=2))
        return 0 if v["ok"] else 1
    if not v["ok"]:
        print(ui.c("Ledger broken", ui.RED) + f" at entry {v['at']}: {v['problem']}.")
        return 1
    erased = f", {v['erased']} erased at a person's request" if v["erased"] else ""
    print(ui.c("Ledger intact", ui.GREEN) + f": {v['entries']} entries{erased}.")
    print(ui.c(f"  head {v['head']}", ui.GREY))
    print(ui.c("  Note the head somewhere else; a later verify shows if anything was cut off "
               "the end.", ui.GREY))
    return 0
