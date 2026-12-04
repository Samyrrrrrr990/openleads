"""``openleads customers-of competitor.com``: the customers a company names on its site."""
from __future__ import annotations

import json
import re
import sys

from openleads import ui

HELP = "the customers a company names on its own site: logos, case studies, testimonials"

# "who uses linear.app", "who are intercom.com's customers", "posthog.com's customers"
_NAMED_RE = re.compile(
    r"^(?:please\s+)?(?:(?:find|show|list|get)\s+(?:me\s+)?)?(?:"
    r"(?:who|which companies|what companies)\s+(?:uses?|is using|are using|pays? for)\s+(?P<a>\S+?)"
    r"|(?:who are\s+)?(?P<b>\S+?)['’]s?\s+(?:customers|clients)"
    r"|(?:customers|clients)\s+(?:named|listed|shown)\s+(?:by|on)\s+(?P<c>\S+?)"
    r")[.!?]*$", re.I)


def named_request(text: str) -> str | None:
    """The site, if ``text`` asks who a company names as its customers."""
    from openleads.customers import clean_domain
    from openleads.emails.permute import is_probable_domain
    m = _NAMED_RE.match(" ".join((text or "").split()))
    if not m:
        return None
    site = clean_domain(m.group("a") or m.group("b") or m.group("c") or "")
    return site if is_probable_domain(site) else None


def add_parser(sub) -> None:
    p = sub.add_parser(
        "customers-of", help=HELP,
        description="Read a company's homepage and its customers page for the companies it "
                    "names: logo walls (\"Trusted by ...\"), case studies and testimonials. "
                    "Each comes with where it was found. A website is shown only when the "
                    "case study or logo links to it, or that site's own title says the name. "
                    "Investor, press and integration logos are left out.")
    p.add_argument("site", help="a company's website, e.g. a competitor's")
    p.add_argument("--save", action="store_true",
                   help="save the ones with a website as companies, on the list "
                        "\"Named by <site>\", each with a note saying where it was named")
    p.add_argument("--no-check", action="store_true",
                   help="don't open <name>.com to look for a website by its title")
    p.add_argument("-n", "--limit", type=int, default=40, help="rows to show (default 40)")
    p.add_argument("--json", action="store_true", help="print JSON")
    p.set_defaults(func=cmd_customers_of)


def _cut(text: str, n: int) -> str:
    text = text or ""
    return text if len(text) <= n else text[:n - 1].rstrip() + "\u2026"


def _short(url: str) -> str:
    return re.sub(r"^https?://(?:www\.)?", "", url or "")


def lines(res, limit: int = 0) -> list:
    """The table, one row per named company (pure)."""
    rows = []
    for n in res.names[:limit or None]:
        site = n.domain + ("*" if n.domain_from == "its own site's title" else "") if n.domain \
            else "-"
        where = _short(n.source) if n.found == "case study" else (
            f'under "{_cut(n.context, 44)}"' if n.context else _short(n.source))
        rows.append(f"  {_cut(n.name, 28):<28}  {_cut(site, 24):<24}  "
                    f"{n.found:<11}  {where}")
    return rows


def cmd_customers_of(args) -> int:
    from openleads import named
    from openleads.cache.store import Cache
    from openleads.customers import clean_domain
    domain = clean_domain(args.site)
    out = sys.stderr if args.json else sys.stdout
    if not args.json:
        print(ui.c(f"Reading {domain}...", ui.FAINT), file=out, flush=True)
    cache = Cache()
    try:
        res = named.read(domain, cache=cache, check_titles=not args.no_check)
    finally:
        cache.close()
    saved = None
    if args.save and res.names:
        from openleads.db import DB
        db = DB()
        try:
            saved = named.save(res, db)
        finally:
            db.close()
    if args.json:
        print(json.dumps({**res.to_dict(), "saved": saved}))
        return 0 if res.names else 1
    if res.error:
        print(f"[!] {res.error}. Some sites block automated reads.", file=sys.stderr)
        return 1
    if not res.names:
        print(f"\n  {domain} doesn't name any customers on its homepage"
              + (" or customers page" if len(res.pages) > 1 else "")
              + " that OpenLeads can read (logos drawn without a name can't be read).")
        return 1
    with_site = [n for n in res.names if n.domain]
    print(ui.c(f"\n  ◆ Customers {domain} names on its site", ui.WHITE, ui.BOLD))
    for row in lines(res, max(1, args.limit)):
        print(row)
    if len(res.names) > max(1, args.limit):
        print(ui.c(f"  ... and {len(res.names) - max(1, args.limit)} more (-n to show them, "
                   "--json for all)", ui.FAINT))
    print(f"\n  {len(res.names)} named, {len(with_site)} with a website: linked from the case "
          "study or logo, or (*) that site's own title says the name.")
    if saved:
        print(f"  Saved {saved['saved']} to the company list \"{saved['list']}\" "
              f"({saved['new']} new), each with a note saying where it was named.")
        print(ui.c("\n  Next: openleads web  ·  "
                   f"openleads find \"emails at {with_site[0].domain}\"", ui.FAINT))
    elif with_site:
        print(ui.c(f"\n  Next: openleads customers-of {domain} --save   "
                   f"(saves the {len(with_site)} with a website)", ui.FAINT))
        print(ui.c(f"        openleads find \"emails at {with_site[0].domain}\"", ui.FAINT))
    return 0
