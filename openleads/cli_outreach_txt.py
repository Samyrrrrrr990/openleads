"""
``openleads outreach-txt``: read a company's outreach.txt, or write your own.

    openleads outreach-txt check stripe.com          what it says, in plain English
    openleads outreach-txt check --file outreach.txt  validate a file before you publish it
    openleads outreach-txt new                        answer a few questions, get a file

The format is in ``docs/outreach-txt.md``.
"""
from __future__ import annotations

import json
import sys
import time

from openleads import ui
from openleads.outreach import outreach_txt as ot


def add_parser(sub) -> None:
    p = sub.add_parser("outreach-txt",
                       help="check a company's outreach.txt, or write one for yours")
    acts = p.add_subparsers(dest="ot_action", metavar="<check|new>")
    ck = acts.add_parser("check", help="fetch a domain's outreach.txt and explain it",
                         description="Fetch a domain's outreach.txt (or read a local file) "
                                     "and say what OpenLeads will do with it.")
    ck.add_argument("domain", nargs="?", default="", help="company domain, e.g. acme.com")
    ck.add_argument("--domain", dest="domain_opt", default="",
                    help="the domain a --file is for (same as the first argument)")
    ck.add_argument("--file", default="", help="check a local file instead of fetching one")
    ck.add_argument("--json", action="store_true", help="print JSON")
    ck.add_argument("--cached", action="store_true",
                    help="use a cached reading if there is one (default: fetch fresh)")
    nw = acts.add_parser("new", help="write an outreach.txt for your company",
                         description="Write an outreach.txt. With no options it asks; with "
                                     "options it just prints the file.")
    nw.add_argument("--domain", default="", help="your domain, for the header comment")
    nw.add_argument("--policy", choices=list(ot.POLICIES), help="how you feel about cold email")
    nw.add_argument("--contact", action="append", default=[],
                    help="an address or https page for cold outreach (repeatable)")
    nw.add_argument("--wanted", default="", help="what you're looking for, comma-separated")
    nw.add_argument("--unwanted", default="", help="what not to pitch you, comma-separated")
    nw.add_argument("--frequency", default="", help="most emails per sender, e.g. 1/quarter")
    nw.add_argument("--expires", default="", help="date to stop trusting it (default: a year)")
    nw.add_argument("-o", "--output", default="", help="write to this file instead of stdout")
    p.set_defaults(func=cmd_outreach_txt, ot_action=None)


def cmd_outreach_txt(args) -> int:
    if args.ot_action == "check":
        return _check(args)
    if args.ot_action == "new":
        return _new(args)
    print("usage: openleads outreach-txt check <domain> | new\n\n"
          "  check stripe.com          what a company's outreach.txt says\n"
          "  check --file outreach.txt validate yours before publishing\n"
          "  new                       write one for your company", file=sys.stderr)
    return 2


def _domain(text: str) -> str:
    d = (text or "").strip().lower()
    for prefix in ("https://", "http://"):
        if d.startswith(prefix):
            d = d[len(prefix):]
    return d.split("/", 1)[0].split("@")[-1].rstrip(".")


