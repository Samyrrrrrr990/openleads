"""
``openleads signals``: what changed, with the evidence for each.

    openleads signals                              recent signals, newest first
    openleads signals stack                        re-check your companies' websites
    openleads signals openings "gyms in Austin"    places new on the map this week
    openleads signals hiring                       new postings on your companies' job boards
    openleads signals news                         your companies on Hacker News
    openleads signals digest --send                post new signals to Slack or Discord
"""
from __future__ import annotations

import json
import sys

from openleads import signals, ui
from openleads.db import DB


def add_parser(sub) -> None:
    sg = sub.add_parser("signals", help="who just changed: hiring, launches, new sites and repos, with evidence",
                        description="Signals are public, checkable change events: a company "
                                    "in your workspace started hiring, launched on Hacker News, "
                                    "set up a new site, published a repo or changed the tools "
                                    "on its website, or a business was newly added to the map. "
                                    "Each one carries the page or record it came from.")
    sg.add_argument("--json", action="store_true", help="print JSON")
    sg.add_argument("--limit", type=int, default=20, help="how many to show (default 20)")
    acts = sg.add_subparsers(dest="sg_action", metavar="<stack|openings|hiring|new-sites|repos|news|changelog|digest|draft>")
    st = acts.add_parser("stack", help="re-check your companies' websites for tool changes",
                         description="Fetch each company's homepage in your workspace and "
                                     "compare the tools on it with last time. The first "
                                     "check only records what's there.")
    st.add_argument("domains", nargs="*", help="only these domains (default: every company)")
    op = acts.add_parser("openings", help="places newly added to the map in a city",
                         description="Places of a kind added to OpenStreetMap recently, "
                                     "e.g. \"dentists in Austin\". New on the map often means "
                                     "just opened; the link shows the place's history.")
    op.add_argument("search", help='a kind of place and a place, e.g. "gyms in Austin"')
    op.add_argument("--days", type=int, default=7, help="how far back (default 7)")
    hi = acts.add_parser("hiring", help="new postings on your companies' public job boards",
                         description="Find each company's job board (Greenhouse, Lever, Ashby or "
                                     "Workable) from links on its own site and compare its "
                                     "postings with last time. The first look only records "
                                     "what's there.")
    hi.add_argument("domains", nargs="*", help="only these domains (default: every company)")
    ns = acts.add_parser("new-sites", help="new sites on your companies' own domains",
                         description="Look up each company's domain in the public certificate "
                                     "logs (Cert Spotter, free, about ten lookups an hour) for "
                                     "names set up since last time, like careers.acme.com. The "
                                     "first look only records what's there.")
    ns.add_argument("domains", nargs="*",
                    help="only these domains (default: the companies due a look)")
    rp = acts.add_parser("repos", help="new public repos at your companies' GitHub orgs",
                         description="Find the GitHub organization each company's homepage "
                                     "links to and list repos it published since last time. "
                                     "The first look only records what's there.")
    rp.add_argument("domains", nargs="*",
                    help="only these domains (default: the companies due a look)")
    nw = acts.add_parser("news", help="your companies' launches and front-page stories on Hacker News",
                         description="Ask Hacker News' public search for stories from the last "
                                     "two weeks that link to each company's own site: Launch "
                                     "HN and Show HN posts, and stories that reached the front "
                                     "page. A story that only mentions a company's name never "
                                     "counts.")
    nw.add_argument("domains", nargs="*",
                    help="only these domains (default: the companies due a look)")
    ch = acts.add_parser("changelog", help="new entries on your companies' changelog or release-notes pages",
                         description="Find the changelog or release-notes page each company's "
                                     "homepage links to and check its RSS/Atom feed or dated "
                                     "headings for new entries. The first look only records "
                                     "what's there.")
    ch.add_argument("domains", nargs="*",
                    help="only these domains (default: the companies due a look)")
    cu = acts.add_parser("customers", help="new customers named by the sites you watch",
                         description="Re-read the sites you watch (openleads customers-of "
                                     "<site> --watch) and add a signal for each customer one "
                                     "names that it didn't before: a logo, case study or "
                                     "testimonial, with the page as evidence.")
    cu.add_argument("sites", nargs="*", help="only these sites (default: the ones due a look)")
    dg = acts.add_parser("digest", help="post new signals to Slack, Discord, Teams or ntfy",
                         description="Show the digest of signals that came in since the last "
                                     "one, or post it with --send to notify_webhook. Scheduled "
                                     "runs post one each morning on their own.")
    dg.add_argument("--send", action="store_true", help="post it now")
    dg.add_argument("--to", default="", metavar="URL",
                    help="post to this webhook instead of notify_webhook")
    dr = acts.add_parser("draft", help="email the people saved at a signal's company",
                         description="Write emails to the people you've saved at the company "
                                     "behind a signal, each opening with what changed, and "
                                     "queue them for your approval in openleads today. "
                                     "Nothing is sent.")
    dr.add_argument("id", type=int, help="the signal's number, from openleads signals")
    dr.add_argument("--max", type=int, default=3, dest="max_emails",
                    help="at most this many emails (default 3)")
    sg.set_defaults(func=cmd_signals, sg_action=None)


