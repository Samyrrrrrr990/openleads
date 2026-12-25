"""``openleads unmask message.eml``: what sent a cold email, what it tracks, how to get out."""
from __future__ import annotations

import json
import shutil
import sys
import textwrap

from openleads import ui

HELP = "what's behind a cold email you got: the tool, the tracking, and how to get off the list"


def add_parser(sub) -> None:
    p = sub.add_parser(
        "unmask", help=HELP,
        description="Read an email you received and say which tool sent it, what it tracks and "
                    "how to get off the list. It never opens a link or loads an image. It looks up "
                    "the public DNS record of the link hosts and the age of the sending domain; "
                    "--offline skips both.")
    p.add_argument("file", nargs="?", default="-",
                   help="the message as a file (.eml), or - to paste it (Gmail: Show original, copy)")
    p.add_argument("--offline", action="store_true", help="no lookups at all")
    p.add_argument("--ask", action="store_true",
                   help="also print a reply asking where they got your address")
    p.add_argument("--json", action="store_true", help="print JSON")
    p.set_defaults(func=cmd_unmask)


def show(rep, width: int = 100) -> list:
    """The report as lines (pure apart from colour)."""
    from openleads.unmask import KINDS, rules

    def row(label, text, *color):
        rows = textwrap.wrap(ui.plain(text), max(40, width - 16), break_on_hyphens=False) or [""]
        return "\n".join(f"  {ui.c(f'{label if not i else str():<12}', ui.FAINT)}{ui.c(r, *(color or (ui.WHITE,)))}"
                         for i, r in enumerate(rows))
    who = f"{rep.sender_name} <{rep.sender}>" if rep.sender_name else rep.sender
    out = ["", row("From", who, ui.WHITE, ui.BOLD), row("Subject", rep.subject or "(none)")]
    if rep.registered:
        out.append(row("Domain", f"{rep.domain}, registered {rep.registered}"))
    out.append("")
    if rep.tools:
        for i, t in enumerate(rep.tools):
            sure = "" if t.sure else "Probably "
            out.append(row("Sent with" if not i else "", f"{sure}{t.name}, a {KINDS[t.kind]}", ui.AMBER, ui.BOLD))
            out.append(row("", t.why, ui.FAINT))
    else:
        out.append(row("Sent with", "no sales or bulk tool it can recognise; it may be a person"))
    track = []
    if rep.pixels:
        track.append(f"tells them when you open it (hidden image on {', '.join(rep.pixels[:3])})")
    if rep.tracked_links:
        n = rep.tracked_links
        track.append(f"{n} of {rep.links} link{'s' if rep.links != 1 else ''} go{'es' if n == 1 else ''} "
                     f"through {', '.join(rep.through[:3])} first")
    out.append("")
    for i, t in enumerate(track or ["no open or click tracking found"]):
        out.append(row("Tracking" if not i else "", t, ui.RED if track else ui.GREEN))
    if rep.tells:
        out.append("")
        out += [row("Tells" if not i else "", t) for i, t in enumerate(rep.tells)]
    out.append("")
    ways = {"one-click": "one-click unsubscribe: your mail app's own button works",
            "header": f"it has an unsubscribe address: {rep.unsubscribe_to[:80]}",
            "in the text": "only in the text of the email"}
    out.append(row("Get out", ways.get(rep.unsubscribe, "no way to unsubscribe was found"),
                   ui.WHITE if rep.unsubscribe else ui.RED))
    out.append(row("", "The email can't prove which database had you. These hold work addresses and "
                       "take removals:", ui.FAINT))
    out += [f"  {'':<12}{ui.c(b['name'].ljust(17) + b['url'], ui.FAINT)}" for b in rules()["brokers"]]
    return out


def cmd_unmask(args) -> int:
    from openleads import unmask
    if args.file == "-":
        if sys.stdin.isatty():
            print("Paste the whole message (Gmail: three dots, Show original, Copy to clipboard), "
                  "then press Ctrl-D:", file=sys.stderr)
        raw = sys.stdin.buffer.read() if hasattr(sys.stdin, "buffer") else sys.stdin.read()
    else:
        try:
            with open(args.file, "rb") as f:
                raw = f.read()
        except OSError as e:
            print(f"[!] can't read {args.file}: {e.strerror or e}", file=sys.stderr)
            return 2
    rep = unmask.unmask(raw, online=not args.offline)
    if args.json:
        print(json.dumps({**rep.to_dict(), "brokers": unmask.rules()["brokers"],
                          **({"ask": unmask.ask(rep)} if args.ask and not rep.error else {})}, ensure_ascii=False))
        return 1 if rep.error else 0
    if rep.error:
        print(f"[!] {rep.error}.", file=sys.stderr)
        return 1
    print("\n".join(show(rep, min(110, shutil.get_terminal_size((100, 20)).columns))))
    if args.ask:
        print("\n" + ui.c("  A reply you can send:", ui.WHITE, ui.BOLD) + "\n")
        print("\n".join("  " + ln for ln in unmask.ask(rep).split("\n")))
    else:
        print(ui.c("\n  Ask where they got you: add --ask", ui.FAINT))
    return 0
