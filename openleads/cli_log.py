"""``openleads log acme.com``: what changed on a company's website, from the Internet Archive."""
from __future__ import annotations

import re
import sys
import textwrap

from openleads import ui

HELP = "git log for a company: when its pricing, headline, tools and customers changed"
COLORS = {"pricing": ui.GREEN, "headline": ui.WHITE, "customers": ui.AMBER, "stack": ui.GREY}

# "history of linear.app", "when did notion.so change its pricing", "what changed at linear.app"
_LOG_RE = re.compile(
    r"^(?:please\s+)?(?:show\s+(?:me\s+)?)?(?:the\s+)?(?:"
    r"(?:(?P<k1>pricing|headline|customer|stack|website)\s+)?(?:history|changelog|timeline)\s+(?:of|for)\s+(?P<a>\S+?)"
    r"|when did\s+(?P<b>\S+?)\s+(?:change|raise|update|lower)\s+(?:its|their|the)?\s*(?P<k2>pric\w+|headline|stack|website)"
    r"|(?:what|how)(?:'s| has| have)?\s+changed\s+(?:at|on|with)\s+(?P<c>\S+?)"
    r")[.!?]*$", re.I)


def log_request(text: str) -> tuple | None:
    """``(site, kind)`` if ``text`` asks how a company's website changed; kind may be ""."""
    from openleads.customers import clean_domain
    from openleads.emails.permute import is_probable_domain
    m = _LOG_RE.match(" ".join((text or "").replace("\u2019", "'").split()))
    if not m:
        return None
    site = clean_domain(re.sub(r"'s$", "", m.group("a") or m.group("b") or m.group("c") or ""))
    said = (m.group("k1") or m.group("k2") or "").lower()
    kind = next((k for w, k in (("pric", "pricing"), ("head", "headline"), ("cust", "customers"),
                                ("stack", "stack")) if said.startswith(w)), "")
    return (site, kind) if is_probable_domain(site) else None


def add_parser(sub) -> None:
    from openleads.timeline import KINDS
    p = sub.add_parser(
        "log", help=HELP,
        description="Read archived copies of a company's homepage and pricing page (Internet "
                    "Archive, free, no key) and list what changed, newest first. Dates are "
                    "\"seen by\": the first archived copy that shows the change. Every entry "
                    "links that copy. The first run takes about a minute; what was read is "
                    "kept, so the next one is quick.")
    p.add_argument("site", help="a company's website, e.g. linear.app")
    p.add_argument("--only", choices=KINDS, action="append", metavar="KIND",
                   help="only pricing, headline, customers or stack (repeat for more)")
    p.add_argument("--since", default="", metavar="YYYY[-MM]", help="only changes since then")
    p.add_argument("--deep", action="store_true",
                   help="read about three times as many copies: slower, finer dates")
    p.add_argument("--html", metavar="FILE", help="write a page you can share")
    p.add_argument("--json", action="store_true", help="print JSON")
    p.set_defaults(func=cmd_log)


def lines(line, width: int = 100) -> list:
    """The log, one entry per change (pure apart from colour)."""
    out = []
    for ch in line.changes:
        head = f"  {ui.c(ch.by, ui.AMBER)}  {ui.c(f'{ch.kind:<9}', COLORS.get(ch.kind, ui.WHITE), ui.BOLD)}  "
        body = textwrap.wrap(ui.plain(ch.text), max(30, width - 25)) or [""]
        out.append(head + body[0])
        out += [" " * 25 + b for b in body[1:]]
        if ch.was and ch.kind == "headline":
            out += [" " * 25 + ui.c(b, ui.FAINT) for b in
                    textwrap.wrap(ui.plain(f'was "{ch.was}"'), max(30, width - 25))]
        elif ch.was and ch.text == ch.now:
            out += [" " * 25 + ui.c(b, ui.FAINT) for b in textwrap.wrap(f"was {ch.was}", max(30, width - 25))]
        elif ch.was:
            out.append(" " * 25 + ui.c(f"{ch.was}  ->  {ch.now}", ui.FAINT))
        out.append(" " * 25 + ui.c(ch.evidence, ui.FAINT))
    return out


def answer(site: str, kind: str = "") -> str:
    """"When did X change its pricing", as a few sentences (the app's Ask uses this)."""
    from openleads import timeline
    from openleads.cache.store import Cache
    cache = Cache()
    try:
        res = timeline.read(site, cache=cache, kinds=(kind,) if kind else timeline.KINDS, probes=3)
    finally:
        cache.close()
    if res.error:
        return f"{res.error[:1].upper()}{res.error[1:]}."
    if not res.changes:
        return f"Nothing changed in the {res.shots} archived copies of {res.site} that were read."
    more = f" And {len(res.changes) - 6} more: openleads log {res.site}." if len(res.changes) > 6 else ""
    return (f"From {res.shots} archived copies of {res.site}. "
            + " ".join(f"By {c.by}, {c.kind}: {c.text}." for c in res.changes[:6]) + more)


def cmd_log(args) -> int:
    import shutil

    from openleads import timeline
    from openleads.cache.store import Cache
    if args.since and not re.match(r"^\d{4}(-?\d{2}){0,2}$", args.since):
        print("[!] --since takes a year or a month, like 2023 or 2023-06", file=sys.stderr)
        return 2
    live = sys.stderr.isatty() and not args.json

    def progress(done: int, total: int) -> None:
        if live:
            print(f"\r  Reading archived copies  {done}/{total} ", end="", file=sys.stderr, flush=True)

    if not args.json:
        print(ui.c(f"Asking the Internet Archive about {timeline.clean_domain(args.site)}...", ui.FAINT),
              file=sys.stderr, flush=True)
    more = 3 if args.deep else 1
    cache = Cache()
    try:
        res = timeline.read(args.site, cache=cache, since=args.since,
                            kinds=tuple(args.only or timeline.KINDS),
                            shots=timeline.SHOTS * more, probes=timeline.PROBES * more,
                            progress=progress)
    finally:
        cache.close()
    if live:
        print("\r" + " " * 50 + "\r", end="", file=sys.stderr, flush=True)
    if args.html and not res.error:
        from openleads import timeline_page
        with open(args.html, "w", encoding="utf-8") as f:
            f.write(timeline_page.render(res))
    if args.json:
        print(timeline.dumps(res))
        return 1 if res.error else 0
    if res.error:
        print(f"[!] {res.error}", file=sys.stderr)
        return 1
    n = len(res.changes)
    print(ui.c(f"\n  \u25c6 {res.site}", ui.WHITE, ui.BOLD)
          + ui.c(f"  {n} change{'' if n == 1 else 's'} in {res.shots} of {res.copies} archived copies, "
                 f"{res.first[:7]} to {res.last[:7]}", ui.FAINT) + "\n")
    for row in lines(res, min(110, shutil.get_terminal_size((100, 20)).columns)):
        print(row)
    if not n:
        print("  Nothing changed between the copies that could be read. --deep reads more of them.")
    print(ui.c("\n  Dates are the first archived copy that shows the change."
               + (" --deep reads more copies." if res.shots < res.copies and not args.deep else ""),
               ui.FAINT))
    if res.partial:
        print(ui.c(f"  {res.partial}.", ui.AMBER))
    if args.html:
        print(f"  Saved a page you can share: {args.html}")
    else:
        print(ui.c(f"  Share it: openleads log {res.site} --html {res.site.split('.')[0]}.html", ui.FAINT))
    return 0