def cmd_signals(args) -> int:
    db = DB()
    try:
        if args.sg_action == "stack":
            return _stack(db, args.domains)
        if args.sg_action == "openings":
            return _openings(db, args.search, args.days)
        if args.sg_action == "hiring":
            return _hiring(db, args.domains)
        if args.sg_action == "new-sites":
            return _new_sites(db, args.domains)
        if args.sg_action == "repos":
            return _repos(db, args.domains)
        if args.sg_action == "news":
            return _news(db, args.domains)
        if args.sg_action == "changelog":
            return _changelog(db, args.domains)
        if args.sg_action == "customers":
            return _customers(db, args.sites)
        if args.sg_action == "digest":
            return _digest(db, args.send, args.to)
        if args.sg_action == "draft":
            return _draft(db, args.id, args.max_emails)
        return _list(db, args.limit, args.json)
    finally:
        db.close()


def _list(db, limit: int, as_json: bool) -> int:
    rows = signals.recent(db, limit=limit)
    if as_json:
        print(json.dumps({"signals": rows, "unseen": signals.unseen(db)}, indent=2))
        return 0
    if not rows:
        print("No signals yet. Try: openleads signals openings \"gyms in Austin\", or "
              "openleads signals stack")
        return 0
    for r in rows:
        mark = ui.c("●", ui.GREEN) if not r["seen"] else ui.c("·", ui.FAINT)
        print(f"{mark} {ui.c(r['label'], ui.GREY):<24} {r['title']}" + ui.c(f"  #{r['id']}", ui.FAINT))
        print(ui.c(f"    {r['evidence']}", ui.FAINT))
    signals.mark_seen(db)
    print(ui.c("\nEmail the people at one: openleads signals draft <#>", ui.GREY))
    return 0


def _new_sites(db, domains) -> int:
    from openleads.signals import certs
    if not db.scalar("SELECT COUNT(*) FROM accounts WHERE domain != ''"):
        print("No companies in your workspace yet. Find some first: openleads find ...")
        return 0
    out = certs.check(db, domains=domains or None)
    if not (out["checked"] or out["limited"] or out["unreachable"]):
        print(ui.c("Every company was looked at in the last week. Name one to look again: "
                   "openleads signals new-sites acme.com", ui.GREY))
        return 0
    parts = [f"{out['baseline']} looked at for the first time"] if out["baseline"] else []
    if out["unreachable"]:
        parts.append(f"{out['unreachable']} didn't answer")
    if out["limited"] or out["waiting"]:
        parts.append("the free lookup limit was reached, so the rest wait for the next run")
    n = out["signals"]
    print(ui.c(f"Checked {out['checked']} {'company' if out['checked'] == 1 else 'companies'}",
               ui.GREEN)
          + ui.c((": " + ", ".join(parts) if parts else "")
                 + f"; {n} set up new {'site' if n == 1 else 'sites'}.", ui.GREY))
    for r in signals.recent(db, limit=n, kind="launch") if n else []:
        print(f"  {r['name']:<28} {r['title']}")
        print(ui.c(f"    {r['evidence']}", ui.FAINT))
    return 0


