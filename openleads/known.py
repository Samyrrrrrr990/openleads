"""
Who you already know: check for a warm introduction before you send a cold email.

:func:`at` answers "who do I know at acme.com?" from a small private map kept in your
own workspace database. The map is built from things you already have:

* **your mailbox** (:func:`read_mailbox`): the From, To, Cc and Date lines of your
  mail, over IMAP, opened read-only. Subjects and bodies are never requested;
* **a mailbox export** (``.mbox``, what Google Takeout and Apple Mail write);
* **LinkedIn's own export** (``Connections.csv``: Settings > Data privacy > Get a copy
  of your data);
* **contact cards** (``.vcf``, or the CSV Google Contacts exports).

Nothing here uses the network except your own mail server, and nothing is ever sent.

The rules that keep it honest:

* An address counts as known only when mail went both ways: you wrote to them, and they
  wrote back. A newsletter you never answered and a cold email nobody answered are not
  people you know.
* A LinkedIn row usually has a company name and no address, so it is matched by the
  exact company name, or by a website that is that name ("Stripe, Inc." and stripe.com).
  The answer always repeats the company LinkedIn lists, and says when only the website's
  name matched.
* No-reply and shared addresses (``support@``), mailing lists, your own addresses, your
  colleagues, and anyone who unsubscribed or asked to be erased are left out.
"""
from __future__ import annotations

import csv
import io
import re
import time
from dataclasses import asdict, dataclass
from email.utils import getaddresses, parsedate_to_datetime

DAY = 86400.0
YEARS = 5                     # how far back a mailbox read goes by default
MAX_MESSAGES = 20000          # newest messages read per folder
CHUNK = 250                   # headers asked for per IMAP request
SYNCED = "known.synced"       # kv: {source: {"ts": ..., "people": ...}}
SOURCES = ("mail", "linkedin", "contacts")

_AUTOMATED = re.compile(
    r"^(?:no[-_.]?reply|do[-_.]?not[-_.]?reply|donotreply|bounces?|mailer-daemon|postmaster|"
    r"notifications?|notify|alerts?|updates?|newsletters?|news|digest|unsubscribe|"
    r"auto[-_.]?(?:reply|confirm)|receipts?|invoices?|calendar-notification)\b", re.I)
_SUFFIX = re.compile(
    r"\b(?:incorporated|inc|llc|l l c|ltd|limited|plc|corp|corporation|co|company|gmbh|ag|sa|"
    r"sas|sarl|srl|bv|nv|ab|as|oy|aps|pty|pte|pvt|llp|lp)$")
# What people put in LinkedIn's company box when there isn't one.
_NOT_A_COMPANY = {"self employed", "selfemployed", "freelance", "freelancer", "independent",
                  "independent consultant", "consultant", "stealth", "stealth startup",
                  "stealth mode startup", "confidential", "retired", "student", "n a", "none",
                  "various", "startup"}


@dataclass
class Known:
    """One person you know, from one source."""
    key: str = ""               # their address, or their profile link when there's none
    source: str = "mail"        # one of SOURCES
    name: str = ""
    email: str = ""
    domain: str = ""
    company: str = ""
    title: str = ""
    url: str = ""
    wrote: int = 0              # emails from you to them
    heard: int = 0              # emails from them to you
    last: float = 0.0           # the last email, or when you connected
    by_site_name: bool = False  # matched only because the website is the company's name

    def to_dict(self) -> dict:
        out = asdict(self)
        out.pop("key", None)
        out["how"] = how(self)
        return out


def company_key(name: str) -> str:
    """"Acme, Inc." -> "acme". Empty when the text isn't one company's name."""
    s = re.sub(r"[^\w\s]", " ", (name or "").lower().replace("&", " and "))
    s = " ".join(s.split())
    while True:
        cut = _SUFFIX.sub("", s).strip()
        if cut == s or not cut:
            break
        s = cut
    return "" if len(s) < 2 or s in _NOT_A_COMPANY else s


def site_name(domain: str) -> str:
    """"stripe.com" -> "stripe", "shop.acme.co.uk" -> "acme"."""
    labels = (domain or "").lower().strip(".").split(".")
    if len(labels) < 2:
        return ""
    second = labels[-2] in ("co", "com", "org", "net", "ac", "gov") and len(labels) > 2
    return re.sub(r"[^a-z0-9]", "", labels[-3 if second else -2])