def _check(args) -> int:
    args.domain = args.domain or getattr(args, "domain_opt", "")
    if args.file:
        try:
            with open(args.file, encoding="utf-8") as fh:
                text = fh.read(ot.MAX_BYTES + 1)
        except OSError as e:
            print(f"[!] can't read {args.file}: {e.strerror or e}", file=sys.stderr)
            return 1
        f = ot.parse(text, domain=_domain(args.domain))
        if f is None:
            print(f"[!] {args.file} isn't an outreach.txt: no Policy, Contact, Wanted, "
                  "Unwanted, Frequency, Agent, Expires or Canonical line, or it's HTML or "
                  "over 32 KiB.", file=sys.stderr)
            return 1
        import os
        return _report(f, args, source=os.path.basename(args.file))
    domain = _domain(args.domain)
    if not domain:
        print("[!] give a domain (openleads outreach-txt check acme.com) or --file PATH",
              file=sys.stderr)
        return 2
    from openleads.cache.store import Cache
    cache = Cache()
    try:
        try:
            f = ot.lookup(domain, cache=cache, refresh=not args.cached, strict=True)
        except ot.Unreachable as e:
            if args.json:
                print(json.dumps({"domain": domain, "found": False, "error": str(e)}, indent=2))
            else:
                print(f"[!] couldn't reach {domain}: {e}. OpenLeads sends as if there's no "
                      "file and checks again next time.", file=sys.stderr)
            return 1
    finally:
        cache.close()
    if f is None:
        if args.json:
            print(json.dumps({"domain": domain, "found": False}, indent=2))
        else:
            print(f"{domain} has no outreach.txt (checked {ot.PATHS[0]} and {ot.PATHS[1]}).")
            print(ui.c("  Cold email follows your own settings. To publish one for your company: "
                       "openleads outreach-txt new", ui.FAINT))
        return 0
    return _report(f, args, source=f.url)


def _report(f, args, source: str) -> int:
    now = time.time()
    if args.json:
        print(json.dumps({**f.to_dict(now), "found": True, "explain": ot.explain(f, now)},
                         indent=2))
        return 1 if f.errors else 0
    tone = {"no-cold-email": ui.RED, "ask-first": ui.AMBER}.get(f.effective_policy, ui.GREEN)
    label = source if len(source) <= 66 else source[:65] + "…"
    print(ui.box([ui.c(f"Policy: {f.effective_policy}", tone, ui.BOLD),
                  ui.c(label, ui.GREY)], title=f"✦ outreach.txt{' · ' + f.domain if f.domain else ''}",
                 width=72))
    for line in ot.explain(f, now):
        print(f"  {line}")
    for e in f.errors:
        print(ui.c(f"  error   {e}", ui.RED))
    for w in f.warnings:
        print(ui.c(f"  warning {w}", ui.AMBER))
    if not f.errors and not f.warnings:
        print(ui.c("  No problems found.", ui.GREEN))
    return 1 if f.errors else 0


def _ask(prompt: str, default: str = "") -> str:
    try:
        got = input(f"{prompt}{f' [{default}]' if default else ''}: ").strip()
    except EOFError:
        got = ""
    return got or default


def _new(args) -> int:
    fields = {"domain": _domain(args.domain), "policy": args.policy or "",
              "contacts": list(args.contact), "wanted": args.wanted,
              "unwanted": args.unwanted, "frequency": args.frequency, "expires": args.expires}
    given = any([args.policy, args.contact, args.wanted, args.unwanted, args.frequency])
    if not given and sys.stdin.isatty():
        print(ui.c("Write an outreach.txt. Press Enter to skip a question.\n", ui.GREY))
        fields["domain"] = _domain(_ask("Your domain (e.g. acme.com)"))
        while True:
            pol = _ask("Cold email: open, ask-first or no-cold-email", "open").lower()
            if pol in ot.POLICIES:
                fields["policy"] = pol
                break
            print("  Type open, ask-first or no-cold-email.")
        if fields["policy"] != "no-cold-email":
            c = _ask("Where should cold email go? An address or an https page")
            fields["contacts"] = [c] if c else []
            fields["wanted"] = _ask("What are you looking for? (comma-separated)")
        fields["unwanted"] = _ask("What should nobody pitch you? (comma-separated)")
        if fields["policy"] != "no-cold-email":
            fields["frequency"] = _ask("Most emails per sender (e.g. 1/quarter)")
    try:
        text = ot.render(fields)
    except ValueError as e:
        print(f"[!] {e}", file=sys.stderr)
        return 2
    if args.output:
        with open(args.output, "w", encoding="utf-8") as fh:
            fh.write(text)
        where = (f"https://{fields['domain']}/.well-known/outreach.txt" if fields["domain"]
                 else "/.well-known/outreach.txt on your site")
        print(f"Wrote {args.output}. Publish it at {where}.", file=sys.stderr)
    else:
        sys.stdout.write(text)
    return 0
