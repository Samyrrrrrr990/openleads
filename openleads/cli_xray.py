"""``openleads xray acme.com`` and ``openleads uses linear``: software, from public DNS."""
from __future__ import annotations

import csv
import json
import re
import sys
import textwrap
from collections import Counter

from openleads import ui

HELP = "the software a company uses, from its public DNS, in about a second"
USES = "companies whose DNS names a product: who uses Linear, HubSpot, Anthropic..."

_XRAY_RE = re.compile(
    r"^(?:please\s+)?(?:(?:what|which)\s+(?:software|tools?|saas|apps?|stack|products?)\s+(?:does|do|is|are)\s+"
    r"(?P<a>\S+?)\s+(?:use|using|run|running|on)|x-?ray\s+(?P<b>\S+?)|what does\s+(?P<c>\S+?)\s+(?:use|run on))[.!?]*$", re.I)


def xray_request(text: str) -> str | None:
    """The site, if ``text`` asks what software a company uses."""
    from openleads.customers import clean_domain
    from openleads.emails.permute import is_probable_domain
    m = _XRAY_RE.match(" ".join((text or "").split()))
    site = clean_domain(m.group("a") or m.group("b") or m.group("c") or "") if m else ""
    return site if site and is_probable_domain(site) else None


def add_parser(sub) -> None:
    p = sub.add_parser(
        "xray", help=HELP,
        description="Ask a public resolver for a company's DNS records and list the products they "
                    "name: verification records, mail settings, and where help., status. and "
                    "docs. point. A record means someone there set the product up; it can outlive "
                    "the contract. Give several domains to compare them.")
    p.add_argument("domains", nargs="+", metavar="domain", help="one or more companies, e.g. openai.com")
    p.add_argument("--evidence", action="store_true", help="show the record behind each product")
    p.add_argument("--json", action="store_true", help="print JSON")
    p.set_defaults(func=cmd_xray)
    u = sub.add_parser(
        "uses", help=USES,
        description="Go through a list of companies and keep the ones whose public DNS names a "
                    "product. The list is Y Combinator's active companies unless you say otherwise. "
                    "The first run takes a minute or two; answers are kept for a week.")
    u.add_argument("product", nargs="?", default="", help="e.g. linear, hubspot, anthropic")
    u.add_argument("--in", dest="among", default="yc", metavar="LIST",
                   help="yc (default), workspace, or a file with one domain per line or a website column")
    u.add_argument("--top", action="store_true", help="count every product instead of finding one")
    u.add_argument("-n", "--limit", type=int, default=30, help="rows to show (default 30)")
    u.add_argument("-o", "--out", metavar="FILE", help="write every match as CSV")
    u.add_argument("--json", action="store_true", help="print JSON")
    u.set_defaults(func=cmd_uses)


def show(scan, evidence: bool = False, width: int = 100) -> list:
    """One company's products by category (pure apart from colour)."""
    from openleads.xray import by_category
    n = len(scan.products)
    out = [ui.c(f"\n  \u25c6 {scan.domain}", ui.WHITE, ui.BOLD)
           + ui.c(f"  {n} product{'' if n == 1 else 's'} named in its public DNS", ui.FAINT), ""]
    for cat, products in by_category(scan.products).items():
        if evidence:
            out.append("  " + ui.c(cat, ui.AMBER, ui.BOLD))
            for p in products:
                rec = ui.plain(p.record if len(p.record) <= 62 else p.record[:59] + "...")
                out.append(f"    {p.name:<28} {ui.c(f'{p.where}: {rec}', ui.FAINT)}")
            continue
        rows = textwrap.wrap(", ".join(p.name for p in products), max(30, width - 24)) or [""]
        out.append(f"  {ui.c(f'{cat:<20}', ui.AMBER)}  {rows[0]}")
        out += [" " * 24 + r for r in rows[1:]]
    if scan.unread:
        out.append(ui.c(f"\n  {scan.unread} more verification record{'s' if scan.unread > 1 else ''} "
                        "don't say whose they are.", ui.FAINT))
    return out


def bar(share: float, width: int = 40) -> str:
    return "\u2588" * max(1, round(share * width))


def compare(scans: list) -> list:
    """What the companies share, and what only one has (pure apart from colour)."""
    count = Counter(n for s in scans for n in s.names)
    both = sorted(n for n, c in count.items() if c == len(scans))
    label = "Both" if len(scans) == 2 else f"All {len(scans)}"
    out = [ui.c(f"\n  \u25c6 {', '.join(s.domain for s in scans)}", ui.WHITE, ui.BOLD), ""]
    rows = [(label, both)] + [(f"Only {s.domain}", [n for n in s.names if count[n] == 1]) for s in scans]
    for title, names in rows:
        body = textwrap.wrap(", ".join(names) or "nothing", 72)
        out.append(f"  {ui.c(f'{title:<24}', ui.AMBER)}  {body[0]}")
        out += [" " * 28 + b for b in body[1:]]
    return out


def answer(site: str) -> str:
    """"What software does X use", as a few sentences (the app's Ask uses this)."""
    from openleads import xray
    s = xray.scan(site)
    if s.error:
        return f"{s.error[:1].upper()}{s.error[1:]}."
    if not s.products:
        return f"{s.domain}'s public DNS doesn't name any product."
    parts = [f"{cat}: {', '.join(p.name for p in ps)}." for cat, ps in xray.by_category(s.products).items()]
    return (f"{s.domain}'s public DNS names {len(s.products)} product"
            + ("" if len(s.products) == 1 else "s") + ". " + " ".join(parts)
            + " A record means someone there set the product up. It can outlive the contract.")