def _domain(email: str) -> str:
    return email.rsplit("@", 1)[1].lower().strip(".") if "@" in (email or "") else ""


def _person(email: str) -> bool:
    """An address one human reads (not no-reply@, not support@)."""
    from openleads.emails.permute import is_role_account
    local = email.split("@", 1)[0]
    return bool(re.match(r"^[^@\s]+@[^@\s]+\.[a-z]{2,}$", email)) \
        and not _AUTOMATED.match(local) and not is_role_account(email)


def _clean_name(name: str, email: str = "") -> str:
    name = " ".join((name or "").replace('"', "").strip(" '").split())
    if not name or "@" in name or name.lower() == email.split("@", 1)[0].lower():
        return ""
    m = re.match(r"^([^,]+),\s*([^,]+)$", name)            # "Kim, Dana" -> "Dana Kim"
    return f"{m.group(2)} {m.group(1)}" if m else name


def month(ts: float) -> str:
    return time.strftime("%b %Y", time.localtime(ts)) if ts else ""


def how(k: Known) -> str:
    """How you know them, in words, using only what the source says."""
    if k.source == "mail":
        n = k.wrote + k.heard
        return f"{n} emails between you" + (f", last in {month(k.last)}" if k.last else "")
    said = "LinkedIn connection" + (f" since {month(k.last)}" if k.last else "") \
        if k.source == "linkedin" else "in your contacts"
    if k.company:
        said += f", listed at {k.company}"
    return said + (" (matched by name, so check it's them)"
                   if k.by_site_name else "")


def strength(k: Known) -> tuple:
    """Sort key, warmest first: people you write with, then LinkedIn, then a contact card.
    Within mail, an exchange from the last year beats an older, longer one."""
    recent = bool(k.last) and time.time() - k.last < 365 * DAY
    return ({"mail": 0, "linkedin": 1, "contacts": 2}[k.source],
            0 if recent else 1, -min(k.wrote, k.heard), -k.last, k.name.lower())


# --------------------------------------------------------------------------- #
# Reading the sources (pure: text or header blocks in, people out)             #
# --------------------------------------------------------------------------- #
class MailTally:
    """Counts who you write to and who writes back, from header blocks alone."""

    def __init__(self, mine=()) -> None:
        self.mine = {m.lower() for m in mine if m}
        self.people: dict = {}

    def _one(self, email: str) -> Known:
        if email not in self.people:
            self.people[email] = Known(key=email, email=email, domain=_domain(email))
        return self.people[email]

    def sent(self, headers) -> None:
        """A message you sent. Its From address is yours, aliases included."""
        for _, addr in getaddresses(_all(headers, "From")):
            if addr:
                self.mine.add(addr.lower())
        self._count(headers, ("To", "Cc"), "wrote")

    def received(self, headers) -> None:
        if headers.get("List-Id") or headers.get("List-Unsubscribe"):
            return                                     # a list or a newsletter, not a person
        self._count(headers, ("From",), "heard")

    def any(self, headers) -> None:
        """A message from a folder that mixes both (All Mail, an export)."""
        senders = {a.lower() for _, a in getaddresses(_all(headers, "From"))}
        if senders & self.mine:
            self.sent(headers)
        else:
            self.received(headers)

    def _count(self, headers, fields, what: str) -> None:
        when = _when(headers)
        for name, addr in getaddresses([v for f in fields for v in _all(headers, f)]):
            addr = (addr or "").lower().strip()
            if not addr or not _person(addr):
                continue
            k = self._one(addr)
            setattr(k, what, getattr(k, what) + 1)
            k.last = max(k.last, when)
            k.name = _clean_name(name, addr) or k.name

    def known(self) -> list:
        """Everyone mail went both ways with, minus you and your colleagues."""
        from openleads.emails.permute import is_free_provider
        own = {_domain(m) for m in self.mine}
        own = {d for d in own if d and not is_free_provider(d)}
        return [k for k in self.people.values()
                if k.wrote and k.heard and k.email not in self.mine and k.domain not in own]


def _all(headers, field: str) -> list:
    got = headers.get_all(field, []) if hasattr(headers, "get_all") else \
        [headers[field]] if headers.get(field) else []
    return [_decoded(v) for v in got]


def _decoded(value) -> str:
    """=?utf-8?q?Zo=C3=AB?= -> Zoë. An address line that won't decode is kept as it is."""
    from email.header import decode_header, make_header
    try:
        return str(make_header(decode_header(str(value))))
    except Exception:  # noqa: BLE001 (old mail has every kind of broken header)
        return str(value)