def _customers(db, sites) -> int:
    from openleads.signals import rivals
    if not rivals.watched(db):
        print("You aren't watching any sites yet. Start with: "
              "openleads customers-of competitor.com --watch")
        return 0
    out = rivals.check(db, sites=sites or None)
    if not (out["checked"] or out["unreachable"]):
        print(ui.c("Every watched site was read in the last day. Name one to look again: "
                   f"openleads signals customers {rivals.watched(db)[0]}", ui.GREY))
        return 0
    parts = [f"{out['unreachable']} didn't answer"] if out["unreachable"] else []
    if out["rebaselined"]:
        parts.append(f"{out['rebaselined']} showed many new names at once (a redesign?), taken "
                     "as the new starting point")
    n = out["signals"]
    print(ui.c(f"Read {out['checked']} watched {'site' if out['checked'] == 1 else 'sites'}",
               ui.GREEN)
          + ui.c((": " + ", ".join(parts) if parts else "")
                 + f"; {n} new {'customer' if n == 1 else 'customers'} named.", ui.GREY))
    for r in signals.recent(db, limit=n, kind="customer") if n else []:
        print(f"  {r['title']}")
        print(ui.c(f"    {r['evidence']}", ui.FAINT))
    return 0


def _repos(db, domains) -> int:
    from openleads.signals import building
    if not db.scalar("SELECT COUNT(*) FROM accounts WHERE domain != ''"):
        print("No companies in your workspace yet. Find some first: openleads find ...")
        return 0
    out = building.check(db, domains=domains or None)
    if not (out["checked"] or out["no_org"] or out["limited"] or out["unreachable"]):
        print(ui.c("Every company was looked at in the last week. Name one to look again: "
                   "openleads signals repos acme.com", ui.GREY))
        return 0
    parts = [f"{out['baseline']} looked at for the first time"] if out["baseline"] else []
    if out["no_org"]:
        parts.append(f"{out['no_org']} link no GitHub organization from their homepage")
    if out["unreachable"]:
        parts.append(f"{out['unreachable']} didn't answer")
    if out["limited"]:
        parts.append("GitHub's hourly limit was reached, so the rest wait for the next run "
                     "(a github_token raises it)")
    n = out["signals"]
    print(ui.c(f"Checked {out['checked']} {'company' if out['checked'] == 1 else 'companies'}",
               ui.GREEN)
          + ui.c((": " + ", ".join(parts) if parts else "")
                 + f"; {n} published new repos.", ui.GREY))
    for r in signals.recent(db, limit=n, kind="building") if n else []:
        print(f"  {r['name']:<28} {r['title']}")
        print(ui.c(f"    {r['evidence']}", ui.FAINT))
    return 0


def _news(db, domains) -> int:
    from openleads.signals import news
    if not db.scalar("SELECT COUNT(*) FROM accounts WHERE domain != ''"):
        print("No companies in your workspace yet. Find some first: openleads find ...")
        return 0
    out = news.check(db, domains=domains or None)
    if not (out["checked"] or out["unreachable"]):
        print(ui.c("Every company was looked at in the last day. Name one to look again: "
                   "openleads signals news acme.com", ui.GREY))
        return 0
    n = out["signals"]
    extra = f"; {out['unreachable']} lookups didn't answer" if out["unreachable"] else ""
    print(ui.c(f"Checked {out['checked']} {'company' if out['checked'] == 1 else 'companies'}",
               ui.GREEN)
          + ui.c(f" on Hacker News{extra}; {n} {'was' if n == 1 else 'were'} "
                 "on it in the last two weeks.", ui.GREY))
    for r in signals.recent(db, limit=n, kind="news") if n else []:
        print(f"  {r['name']:<28} {r['title']}")
        print(ui.c(f"    {r['evidence']}", ui.FAINT))
    return 0


def _changelog(db, domains) -> int:
    from openleads.signals import shipping
    if not db.scalar("SELECT COUNT(*) FROM accounts WHERE domain != ''"):
        print("No companies in your workspace yet. Find some first: openleads find ...")
        return 0
    out = shipping.check(db, domains=domains or None)
    if not (out["checked"] or out["no_changelog"] or out["unreachable"]):
        print(ui.c("Every company was looked at in the last week. Name one to look again: "
                   "openleads signals changelog acme.com", ui.GREY))
        return 0
    parts = [f"{out['baseline']} looked at for the first time"] if out["baseline"] else []
    if out["no_changelog"]:
        parts.append(f"{out['no_changelog']} link no changelog from their homepage")
    if out["unreachable"]:
        parts.append(f"{out['unreachable']} didn't answer")
    n = out["signals"]
    print(ui.c(f"Checked {out['checked']} {'company' if out['checked'] == 1 else 'companies'}",
               ui.GREEN)
          + ui.c((": " + ", ".join(parts) if parts else "")
                 + f"; {n} shipped new {'update' if n == 1 else 'updates'}.", ui.GREY))
    for r in signals.recent(db, limit=n, kind="shipping") if n else []:
        print(f"  {r['name']:<28} {r['title']}")
        print(ui.c(f"    {r['evidence']}", ui.FAINT))
    return 0


