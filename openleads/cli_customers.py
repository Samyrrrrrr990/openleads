"""``openleads customers acme.com``: read your site, say who buys it, find them."""
from __future__ import annotations

import json
import re
import sys
import textwrap

from openleads import ui

HELP = "start from your website: who buys what you sell, and their emails"
LIKE_HELP = "more like your best customer: same kind of business, same place"

# `openleads "find customers for acme.com in Austin"` and `openleads acme.com` land here.
_ASK_RE = re.compile(
    r"^(?:please\s+)?(?:find|get|show|who are|who('s| is| would)?)?\s*(?:me\s+)?(?:my\s+|the\s+)?"
    r"(?:\d+\s+)?(?:customers|clients|buyers|leads|prospects)\s+(?:for|of|from)\s+"
    r"(?P<site>\S+?)(?:\s+in\s+(?P<place>.+?))?[.!?]*$", re.I)
_WHO_RE = re.compile(r"^who (?:would|will|might|should|could) (?:buy|use|pay for)\s+(?:from\s+)?"
                     r"(?P<site>\S+?)(?:\s+in\s+(?P<place>.+?))?[.!?]*$", re.I)
# "find more like acme.com", "companies like acme.com in Dallas", "lookalikes of acme.com"
_LIKE_RE = re.compile(
    r"^(?:please\s+)?(?:find|get|show)?\s*(?:me\s+)?(?:\d+\s+)?(?:more\s+)?"
    r"(?:customers|clients|companies|businesses|leads|prospects|ones|places)?\s*"
    r"(?:like|similar to|lookalikes?(?:\s+(?:of|for|to))?)\s+"
    r"(?P<site>\S+?)(?:\s+in\s+(?P<place>.+?))?[.!?]*$", re.I)
_SITE_RE = re.compile(r"^(?:https?://)?(?:www\.)?[a-z0-9-]+(?:\.[a-z0-9-]+)*\.[a-z]{2,}/?\S*$", re.I)


def from_request(text: str) -> tuple | None:
    """``(site, place)`` if ``text`` asks for a site's customers (or is only a site)."""
    from openleads.customers import clean_domain
    from openleads.emails.permute import is_probable_domain
    text = " ".join((text or "").split())
    m = _ASK_RE.match(text) or _WHO_RE.match(text)
    if m:
        site = clean_domain(m.group("site"))
        return (site, (m.group("place") or "").strip()) if is_probable_domain(site) else None
    if _SITE_RE.match(text):
        site = clean_domain(text)
        return (site, "") if is_probable_domain(site) else None
    return None


def like_request(text: str) -> tuple | None:
    """``(site, place)`` if ``text`` asks for more businesses like one site."""
    from openleads.customers import clean_domain
    from openleads.emails.permute import is_probable_domain
    m = _LIKE_RE.match(" ".join((text or "").split()))
    if not m:
        return None
    site = clean_domain(m.group("site"))
    return (site, (m.group("place") or "").strip()) if is_probable_domain(site) else None