def _when(headers) -> float:
    try:
        ts = parsedate_to_datetime(str(headers.get("Date"))).timestamp()
    except Exception:  # noqa: BLE001 (a missing or malformed Date)
        return 0.0
    return ts if 0 < ts <= time.time() + DAY else 0.0


def _rows(text: str, must_have: tuple) -> list:
    """CSV rows as dicts, starting at the header line (LinkedIn puts notes above it)."""
    lines = (text or "").lstrip("\ufeff").splitlines()
    for i, line in enumerate(lines[:20]):
        low = line.lower()
        if all(m in low for m in must_have):
            return [{(k or "").strip().lower(): (v or "").strip() if isinstance(v, str) else ""
                     for k, v in row.items()}
                    for row in csv.DictReader(io.StringIO("\n".join(lines[i:])))]
    return []


def parse_linkedin(text: str) -> list:
    """People from LinkedIn's ``Connections.csv``."""
    out = []
    for r in _rows(text, ("first name", "last name", "connected on")):
        name = " ".join(f"{r.get('first name', '')} {r.get('last name', '')}".split())
        email = r.get("email address", "").lower()
        url = r.get("url", "")
        if not name or not (url or email):
            continue
        out.append(Known(key=email or url.lower(), source="linkedin", name=name, email=email,
                         domain=_work_domain(email), company=r.get("company", ""),
                         title=r.get("position", ""), url=url if url.startswith("http") else "",
                         last=_day(r.get("connected on", ""))))
    return out


def _day(text: str) -> float:
    for fmt in ("%d %b %Y", "%Y-%m-%d", "%m/%d/%y", "%m/%d/%Y", "%b %d, %Y"):
        try:
            return time.mktime(time.strptime(text.strip(), fmt))
        except (ValueError, OverflowError):
            continue
    return 0.0


def _work_domain(email: str) -> str:
    from openleads.emails.permute import is_free_provider
    d = _domain(email)
    return "" if not d or is_free_provider(d) else d


def parse_google_contacts(text: str) -> list:
    """People from the CSV Google Contacts exports (old and new column names)."""
    out = []
    for r in _rows(text, ("e-mail 1 - value",)):
        email = r.get("e-mail 1 - value", "").split(" ::: ")[0].lower()
        name = r.get("name") or " ".join(
            f"{r.get('first name') or r.get('given name', '')} "
            f"{r.get('last name') or r.get('family name', '')}".split())
        company = r.get("organization name") or r.get("organization 1 - name", "")
        if not name or not _person(email):
            continue
        out.append(Known(key=email, source="contacts", name=name, email=email,
                         domain=_work_domain(email), company=company,
                         title=r.get("organization title") or r.get("organization 1 - title", "")))
    return out


def parse_vcards(text: str) -> list:
    """People from a ``.vcf`` file (vCard 2.1, 3.0 and 4.0)."""
    out = []
    unfolded = re.sub(r"\r?\n[ \t]", "", text or "")
    for card in re.findall(r"BEGIN:VCARD(.*?)END:VCARD", unfolded, re.S | re.I):
        f: dict = {}
        for line in card.splitlines():
            head, sep, value = line.partition(":")
            field = head.split(";")[0].split(".")[-1].upper()
            if sep and value.strip():
                value = re.sub(r"\\([,;\\])", r"\1", value.strip())
                f.setdefault(field, value)
        email = f.get("EMAIL", "").lower()
        if not f.get("FN") or not _person(email):
            continue
        out.append(Known(key=email, source="contacts", name=f["FN"], email=email,
                         domain=_work_domain(email), company=f.get("ORG", "").split(";")[0],
                         title=f.get("TITLE", "")))
    return out


def parse_file(name: str, text: str) -> tuple:
    """``(source, people)`` for an exported file, told apart by what's in it."""
    if "BEGIN:VCARD" in (text or "")[:4000].upper():
        return "contacts", parse_vcards(text)
    got = parse_linkedin(text)
    if got:
        return "linkedin", got
    got = parse_google_contacts(text)
    if got:
        return "contacts", got
    raise ValueError(f"{name or 'That file'} isn't a LinkedIn Connections.csv, a Google "
                     "Contacts CSV or a .vcf file, or it has nobody in it")


