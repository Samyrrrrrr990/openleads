"""``openleads know acme.com``: who you already know there, before you email a stranger."""
from __future__ import annotations

import json
import re
import sys

from openleads import ui

HELP = "who you already know at a company, from your own mailbox and LinkedIn export"

# "who do I know at stripe.com", "do I know anyone at Acme?", "do we know someone who works for x.com"
_KNOW_RE = re.compile(
    r"^(?:who|whom|does anyone|do|did|have)?\s*(?:do\s+)?(?:i|we)\s+(?:already\s+)?(?:know|met)\s*"
    r"(?:any\s?one|any\s?body|some\s?one|people)?\s*(?:who\s+works?\s+)?"
    r"(?:at|in|from|for|with)\s+(?P<at>.+?)[.!?]*$", re.I)
_ALL_RE = re.compile(r"^(?:who|which (?:companies|leads|people))\s+do\s+(?:i|we)\s+already\s+know[.!?]*$", re.I)


def know_request(text: str) -> str | None:
    """The company asked about, ``""`` for "who do I already know", None if neither."""
    text = " ".join((text or "").split())
    if _ALL_RE.match(text):
        return ""
    m = _KNOW_RE.match(text)
    return m.group("at").strip(" \"'") if m else None


def add_parser(sub) -> None:
    p = sub.add_parser(
        "know", help=HELP,
        description="Check for a warm introduction before a cold email. Reads only the From, "
                    "To, Cc and Date lines of your own mail (never subjects or bodies), your "
                    "LinkedIn Connections.csv, or your contacts, and keeps the result on this "
                    "computer. An address counts as known only when mail went both ways.")
    p.add_argument("who", nargs="*", help="a company's website or name, or a person's name "
                                          "(leave it out for every saved company)")
    p.add_argument("--mail", action="store_true",
                   help="read your connected mailbox's headers now, read-only")
    p.add_argument("--years", type=float, default=5, help="how far back --mail reads (default 5)")
    p.add_argument("--import", dest="files", nargs="+", metavar="FILE", default=[],
                   help="LinkedIn Connections.csv, a contacts .vcf or CSV, or a .mbox export")
    p.add_argument("--me", action="append", default=[], metavar="EMAIL",
                   help="your own address, for a .mbox (default: worked out from the file)")
    p.add_argument("--intro", action="store_true",
                   help="also write a short note asking them who to talk to (never sent)")
    p.add_argument("--forget", action="store_true", help="delete everything this command stored")
    p.add_argument("--json", action="store_true", help="print JSON")
    p.set_defaults(func=cmd_know)


def answer(db, asked: str) -> str:
    """"Who do I know at X", as a sentence or two (the app's Ask and the chat use this)."""
    from openleads import known
    if not known.summary(db)["people"]:
        return EMPTY_WEB
    if not asked:
        rows = known.warm(db)
        if not rows:
            return "Nobody yet at the companies you've saved."
        more = f" And {len(rows) - 5} more." if len(rows) > 5 else ""
        return f"You already know someone at {len(rows)} of your saved companies. " + \
            ". ".join(known.line(c) for c in rows[:5]) + "." + more
    people = _lookup(db, asked)
    if not people:
        return f"Nobody you've written with or connected to at {asked}."
    head = "; ".join(f"{k.name or k.email} ({known.how(k)})" for k in people[:5])
    more = f", and {len(people) - 5} more" if len(people) > 5 else ""
    return f"At {asked} you know {head}{more}."


EMPTY_WEB = ("I can't tell yet. Open People, then Who you know, and add your LinkedIn export or "
             "read your mailbox. It stays on this computer.")


def _lookup(db, asked: str) -> list:
    from openleads import known
    from openleads.customers import clean_domain
    from openleads.emails.permute import is_probable_domain
    site = clean_domain(asked)
    if is_probable_domain(site):
        return known.at(db, site)
    return known.at(db, company=asked) or known.search(db, asked)


def cmd_know(args) -> int:
    from openleads import known
    from openleads.db import DB
    db = DB()
    out = sys.stderr if args.json else sys.stdout
    try:
        if args.forget:
            n = known.forget(db)
            print(json.dumps({"forgotten": n}) if args.json else
                  f"Forgot {n} {'person' if n == 1 else 'people'}. Your mailbox and files are untouched.")
            return 0
        if args.mail or args.files:
            code = _sync(db, args, out)
            if code or not args.who:
                if not code and not args.json:
                    _show_all(db, known, out)
                elif not code:
                    print(json.dumps(known.summary(db)))
                return code
        asked = " ".join(args.who).strip()
        if not known.summary(db)["people"]:
            if args.json:
                print(json.dumps({"people": [], "hint": "nothing imported yet"}))
            else:
                print(EMPTY)
            return 1
        if not asked:
            if args.json:
                print(json.dumps({**known.summary(db), "companies": [
                    {**c, "people": [k.to_dict() for k in c["people"]]} for c in known.warm(db)]}))
                return 0
            return _show_all(db, known, out)
        people = _lookup(db, asked)
        if args.json:
            print(json.dumps({"asked": asked, "people": [k.to_dict() for k in people]}))
            return 0 if people else 1
        if not people:
            print(f"Nobody you've written with or connected to at {asked}.")
            return 1
        print(ui.c(f"\n  ◆ You know {len(people)} at {asked}", ui.WHITE, ui.BOLD))
        for k in people[:20]:
            print(f"  {(k.name or k.email)[:26]:<26}  {known.how(k)}")
            rest = ", ".join(x for x in (k.title, k.email or k.url) if x and x != k.name)
            if rest:
                print(ui.c(f"  {'':<26}  {rest}", ui.FAINT))
        if args.intro:
            _print_intro(db, people[0], asked)
        else:
            print(ui.c(f"\n  Next: openleads know {asked} --intro   (a note asking who to talk to)",
                       ui.FAINT))
        return 0
    finally:
        db.close()