def add_parser(sub) -> None:
    p = sub.add_parser(
        "customers", help=HELP,
        description="Read your website, name up to three kinds of buyer (each with the words "
                    "on your site that point to it), then find them and save them to the list "
                    "\"Customers for <your site>\". With a model connected (openleads setup ai) "
                    "the model reads the site; a buyer whose quote isn't on the page is dropped. "
                    "Nothing is ever sent from here.")
    p.add_argument("site", help="your website, e.g. acme.com")
    p.add_argument("--in", dest="place", default="",
                   help="where to look for local businesses, e.g. \"Austin\" (default: the "
                        "address on your site)")
    p.add_argument("-n", "--count", type=int, default=10,
                   help="people per kind of buyer (default 10)")
    p.add_argument("-y", "--yes", action="store_true", help="run without asking")
    p.add_argument("--plan", action="store_true", help="only show who it would look for")
    p.add_argument("--write", action="store_true",
                   help="also write a first email to each, for your approval (never sent here)")
    p.add_argument("--all-tiers", action="store_true",
                   help="keep risky emails too (default: deliverable only)")
    p.add_argument("--no-model", action="store_true", help="use the built-in rules only")
    p.add_argument("--budget", type=int, default=60, help="seconds per search (default 60)")
    p.add_argument("-o", "--out", default="", help="also write the leads to a CSV or JSON file")
    p.add_argument("--json", action="store_true", help="print JSON")
    p.set_defaults(func=cmd_customers)

    p = sub.add_parser(
        "lookalike", help=LIKE_HELP,
        description="Read one of your best customers' websites, say what kind of business "
                    "it is (with the words on its site that say so) and where, then find "
                    "more like it and save them to the list \"Like <their site>\". Nothing "
                    "is ever sent from here.")
    p.add_argument("site", help="a customer's website, e.g. northwind-dental.com")
    p.add_argument("--in", dest="place", default="",
                   help="where to look (default: the city on their site)")
    p.add_argument("-n", "--count", type=int, default=10, help="how many to find (default 10)")
    p.add_argument("-y", "--yes", action="store_true", help="run without asking")
    p.add_argument("--plan", action="store_true", help="only show what it would look for")
    p.add_argument("--write", action="store_true",
                   help="also write a first email to each about what you offer (your "
                        "pitch from openleads setup), for your approval")
    p.add_argument("--all-tiers", action="store_true",
                   help="keep risky emails too (default: deliverable only)")
    p.add_argument("--budget", type=int, default=60, help="seconds for the search (default 60)")
    p.add_argument("-o", "--out", default="", help="also write the leads to a CSV or JSON file")
    p.add_argument("--json", action="store_true", help="print JSON")
    p.set_defaults(func=cmd_lookalike, no_model=True)


def _interactive() -> bool:
    try:
        return sys.stdin.isatty() and sys.stdout.isatty()
    except (AttributeError, ValueError):
        return False


def _ask(prompt: str) -> str:
    try:
        return input(prompt).strip()
    except (EOFError, KeyboardInterrupt):
        print()
        return ""


def plan_lines(plan, count: int, verified: bool, write: bool) -> list:
    """The numbered steps, in the same voice as `openleads "..."`."""
    from openleads.customers import plan_list
    steps = []
    for a in plan.runnable():
        steps.append(f"Find      {count} {a.search}" + (", deliverable emails only" if verified
                                                         else ""))
    if steps:
        steps.append(f"Save      them to the list \"{plan_list(plan)}\"")
        if write:
            steps.append("Write     a first email to each, for your approval (nothing sends)")
            if plan.pitch:
                said = textwrap.wrap(f"saying: \u201c{plan.pitch}\u201d", 64)
                steps[-1] += "".join("\n" + " " * 15 + line for line in said)
    return steps


def _show(plan, args, out=None) -> None:
    out = out or sys.stdout
    head = [ui.c(plan.name or plan.domain, ui.WHITE, ui.BOLD)]
    head += [ui.c(line, ui.GREY) for line in textwrap.wrap(plan.product or "", 66)[:4]]
    print(ui.box(head, title=f"✦ {plan.domain}", width=72), file=out)
    by = "" if plan.by == "rules" else ui.c(f"  (read by {plan.by})", ui.FAINT)
    if plan.audiences:
        label = "What it is" if plan.kind == "lookalike" else "Who buys it"
        print(ui.c(label, ui.BOLD) + by, file=out)
        for i, a in enumerate(plan.audiences, 1):
            where = " (needs a place)" if a.needs_place else ""
            print(f"  {i}. {a.who}{where}", file=out)
            for line in textwrap.wrap(f"“{a.quote}”", 66):
                print(ui.c(f"     {line}", ui.FAINT), file=out)
    for note in plan.notes:
        print(ui.c(f"  · {note}", ui.FAINT), file=out)
    steps = plan_lines(plan, args.count, not args.all_tiers, args.write)
    if steps:
        print(ui.c("\nPlan", ui.BOLD), file=out)
        for i, step in enumerate(steps, 1):
            print(f"  {i}. {step}", file=out)


def cmd_customers(args) -> int:
    from openleads import customers
    return _cmd(args, lambda domain, cache: customers.plan(
        domain, place=args.place, use_model=not args.no_model, cache=cache))


def cmd_lookalike(args) -> int:
    from openleads import customers
    return _cmd(args, lambda domain, cache: customers.lookalike(
        domain, place=args.place, cache=cache))