# "From " starts a message only after a blank line and with a date on it; a sentence in a
# body that begins with the word doesn't.
_MBOX_FROM = re.compile(rb"^From \S+.*\b\d{4}\s*$")
_KEEP = re.compile(rb"^(?:from|to|cc|date|list-id|list-unsubscribe):", re.I)


def _mbox_headers(path: str):
    """Yield each message's address and date headers. Everything else is skipped as it's
    read, so a multi-gigabyte export doesn't have to fit in memory."""
    from email.parser import BytesHeaderParser
    parser = BytesHeaderParser()
    head: list = []
    in_head = keep = False
    blank = True
    with open(path, "rb") as f:
        for raw in f:
            empty = not raw.strip(b"\r\n")
            if not in_head:
                if blank and _MBOX_FROM.match(raw):
                    head, in_head, keep = [], True, False
            elif empty:
                yield parser.parsebytes(b"".join(head))
                in_head = False
            else:
                if raw[:1] not in b" \t":              # not a folded continuation
                    keep = bool(_KEEP.match(raw))
                if keep:
                    head.append(raw)
            blank = empty
    if in_head and head:
        yield parser.parsebytes(b"".join(head))


def read_mbox(path: str, mine=()) -> list:
    """People from a mailbox export, headers only. ``mine``: your own addresses.

    Without them, the address that appears in the most messages (every message is to or
    from you) is taken as yours."""
    import collections
    blocks = list(_mbox_headers(path))
    if not blocks:
        raise ValueError(f"{path} isn't a mailbox export (.mbox), or it's empty")
    mine = {m.lower() for m in mine if m}
    if not mine:
        seen: collections.Counter = collections.Counter()
        for h in blocks:
            seen.update({a.lower() for _, a in getaddresses(
                [v for fld in ("From", "To", "Cc") for v in _all(h, fld)]) if a})
        mine = {seen.most_common(1)[0][0]} if seen else set()
    tally = MailTally(mine)
    for h in blocks:
        tally.any(h)
    return tally.known()


# --------------------------------------------------------------------------- #
# Reading your mailbox                                                         #
# --------------------------------------------------------------------------- #
FIELDS = "(BODY.PEEK[HEADER.FIELDS (FROM TO CC DATE LIST-ID LIST-UNSUBSCRIBE)])"


def _folder(server, flag: str) -> str | None:
    """The folder with an IMAP special-use flag such as ``\\All``."""
    try:
        typ, data = server.list()
    except Exception:  # noqa: BLE001
        return None
    for raw in data or [] if typ == "OK" else []:
        line = raw.decode("utf-8", "ignore") if isinstance(raw, (bytes, bytearray)) else str(raw)
        m = re.match(r"\((?P<flags>[^)]*)\)\s+\S+\s+(?P<name>.+)$", line)
        if m and flag.lower() in m.group("flags").lower().split():
            return m.group("name").strip().strip('"')
    return None


def _headers(server, folder: str, since: str, limit: int, on_progress):
    """Yield parsed header blocks from ``folder``, newest ``limit`` messages, read-only."""
    from email.parser import BytesHeaderParser
    escaped = folder.replace("\\", "\\\\").replace('"', '\\"')
    typ, _ = server.select(f'"{escaped}"', readonly=True)
    if typ != "OK":
        return
    typ, data = server.search(None, f"(SINCE {since})")
    ids = data[0].split()[-limit:] if typ == "OK" and data and data[0] else []
    parser = BytesHeaderParser()
    for i in range(0, len(ids), CHUNK):
        typ, parts = server.fetch(b",".join(ids[i:i + CHUNK]), FIELDS)
        for part in parts or [] if typ == "OK" else []:
            if isinstance(part, tuple) and len(part) > 1:
                yield parser.parsebytes(part[1])
        on_progress(folder, min(i + CHUNK, len(ids)), len(ids))