def cmd_xray(args) -> int:
    import shutil

    from openleads import xray
    from openleads._concurrency import gather
    scans = gather([lambda d=d: xray.scan(d) for d in args.domains[:10]])
    scans = [s for s in scans if s]
    if args.json:
        out = [s.to_dict() for s in scans]
        print(json.dumps(out[0] if len(out) == 1 else out, ensure_ascii=False))
        return 0 if any(s.products for s in scans) else 1
    good = [s for s in scans if not s.error]
    for s in scans:
        if s.error:
            print(f"[!] {s.error}.", file=sys.stderr)
    if not good:
        return 1
    if len(good) > 1 and not args.evidence:
        print("\n".join(compare(good)))
    else:
        for s in good:
            print("\n".join(show(s, args.evidence, min(110, shutil.get_terminal_size((100, 20)).columns))))
    print(ui.c("\n  A record means someone there set the product up. It can outlive the contract.", ui.FAINT))
    if not args.evidence:
        print(ui.c("  Every one has a public record behind it: add --evidence", ui.FAINT))
    return 0


def _companies(among: str, cache) -> tuple:
    """``(companies, label)`` for ``--in``; raises ``OSError`` for a file that isn't there."""
    from openleads import xray
    from openleads.customers import clean_domain
    if among == "yc":
        return xray.yc_companies(cache), "active Y Combinator companies"
    if among == "workspace":
        from openleads.db import DB
        db = DB()
        try:
            rows = db.query("SELECT domain, name FROM accounts WHERE domain != '' ORDER BY domain")
        finally:
            db.close()
        return [{"name": r["name"] or r["domain"], "domain": r["domain"]} for r in rows], "companies in your workspace"
    with open(among, encoding="utf-8-sig", newline="") as f:
        text = f.read()
    head = text.split("\n", 1)[0].lower()
    if "," in head:
        rows = list(csv.DictReader(text.splitlines()))
        keys = {k.lower().strip(): k for k in (rows[0] if rows else {}) if k}
        site = next((keys[k] for k in ("domain", "website", "url", "company website") if k in keys), None)
        name = next((keys[k] for k in ("name", "company", "organization", "company name") if k in keys), None)
        found = [(clean_domain(r.get(site) or ""), (r.get(name) or "") if name else "") for r in rows] if site else []
    else:
        found = [(clean_domain(ln), "") for ln in text.splitlines()]
    seen = dict((d, n) for d, n in reversed(found) if "." in d)
    return [{"name": n or d, "domain": d} for d, n in reversed(list(seen.items()))], f"companies in {among}"


def cmd_uses(args) -> int:
    from openleads import xray
    from openleads.cache.store import Cache
    if not args.product and not args.top:
        print("[!] name a product, like `openleads uses linear`, or pass --top", file=sys.stderr)
        return 2
    live = sys.stderr.isatty() and not args.json

    def progress(done, total):
        if live:
            print(f"\r  Reading public DNS  {done:,}/{total:,} ", end="", file=sys.stderr, flush=True)
    cache = Cache()
    try:
        companies, label = _companies(args.among, cache)
        scans = xray.scan_many(companies, cache=cache, progress=progress)
    except OSError as e:
        print(f"[!] can't read {args.among}: {e.strerror or e}", file=sys.stderr)
        return 2
    finally:
        cache.close()
    if live:
        print("\r" + " " * 60 + "\r", end="", file=sys.stderr, flush=True)
    if not scans:
        print(f"[!] none of the {label} answered.", file=sys.stderr)
        return 1
    if args.top:
        count = Counter(n for _, s in scans for n in s.names)
        if args.json:
            print(json.dumps({"companies": len(scans), "products": dict(count.most_common())}, ensure_ascii=False))
            return 0
        print(ui.c(f"\n  \u25c6 What {len(scans):,} {label} have set up, from their DNS\n", ui.WHITE, ui.BOLD))
        for name, n in count.most_common(args.limit):
            share = n / len(scans)
            print(f"  {name:<30} {n:>5}  {share:>6.1%}  {ui.c(bar(share), ui.AMBER)}")
        return 0
    product = xray.product_named(args.product)
    users = xray.users_of(product, scans)
    if args.out:
        with open(args.out, "w", encoding="utf-8", newline="") as f:
            w = csv.writer(f)
            w.writerow(["company", "domain", "product", "record", "where"])
            w.writerows([c["name"], c["domain"], p.name, p.record, p.where] for c, p in users)
    if args.json:
        print(json.dumps({"product": product, "checked": len(scans),
                          "companies": [{**c, "record": p.record} for c, p in users]}, ensure_ascii=False))
        return 0 if users else 1
    print(ui.c(f"\n  \u25c6 {len(users):,} of {len(scans):,} {label} have {product} in their DNS\n", ui.WHITE, ui.BOLD))
    for c, p in users[:max(1, args.limit)]:
        rec = ui.plain(p.record if len(p.record) <= 52 else p.record[:49] + "...")
        print(f"  {c['name'][:26]:<26}  {c['domain'][:28]:<28}  {ui.c(rec, ui.FAINT)}")
    if len(users) > args.limit:
        print(ui.c(f"  ... and {len(users) - args.limit:,} more (-n to show them, -o users.csv for all)", ui.FAINT))
    if args.out:
        print(f"\n  Saved all {len(users):,} to {args.out}")
    print(ui.c("\n  Only companies that verified their domain with it show up, so this is a floor, not a count.",
               ui.FAINT))
    return 0 if users else 1