def _cmd(args, make_plan) -> int:
    from openleads import customers
    from openleads.cache.store import Cache
    args.count = max(1, min(int(args.count or 10), 100))
    out = sys.stderr if args.json else sys.stdout
    domain = customers.clean_domain(args.site)
    if not args.json:
        print(ui.c(f"Reading {domain}...", ui.FAINT), file=out, flush=True)
    cache = Cache()
    try:
        plan = make_plan(domain, cache)
        if plan.error:
            msg = (f"{plan.error}. Some sites block automated reads. Describe the business "
                   "instead, e.g.: openleads find \"dentists in Austin\"")
            if args.json:
                print(json.dumps({"plan": plan.to_dict(), "result": None, "error": msg}))
            else:
                print(f"[!] {msg}", file=sys.stderr)
            return 1
        if not args.json:
            _show(plan, args)
        if (any(a.needs_place for a in plan.audiences) and not args.json and not args.plan
                and _interactive()):
            place = _ask("\nWhich city or country should I start in? (Enter to skip) ")
            if place:
                customers.set_place(plan, place)
                print(ui.c("\nPlan", ui.BOLD))
                for i, step in enumerate(plan_lines(plan, args.count, not args.all_tiers,
                                                    args.write), 1):
                    print(f"  {i}. {step}")
        if not plan.runnable():
            if args.json:
                print(json.dumps({"plan": plan.to_dict(), "result": None}, default=str))
            return 0 if plan.audiences else 1
        if args.plan:
            if args.json:
                print(json.dumps({"plan": plan.to_dict(), "result": None}, default=str))
            return 0
        if not args.yes:
            if not _interactive():
                if args.json:
                    print(json.dumps({"plan": plan.to_dict(), "result": None,
                                      "reason": "add --yes to run it"}, default=str))
                else:
                    print("\nAdd --yes to run it.")
                return 0
            reply = _ask("\nFind them? [Y/n] ").lower()
            if reply not in ("", "y", "yes"):
                return 0
        return _run(plan, args, cache, out)
    finally:
        cache.close()


def _run(plan, args, cache, out) -> int:
    from openleads import cli_known, customers, nudge, writers
    from openleads.db import DB
    db = DB()
    shown = {"n": 0, "who": ""}

    def progress(kind, payload):
        if args.json:
            return
        if kind == "audience":
            shown["n"], shown["who"] = 0, payload.who
            print(ui.c(f"\n  ◆ {payload.search}", ui.WHITE, ui.BOLD), file=out, flush=True)
        elif kind == "lead":
            shown["n"] += 1
            print(ui.lead_line(payload, shown["n"], args.count), file=out, flush=True)

    try:
        res = customers.find(plan, args.count, verified_only=not args.all_tiers,
                             budget=max(10, min(int(args.budget or 60), 600)), cache=cache,
                             db=db, on_progress=progress)
        drafted = customers.draft(plan, db, limit=len(res["leads"])) \
            if args.write and res["leads"] else None
    finally:
        db.close()
    leads = res["leads"]
    if args.out and leads:
        fmt = "json" if args.out.endswith(".json") else (
            "ndjson" if args.out.endswith((".jsonl", ".ndjson")) else "csv")
        writers.write(leads, fmt=fmt, path=args.out)
    if args.json:
        print(json.dumps({"plan": plan.to_dict(), "result": {
            "count": len(leads), "by_audience": res["by_audience"], "saved": res["saved"],
            "drafted": drafted, "leads": [ld.to_dict() for ld in leads]}}, default=str))
        return 0 if leads else 1
    print(file=out)
    if not leads:
        print("[!] No leads this time. Try --all-tiers, a bigger --budget, or another --in.",
              file=sys.stderr)
        return 1
    print(ui.summary_line(leads), file=out)
    parts = [f"{n} {who}" for who, n in res["by_audience"].items()]
    saved = res["saved"] or {}
    print(f"  Found {', '.join(parts)}. Saved to the list \"{saved.get('list', '')}\""
          + (f" ({saved.get('new', 0)} new)." if saved else "."), file=out)
    if args.out:
        print(ui.c(f"  ↳ wrote {len(leads)} leads → {args.out}", ui.GREY), file=out)
    if drafted:
        print(f"  {drafted['message']}", file=out)
    name = customers.plan_list(plan)
    cli_known.after_search(leads, out=out)
    print(ui.c(f"\n  Next: openleads people --list \"{name}\"  ·  openleads web", ui.FAINT),
          file=out)
    nudge.star_once(len(leads), out)
    return 0
