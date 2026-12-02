"""
``openleads receipt`` and ``openleads erase``: answer "where did you get my email?"
and "delete what you have about me".

    openleads receipt jane@acme.com          what you keep about Jane and how you got it
    openleads receipt jane@acme.com --reply  just the reply to paste into an email
    openleads erase jane@acme.com            delete everything and never add her again
    openleads optout publish ./optout        share your opt-outs as a hashed list
    openleads optout check jane@acme.com     is she on a shared opt-out list you use?
"""
from __future__ import annotations

import json
import sys

from openleads import ui
from openleads.db import DB
from openleads.outreach import glassbox
from openleads.outreach import optout as oo


def add_parser(sub) -> None:
    rc = sub.add_parser("receipt", help="what you keep about one person, and how you got it",
                        description="Everything OpenLeads keeps about one person: where the "
                                    "address came from, why they fit, every field, email and "
                                    "note. --reply prints it as an answer you can send them.")
    rc.add_argument("email", help="their email address")
    rc.add_argument("--reply", action="store_true", help="print only the reply text")
    rc.add_argument("--json", action="store_true", help="print JSON")
    rc.set_defaults(func=cmd_receipt)
    er = sub.add_parser("erase", help="delete everything about one person, for good",
                        description="Delete a person from every part of the workspace (contact, "
                                    "notes, timeline, tasks, drafts, sequences, send log). Only "
                                    "a hash of the address stays, so no search or import can "
                                    "add them back.")
    er.add_argument("email", help="their email address")
    er.add_argument("-y", "--yes", action="store_true", help="don't ask first")
    er.set_defaults(func=cmd_erase)
    op = sub.add_parser("optout", help="share opt-outs as a hashed list, or check one",
                        description="One Unsubscribe: a shared opt-out list as static files. "
                                    "Senders check it by hash prefix, so the list never learns "
                                    "who they were about to email.")
    acts = op.add_subparsers(dest="oo_action", metavar="<publish|check>")
    pb = acts.add_parser("publish", help="write your opt-outs to a registry folder",
                         description="Write (or merge into) a registry folder from everyone "
                                     "who asked you to stop or erase them. Host the folder "
                                     "anywhere and add its URL to optout_lists.")
    pb.add_argument("folder", help="the registry folder, e.g. ./optout")
    pb.add_argument("--prefix", type=int, choices=range(1, 9), metavar="N",
                    help="hex characters per bucket name (default: picked from the size)")
    ck = acts.add_parser("check", help="is an address on any list in optout_lists?")
    ck.add_argument("email", help="the address to check")
    ck.add_argument("--list", action="append", default=[],
                    help="check this registry (URL or folder) instead of your settings")
    op.set_defaults(func=cmd_optout, oo_action=None)


def cmd_receipt(args) -> int:
    db = DB()
    try:
        r = glassbox.receipt(db, args.email)
    finally:
        db.close()
    if r is None:
        print(f"[!] {args.email} isn't in your workspace.", file=sys.stderr)
        return 1
    if args.json:
        print(json.dumps({**r, "text": glassbox.receipt_text(r)}, indent=2))
        return 0
    if args.reply:
        print(glassbox.receipt_text(r))
        return 0
    print(ui.box([ui.c(r["found"]["how"][0].upper() + r["found"]["how"][1:] + ".", ui.WHITE),
                  ui.c(f"evidence: {r['found']['evidence'] or 'none'}"
                       + (f", first seen {r['found']['first_seen']}"
                          if r["found"]["first_seen"] else ""), ui.GREY)],
                 title=f"Receipt · {r['name'] or r['email']}"))
    if r["why"]["reasons"]:
        print(ui.c(f"  Why they fit ({r['why']['fit_score']}/100)", ui.BOLD))
        for x in r["why"]["reasons"]:
            print(f"    {x['points']:+d}  {x['reason']}")
    print(ui.c("  What you keep", ui.BOLD))
    for k in r["kept"]:
        print(f"    {k['field']:<9} {k['value']}")
    if r["emails"]:
        print(f"    Emails    {len(r['emails'])} sent, last {r['emails'][-1]['date']}")
    if r["notes"]:
        print(f"    Notes     {r['notes']}")
    if r["suppressed"]:
        print(ui.c(f"  Not emailed: {r['suppressed']}", ui.AMBER))
    print(ui.c(f"\n  To send this to them: openleads receipt {r['email']} --reply", ui.FAINT))
    return 0


def cmd_erase(args) -> int:
    email = (args.email or "").strip().lower()
    if "@" not in email:
        print("[!] give an email address", file=sys.stderr)
        return 2
    db = DB()
    try:
        known = db.get_lead(email)
        if not args.yes:
            if not sys.stdin.isatty():
                print("[!] erase can't be undone: add --yes to confirm", file=sys.stderr)
                return 2
            what = "everything about " + email if known else email + " (not in your workspace)"
            ans = input(f"Erase {what}? It can't be undone. [y/N] ").strip().lower()
            if ans not in ("y", "yes"):
                print("Nothing erased.")
                return 1
        out = glassbox.erase(db, email)
    finally:
        db.close()
    n = sum(v for k, v in out["removed"].items() if k != "suppression")
    print(ui.c(f"Erased {email}", ui.GREEN) + ui.c(
        f" ({n} records). Only a hash stays, so OpenLeads won't add them again.", ui.GREY))
    return 0


def cmd_optout(args) -> int:
    if args.oo_action == "publish":
        db = DB()
        try:
            out = oo.publish(db, args.folder, prefix=args.prefix)
        finally:
            db.close()
        print(ui.c(f"Published {out['count']} opt-outs", ui.GREEN)
              + ui.c(f" to {out['folder']} ({out['added']} new, {out['prefix']}-character "
                     "buckets).", ui.GREY))
        print(ui.c("  Host the folder (GitHub Pages works) and add its https URL to "
                   "optout_lists on every install that should honor it.", ui.FAINT))
        return 0
    if args.oo_action == "check":
        bases = args.list or oo.registries()
        if not bases:
            print("[!] no opt-out lists set. Add one: openleads config set optout_lists "
                  "https://example.com/optout/", file=sys.stderr)
            return 2
        where = oo.listed(args.email, bases)
        if where:
            print(ui.c(f"{args.email} is on the opt-out list at {where}.", ui.AMBER)
                  + " OpenLeads won't email them.")
            return 1
        print(f"{args.email} isn't on any of the {len(bases)} lists checked.")
        return 0
    print("usage: openleads optout publish <folder> | check <email>", file=sys.stderr)
    return 2