EMPTY = """Nothing to go on yet. Add either one; both stay on this computer.

  openleads know --mail                       your connected mailbox: only the From, To, Cc
                                              and Date lines, read-only
  openleads know --import Connections.csv     LinkedIn: Settings > Data privacy > Get a copy
                                              of your data > Connections

Then: openleads know acme.com"""


def _sync(db, args, out) -> int:
    from openleads import known, settings
    if args.mail:
        print(ui.c("Reading From, To, Cc and Date lines (never subjects or bodies)...", ui.FAINT),
              file=out, flush=True)

        def progress(folder, n, total):
            if ui_live(out):
                print(f"\r  {folder}: {n:,} of {total:,}   ", end="", file=out, flush=True)
        try:
            people = known.read_mailbox(years=args.years, on_progress=progress)
        except Exception as e:  # noqa: BLE001 (login, network, a server's own refusal)
            print(f"\n[!] {e}", file=sys.stderr)
            return 1
        n = known.store(db, "mail", people)
        print(("\n" if ui_live(out) else "") + f"  {n:,} {'person' if n == 1 else 'people'} "
              "you've traded email with.", file=out)
    for path in args.files:
        try:
            if path.lower().endswith((".mbox", "mbox")):
                source, people = "mail", known.read_mbox(
                    path, mine=args.me or [settings.get("smtp_user") or ""])
            else:
                with open(path, encoding="utf-8", errors="replace") as f:
                    source, people = known.parse_file(path, f.read())
        except (OSError, ValueError) as e:
            print(f"[!] {e}", file=sys.stderr)
            return 1
        n = known.store(db, source, people)
        what = {"mail": "person you've traded email with" if n == 1 else
                "people you've traded email with",
                "linkedin": "LinkedIn connection" + "s" * (n != 1),
                "contacts": "contact" + "s" * (n != 1)}[source]
        print(f"  {n:,} {what} from {path}", file=out)
    return 0


def ui_live(out) -> bool:
    try:
        return out.isatty()
    except (AttributeError, ValueError):
        return False


def _show_all(db, known, out) -> int:
    rows = known.warm(db)
    s = known.summary(db)
    if not rows:
        print(f"\n  {s['people']:,} {'person' if s['people'] == 1 else 'people'} you know, none at a company you've saved yet.", file=out)
        print(ui.c("  Next: openleads know acme.com   ·   openleads customers yoursite.com",
                   ui.FAINT), file=out)
        return 0
    print(ui.c(f"\n  ◆ You already know someone at {len(rows)} of your saved companies",
               ui.WHITE, ui.BOLD), file=out)
    for c in rows[:25]:
        print(f"  {known.line(c)}", file=out)
    if len(rows) > 25:
        print(ui.c(f"  ... and {len(rows) - 25} more (--json for all)", ui.FAINT), file=out)
    print(ui.c(f"\n  Next: openleads know {rows[0]['domain']} --intro", ui.FAINT), file=out)
    return 0


def _print_intro(db, k, asked: str) -> None:
    from openleads import known, settings
    from openleads.customers import clean_domain
    acc = db.query_one("SELECT name FROM accounts WHERE domain=?", (clean_domain(asked),)) or {}
    note = known.intro(k, acc.get("name") or k.company or asked,
                       str(settings.get("sender_context") or ""),
                       str(settings.get("sender_name") or ""))
    print(ui.c("\n  A note to edit and send yourself", ui.WHITE, ui.BOLD))
    print(f"  To: {note['to'] or k.url or k.name}\n  Subject: {note['subject']}\n")
    for ln in note["body"].splitlines():
        print(f"  {ln}")


def after_search(leads, out=None) -> None:
    """A few lines after a search when you already know someone at a company it found."""
    from openleads import known
    from openleads.db import DB
    try:
        db = DB()
        try:
            rows = known.among(db, leads)
        finally:
            db.close()
    except Exception:  # noqa: BLE001 (a hint must never break a search)
        return
    if not rows:
        return
    n = len(rows)
    print(ui.c(f"\n  You already know someone at {n} of these companies:", ui.GREEN), file=out)
    for c in rows[:3]:
        print(f"    {known.line(c)}", file=out)
    print(ui.c(f"    openleads know {rows[0]['domain'] or rows[0]['name']} --intro", ui.FAINT),
          file=out)