def read_mailbox(years: float = YEARS, server=None, mine=(), limit: int = MAX_MESSAGES,
                 on_progress=lambda *a: None) -> list:
    """People you write with, from your own mailbox's headers over IMAP.

    Reads Sent for who you write to, then All Mail (Gmail) or the inbox for who writes
    back. Raises ``RuntimeError`` when no mailbox is connected."""
    from openleads.outreach import inbox, providers
    cfg = providers.imap_config()
    own = server is None
    if own:
        if not (cfg.get("host") and cfg.get("user") and cfg.get("password")):
            raise RuntimeError("No mailbox is connected. Run `openleads setup`, or import a "
                               "file: openleads know --import Connections.csv")
        server = providers.connect_imap(cfg)
    try:
        since = inbox._imap_since(int(max(0.1, years) * 365))
        tally = MailTally(set(mine) | {cfg.get("user") or ""})
        sent = providers.find_sent_mailbox(server)
        if not sent:
            raise RuntimeError("Couldn't find the Sent folder in this mailbox, so there's no "
                               "way to tell who you write to.")
        for h in _headers(server, sent, since, limit, on_progress):
            tally.sent(h)
        for h in _headers(server, _folder(server, "\\All") or "INBOX", since, limit, on_progress):
            senders = {a.lower() for _, a in getaddresses(_all(h, "From"))}
            if not senders & tally.mine:               # yours were counted from Sent
                tally.received(h)
        return tally.known()
    finally:
        if own:
            try:
                server.logout()
            except Exception:  # noqa: BLE001
                pass


# --------------------------------------------------------------------------- #
# The map                                                                      #
# --------------------------------------------------------------------------- #
_COLS = ("source", "key", "name", "email", "domain", "company", "company_key", "title", "url",
         "wrote", "heard", "last")


def store(db, source: str, people: list, now: float | None = None) -> int:
    """Replace what ``source`` said before with ``people``. Returns how many were kept."""
    if source not in SOURCES:
        raise ValueError(f"unknown source {source!r}")
    rows = {}
    for k in people:
        if not k.key or (k.email and db.is_suppressed(k.email)):
            continue
        rows[k.key] = (source, k.key, k.name, k.email, k.domain, k.company,
                       company_key(k.company), k.title, k.url, k.wrote, k.heard, k.last)
    marks = ",".join("?" for _ in _COLS)
    with db.atomic() as conn:
        conn.execute("DELETE FROM known WHERE source=?", (source,))
        conn.executemany(f"INSERT INTO known ({', '.join(_COLS)}) VALUES ({marks})",
                         list(rows.values()))
    synced = dict(db.kv_get(SYNCED, {}) or {})
    synced[source] = {"ts": now or time.time(), "people": len(rows)}
    db.kv_set(SYNCED, synced)
    return len(rows)


def forget(db) -> int:
    """Delete the whole map. Your mailbox and files are untouched."""
    n = db.execute("DELETE FROM known").rowcount
    db.kv_set(SYNCED, {})
    return n


def erase(db, email: str) -> int:
    return db.execute("DELETE FROM known WHERE email=? OR key=?", (email, email)).rowcount


def _load(row: dict) -> Known:
    return Known(**{c: row[c] for c in _COLS if c != "company_key"})


def _merge(people: list, one_company: bool = False) -> list:
    """One entry per person, warmest source first; blanks filled from the others.
    ``one_company``: everyone here is at the same company, so a name is one person."""
    out: list = []
    by: dict = {}
    for k in sorted(people, key=strength):
        ids = [("e", k.email)] if k.email else []
        if k.name:
            ids.append(("n", k.name.lower(),
                        "" if one_company else k.domain or company_key(k.company)))
        same = next((by[i] for i in ids if i in by), None)
        if same is None:
            out.append(k)
            same = k
        else:
            for f in ("name", "email", "company", "title", "url"):
                if not getattr(same, f):
                    setattr(same, f, getattr(k, f))
        for i in ids:
            by.setdefault(i, same)
    return out


class Map:
    """The map in memory, for asking about many companies at once."""

    def __init__(self, db) -> None:
        self.by_domain: dict = {}
        self.by_company: dict = {}
        self.by_compact: dict = {}
        self.size = 0
        for row in db.query(f"SELECT {', '.join(_COLS)} FROM known"):
            k = _load(row)
            self.size += 1
            labels = k.domain.split(".") if k.domain else []
            for i in range(max(0, len(labels) - 1)):    # eu.acme.com is found under acme.com
                self.by_domain.setdefault(".".join(labels[i:]), []).append(k)
            if row["company_key"]:
                self.by_company.setdefault(row["company_key"], []).append(k)
                compact = re.sub(r"[^a-z0-9]", "", row["company_key"])
                self.by_compact.setdefault(compact, []).append(k)

    def at(self, domain: str = "", company: str = "") -> list:
        """Who you know at a company: by its domain (and subdomains), its exact name, or a
        website that is the name (marked ``by_site_name``)."""
        from openleads.emails.permute import is_free_provider
        domain = (domain or "").lower().strip()
        found = []
        if domain and not is_free_provider(domain):
            found += self.by_domain.get(domain, [])
        key = company_key(company)
        if key:
            seen = {(k.source, k.key) for k in found}
            # Someone whose address is at another company isn't at this one, whatever the
            # card says: the address is newer than the card more often than not.
            found += [k for k in self.by_company.get(key, []) if (k.source, k.key) not in seen
                      and (not domain or not k.domain or k.domain == domain)]
        people = [_load(asdict(k)) for k in found]
        name = "" if is_free_provider(domain) else site_name(domain)
        if len(name) > 2:
            seen = {(k.source, k.key) for k in found}
            for k in self.by_compact.get(name, []):
                if (k.source, k.key) not in seen and not k.domain:
                    people.append(_load(asdict(k)))
                    people[-1].by_site_name = True
        return _merge(people, one_company=True)


