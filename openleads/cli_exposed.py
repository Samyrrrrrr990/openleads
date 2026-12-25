"""``openleads exposed you@acme.com``: where your own address is public, and how to close it."""
from __future__ import annotations

import json
import subprocess
import sys
import textwrap

from openleads import ui

CROSS = "\u2717"
HELP = "where your own email is public, what a lead finder would see, and how to close it"


def add_parser(sub) -> None:
    p = sub.add_parser(
        "exposed", help=HELP,
        description="Look for your own address in the places lead finders read: public commits, your "
                    "GitHub profile and signing key, Gravatar, key servers, Hacker News and your own "
                    "website. Each find comes with a link and how to take it down. Without an address "
                    "it uses the one git signs your commits with.")
    p.add_argument("email", nargs="?", default="", help="your address (default: git config user.email)")
    p.add_argument("--github", default="", metavar="NAME", help="your GitHub username")
    p.add_argument("--json", action="store_true", help="print JSON")
    p.set_defaults(func=cmd_exposed)


def git_email() -> str:
    try:
        return subprocess.run(["git", "config", "user.email"], capture_output=True, text=True,
                              timeout=5).stdout.strip()
    except (OSError, subprocess.SubprocessError):
        return ""


def show(ex) -> list:
    """The findings, then what's clear (pure apart from colour)."""
    n = len(ex.found)
    head = f"public in {n} place{'' if n == 1 else 's'}" if n else "not found in any of these places"
    out = [ui.c(f"\n  \u25c6 {ex.email}", ui.WHITE, ui.BOLD) + "  " + ui.c(head, ui.RED if n else ui.GREEN), ""]
    for s in ex.found:
        out.append(f"  {ui.c(CROSS, ui.RED)} {ui.c(s.place, ui.WHITE, ui.BOLD)}: {s.what}")
        out.append("    " + ui.c(s.link, ui.FAINT))
        out += ["    " + ln for ln in textwrap.wrap(f"Fix: {s.fix}.", 88)]
        out.append("")
    clear = [s.place for s in ex.spots if not s.found and not s.error]
    if clear:
        out += ["  " + ui.c(ln, ui.GREEN) for ln in textwrap.wrap("\u2713 Clear: " + ", ".join(clear), 90)]
    out += [f"  {ui.c('?', ui.AMBER)} {s.place}: {s.error}" for s in ex.unknown]
    return out


def cmd_exposed(args) -> int:
    from openleads import exposed
    email = args.email or git_email()
    if not email:
        print("[!] give your address: openleads exposed you@acme.com", file=sys.stderr)
        return 2
    if email.lower().endswith("@users.noreply.github.com"):
        print(f"  git signs your commits with {email}, which hides your address. Good.\n"
              "  To check another one: openleads exposed you@acme.com")
        return 0
    if not args.json:
        print(ui.c(f"Asking {', '.join(exposed.ASKS[:-1])} and {exposed.ASKS[-1]} about {email}...", ui.FAINT),
              file=sys.stderr, flush=True)
    try:
        ex = exposed.look(email, args.github)
    except ValueError as e:
        print(f"[!] {e}", file=sys.stderr)
        return 2
    if args.json:
        print(json.dumps(ex.to_dict(), ensure_ascii=False))
        return 0
    print("\n".join(show(ex)))
    print(ui.c("\n  Paid databases may hold it too. Their removal pages: openleads unmask --help", ui.FAINT))
    return 0