def _digest(db, send: bool, to: str) -> int:
    from openleads import settings
    from openleads.signals import digest
    if send or to:
        out = digest.send(db, url=to)
        print(ui.c(out["message"], ui.GREEN if out["sent"] else ui.GREY))
        return 0 if out["sent"] or not out["count"] else 1
    rows = digest.pending(db)
    if not rows:
        print(ui.c("Nothing new since the last digest.", ui.GREY))
        return 0
    msg = digest.compose(rows)
    print(ui.c(msg["title"], ui.GREEN))
    print(msg["text"])
    url = settings.get("notify_webhook") or ""
    where = {"slack": "Slack", "discord": "Discord", "ntfy": "ntfy"}.get(digest.flavor(url), "")
    hint = (f"Post it now with --send (to your {where + ' ' if where else ''}webhook)." if url else
            "Set a webhook to get this each morning: "
            "openleads config set notify_webhook <Slack or Discord webhook URL>")
    print(ui.c(hint, ui.FAINT))
    return 0


def _draft(db, signal_id: int, limit: int) -> int:
    from openleads.signals import act
    try:
        out = act.draft(db, signal_id, limit=limit)
    except ValueError as e:
        print(f"[!] {e}", file=sys.stderr)
        return 1
    print(ui.c(out["message"], ui.GREEN if out["queued"] else ui.GREY))
    for d in out["queued"]:
        print(f"  {d['name']:<28} {d['email']}")
    if out["queued"]:
        print(ui.c("Read and approve them: openleads today", ui.GREY))
    return 0


def _stack(db, domains) -> int:
    from openleads.signals import stack
    out = stack.check(db, domains=domains or None)
    if not out["checked"]:
        print("No companies in your workspace yet. Find some first: openleads find ...")
        return 0
    print(ui.c(f"Checked {out['checked']} websites", ui.GREEN)
          + ui.c(f": {out['signals']} changed"
                 + (f", {out['unreachable']} didn't answer" if out["unreachable"] else "")
                 + ".", ui.GREY))
    for r in signals.recent(db, limit=out["signals"], kind="stack") if out["signals"] else []:
        print(f"  {r['name']:<28} {r['title']}")
    return 0


def _openings(db, search: str, days: int) -> int:
    from openleads.signals import openings
    try:
        out = openings.check(db, search, days=days)
    except (ValueError, OSError) as e:
        print(f"[!] {e}", file=sys.stderr)
        return 1
    n = out["new"]
    print(ui.c(f"{n} {'place' if n == 1 else 'places'} new on the map", ui.GREEN)
          + ui.c(f" ({out['category']} in {out['place']}, since {out['since']})"
                 + (f" ({out['found'] - out['new']} you'd already seen)"
                    if out["found"] > out["new"] else "") + ".", ui.GREY))
    for p in out["places"]:
        print(f"  {p['name']}" + ui.c(f"  {p['address'] or p['category']}", ui.GREY))
        print(ui.c(f"    added {p['added']} · {p['evidence']}", ui.FAINT))
        if p["domain"]:
            print(ui.c(f"    people: openleads find -s domains {p['domain']}", ui.FAINT))
    return 0


def _hiring(db, domains) -> int:
    from openleads.signals import hiring
    out = hiring.check(db, domains=domains or None)
    if not out["checked"]:
        print("No companies in your workspace yet. Find some first: openleads find ...")
        return 0
    has = out["with_board"]
    print(ui.c(f"Checked {out['checked']} companies", ui.GREEN)
          + ui.c(f": {has} {'has' if has == 1 else 'have'} a public job board"
                 + (f", {out['unreachable']} didn't answer" if out["unreachable"] else "")
                 + (f", {out['hn']} posted in Hacker News' Who is hiring" if out.get("hn") else "")
                 + f", {out['signals']} new {'signal' if out['signals'] == 1 else 'signals'}.",
                 ui.GREY))
    for r in signals.recent(db, limit=out["signals"], kind="hiring") if out["signals"] else []:
        print(f"  {r['name']:<28} {r['title']}")
        print(ui.c(f"    {r['evidence']}", ui.FAINT))
    if not has:
        print(ui.c("  Boards are found from links on each company's site (Greenhouse, Lever, "
                   "Ashby, Workable); none linked one.", ui.GREY))
    return 0