def at(db, domain: str = "", company: str = "") -> list:
    """Who you know at one company, warmest first. Uses the saved company's name too."""
    if domain and not company:
        acc = db.query_one("SELECT name FROM accounts WHERE domain=?", (domain.lower(),))
        company = (acc or {}).get("name") or ""
    return Map(db).at(domain, company)


def search(db, text: str, limit: int = 20) -> list:
    """People you know by name or company, for "who do I know called ..."."""
    like = "%" + re.sub(r"([%_\\])", r"\\\1", (text or "").strip()) + "%"
    rows = db.query(f"SELECT {', '.join(_COLS)} FROM known WHERE name LIKE ? ESCAPE '\\' "
                    "OR company LIKE ? ESCAPE '\\' OR domain LIKE ? ESCAPE '\\'",
                    (like, like, like))
    return _merge([_load(r) for r in rows])[:limit]


def warm(db, limit: int = 200) -> list:
    """Your saved companies where you already know someone, warmest first:
    ``[{"domain", "name", "people": [Known]}]``."""
    m = Map(db)
    if not m.size:
        return []
    out = []
    for a in db.query("SELECT domain, name FROM accounts"):
        people = m.at(a["domain"], a["name"])
        if people:
            out.append({"domain": a["domain"], "name": a["name"] or a["domain"],
                        "people": people})
    out.sort(key=lambda c: strength(c["people"][0]))
    return out[:limit]


def among(db, leads) -> list:
    """The same, for leads just found (dicts or :class:`~openleads.models.Lead`)."""
    m = Map(db)
    if not m.size:
        return []
    out: dict = {}
    for ld in leads:
        get = ld.get if isinstance(ld, dict) else lambda f, d="", _ld=ld: getattr(_ld, f, d)
        email = get("email", "") or ""
        domain = (get("domain", "") or _domain(email)).lower()
        name = get("organization", "") or ""
        key = domain or company_key(name)
        if key and key not in out:
            people = m.at(domain, name)
            if people:
                out[key] = {"domain": domain, "name": name or domain, "people": people}
    return sorted(out.values(), key=lambda c: strength(c["people"][0]))


def summary(db) -> dict:
    """What the map holds and when each source was last read."""
    synced = db.kv_get(SYNCED, {}) or {}
    return {"people": int(db.scalar("SELECT COUNT(*) FROM known", default=0) or 0),
            "sources": {s: synced[s] for s in SOURCES if s in synced}}


def line(company: dict) -> str:
    """"Acme: Dana Kim (12 emails between you, last in Mar 2026) and 2 more"."""
    first, rest = company["people"][0], len(company["people"]) - 1
    who = first.name or first.email
    return f"{company['name']}: {who} ({how(first)})" + (f" and {rest} more" if rest else "")


def intro(k: Known, company: str, pitch: str = "", sender: str = "") -> dict:
    """A short note asking someone you know to point you to the right person.

    Only says what is known: their name, the company, and what you offer if you've
    written it down. Edit it; you know them, this doesn't."""
    first = (k.name or "").split()[0] if k.name else "there"
    about = re.sub(r"\s+", " ", pitch or "").strip().rstrip(".")
    if about and len(about) <= 140:
        why = f"I'm working on something I think could help {company}: {about}."
    else:
        why = f"I'm trying to reach the right person at {company}."
    body = (f"Hi {first},\n\nHope you're well. {why}\n\nWho there would you talk to first? A "
            "name is plenty, and if you'd rather not, no problem at all.\n\n"
            f"{(sender or '').strip()}").rstrip()
    return {"to": k.email, "subject": f"Who should I talk to at {company}?", "body": body}
