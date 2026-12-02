"""
outreach.txt: how a company wants to be contacted, and what it's shopping for.

A company publishes ``https://<domain>/.well-known/outreach.txt``::

    Policy: ask-first
    Contact: mailto:vendors@example.com
    Wanted: payroll software, SOC 2 auditors
    Unwanted: SEO, lead generation
    Frequency: 1/quarter
    Expires: 2027-12-31

and OpenLeads follows it before any cold email goes out. The spec is
``docs/outreach-txt.md``. This module has four parts:

* :func:`parse` turns the text into an :class:`OutreachTxt` (pure);
* :func:`decide` applies the sender rules to one email (pure);
* :func:`lookup` fetches and caches a domain's file (network);
* :func:`check_send` is what :func:`openleads.outreach.sender.send_drafts` calls:
  lookup, count recent sends to the domain, decide.

Plus :func:`render` (the generator behind ``openleads outreach-txt new``) and
:func:`explain` (plain-English lines for ``check``).

A lookup that fails (timeout, server error) counts as "no file" for that send and is
tried again next time; a 404 or an HTML page is remembered as "no file" for a few days.
"""
from __future__ import annotations

import re
import time
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone

VERSION = "draft-1"
SPEC_URL = "samyrrrrrr990.github.io/openleads/outreach-txt"
PATHS = ("/.well-known/outreach.txt", "/outreach.txt")
MAX_BYTES = 32 * 1024
POLICIES = ("open", "ask-first", "no-cold-email")
PERIODS = {"day": 1, "week": 7, "month": 30, "quarter": 91, "year": 365}
KNOWN = ("policy", "contact", "wanted", "unwanted", "frequency", "agent", "expires", "canonical")
SINGLE = ("policy", "frequency", "expires")
WARM_STAGES = frozenset({"replied", "interested", "meeting", "customer"})
CACHE_NS = "outreach"
TIMEOUT = 4
# A frequency hold is the only temporary one; the sequence runner and the approval
# queue look for this phrase to keep the email waiting instead of dropping it.
TEMPORARY_MARK = "try again after"

_FREQ_RE = re.compile(r"^\s*(\d{1,4})\s*/\s*([a-z]+)\s*$", re.IGNORECASE)
_EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
_WORD_RE = re.compile(r"[a-z0-9]+")


class NotThere(Exception):
    """The server answered, and there's no file at that path (404, 410, HTML...)."""


class Unreachable(Exception):
    """The site couldn't be asked (timeout, DNS, TLS, a server error). Only raised by
    ``lookup(strict=True)``; sending treats it as "no file this time"."""


# --- the parsed file -------------------------------------------------------------- #
@dataclass
class OutreachTxt:
    domain: str = ""
    url: str = ""
    policy: str = ""                       # "" = not stated, which means open
    contacts: list = field(default_factory=list)
    wanted: list = field(default_factory=list)
    unwanted: list = field(default_factory=list)
    frequency: tuple | None = None         # (n, period)
    agents: list = field(default_factory=list)
    expires: str = ""
    canonical: list = field(default_factory=list)
    errors: list = field(default_factory=list)
    warnings: list = field(default_factory=list)

    @property
    def effective_policy(self) -> str:
        return self.policy or "open"

    @property
    def mailto_contacts(self) -> list:
        return [c[7:].lower() for c in self.contacts if c.lower().startswith("mailto:")]

    @property
    def web_contacts(self) -> list:
        return [c for c in self.contacts if c.lower().startswith("https://")]

    def expires_ts(self) -> float | None:
        return _parse_when(self.expires)

    def is_stale(self, now: float | None = None) -> bool:
        ts = self.expires_ts()
        return ts is not None and ts < (time.time() if now is None else now)

    def to_dict(self, now: float | None = None) -> dict:
        return {
            "domain": self.domain, "url": self.url, "policy": self.effective_policy,
            "stated_policy": self.policy, "contacts": list(self.contacts),
            "wanted": list(self.wanted), "unwanted": list(self.unwanted),
            "frequency": f"{self.frequency[0]}/{self.frequency[1]}" if self.frequency else "",
            "agents": list(self.agents), "expires": self.expires,
            "canonical": list(self.canonical), "stale": self.is_stale(now),
            "errors": list(self.errors), "warnings": list(self.warnings),
        }

    def summary(self, now: float | None = None) -> dict:
        """The part a lead carries: what a sender needs, without parse diagnostics."""
        d = self.to_dict(now)
        return {k: d[k] for k in ("url", "policy", "contacts", "wanted", "unwanted",
                                  "frequency", "agents", "expires", "stale") if d[k] or k in
                ("policy", "stale")}

    @classmethod
    def from_dict(cls, d: dict) -> OutreachTxt:
        freq = _parse_frequency(d.get("frequency") or "")
        url = d.get("url", "")
        domain = d.get("domain", "") or (urllib.parse.urlsplit(url).hostname or "")
        return cls(domain=domain, url=url,
                   policy=d.get("stated_policy", d.get("policy", "")) or "",
                   contacts=list(d.get("contacts") or []), wanted=list(d.get("wanted") or []),
                   unwanted=list(d.get("unwanted") or []), frequency=freq,
                   agents=list(d.get("agents") or []), expires=d.get("expires") or "",
                   canonical=list(d.get("canonical") or []),
                   errors=list(d.get("errors") or []), warnings=list(d.get("warnings") or []))


# --- parsing ------------------------------------------------------------------------ #
def _parse_when(value: str) -> float | None:
    v = (value or "").strip()
    if not v:
        return None
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}", v):
        try:
            d = datetime.strptime(v, "%Y-%m-%d").replace(tzinfo=timezone.utc)
        except ValueError:
            return None
        return (d + timedelta(days=1)).timestamp()        # valid through that whole day
    try:
        d = datetime.fromisoformat(v.replace("Z", "+00:00").replace("z", "+00:00"))
    except ValueError:
        return None
    if d.tzinfo is None:
        d = d.replace(tzinfo=timezone.utc)
    return d.timestamp()


def _parse_frequency(value: str) -> tuple | None:
    m = _FREQ_RE.match(value or "")
    if not m:
        return None
    n, period = int(m.group(1)), m.group(2).lower().rstrip("s")
    if n < 1 or period not in PERIODS:
        return None
    return n, period


def _split_topics(value: str) -> list:
    return [t.strip() for t in value.split(",") if t.strip()]


def _contact(value: str) -> str | None:
    v = value.strip()
    low = v.lower()
    if low.startswith("mailto:"):
        addr = urllib.parse.unquote(v[7:]).split("?", 1)[0].strip()
        return f"mailto:{addr.lower()}" if _EMAIL_RE.match(addr) else None
    if low.startswith("https://") and urllib.parse.urlsplit(v).hostname:
        return v
    return None


def _looks_like_html(text: str) -> bool:
    head = text.lstrip()[:512].lower()
    return head.startswith("<") or "<html" in head or "<!doctype" in head


def parse(text: str, domain: str = "", url: str = "") -> OutreachTxt | None:
    """Read an outreach.txt. Returns None when ``text`` isn't one (HTML, empty,
    too big, or no field this version knows)."""
    if not text or len(text.encode("utf-8", "ignore")) > MAX_BYTES or _looks_like_html(text):
        return None
    f = OutreachTxt(domain=(domain or "").lower(), url=url)
    seen: dict = {}
    recognised = 0
    for n, raw in enumerate(text.splitlines(), 1):
        line = raw.strip().lstrip("﻿")
        if not line or line.startswith("#"):
            continue
        if ":" not in line:
            f.errors.append(f"line {n}: no 'Name: value' here, so it was skipped")
            continue
        name, value = line.split(":", 1)
        key, value = name.strip().lower(), value.strip()
        if key not in KNOWN:
            continue                                    # a later version's field
        recognised += 1
        label = key.capitalize()
        if key in SINGLE and seen.get(key):
            f.warnings.append(f"line {n}: {label} appears more than once; the first one counts")
            continue
        if key == "policy":
            v = value.lower()
            if v in POLICIES:
                f.policy, seen[key] = v, True
            else:
                f.errors.append(f"line {n}: Policy must be open, ask-first or no-cold-email")
        elif key == "contact":
            c = _contact(value)
            if c:
                f.contacts.append(c)
            else:
                f.errors.append(f"line {n}: Contact must be a mailto: address or an https: page")
        elif key == "wanted":
            f.wanted.extend(_split_topics(value))
        elif key == "unwanted":
            f.unwanted.extend(_split_topics(value))
        elif key == "frequency":
            freq = _parse_frequency(value)
            if freq:
                f.frequency, seen[key] = freq, True
            else:
                f.errors.append(f"line {n}: Frequency looks like 1/quarter "
                                "(day, week, month, quarter or year)")
        elif key == "agent":
            if value.lower().startswith("https://") and urllib.parse.urlsplit(value).hostname:
                f.agents.append(value)
            else:
                f.errors.append(f"line {n}: Agent must be an https: address")
        elif key == "expires":
            if _parse_when(value) is not None:
                f.expires, seen[key] = value, True
            else:
                f.errors.append(f"line {n}: Expires must be a date like 2027-12-31")
        elif key == "canonical":
            if value.lower().startswith("https://"):
                f.canonical.append(value)
            else:
                f.errors.append(f"line {n}: Canonical must be an https: address")
    if not recognised:
        return None
    if not f.expires:
        f.warnings.append("no Expires date: add one so senders know the file is current")
    if f.canonical and url and url not in f.canonical:
        f.warnings.append("Canonical doesn't list the address this file was read from")
    return f


# --- topics -------------------------------------------------------------------------- #
def _words(text: str) -> list:
    out = []
    for w in _WORD_RE.findall((text or "").lower()):
        if len(w) > 3 and w.endswith("s") and not w.endswith("ss"):
            w = w[:-1]
        out.append(w)
    return out


def topics_in(topics, text: str) -> list:
    """The topics whose words appear together, in order, in ``text``."""
    words = _words(text)
    hits = []
    for topic in topics or []:
        t = _words(topic)
        if not t:
            continue
        k = len(t)
        if any(words[i:i + k] == t for i in range(len(words) - k + 1)):
            hits.append(topic)
    return hits


def wanted_matches(f: OutreachTxt | None, text: str, now: float | None = None) -> list:
    """What the company said it wants that ``text`` (your pitch) offers. A stale
    file can't say yes, so it never matches."""
    if f is None or f.is_stale(now):
        return []
    return topics_in(f.wanted, text)


# --- the sender rules ------------------------------------------------------------------ #
def is_cold(lead: dict | None) -> bool:
    """Cold: they haven't written to you and aren't your customer."""
    lead = lead or {}
    if (lead.get("status") or "") == "replied":
        return False
    return (lead.get("stage") or "") not in WARM_STAGES


@dataclass
class Decision:
    action: str = "send"          # send | hold
    rule: str = ""                # "", warm, policy, contact, unwanted, frequency
    reason: str = ""
    temporary: bool = False
    suggest: str = ""             # the address or page the company asked for

    def to_dict(self) -> dict:
        return {"action": self.action, "rule": self.rule, "reason": self.reason,
                "temporary": self.temporary, "suggest": self.suggest}


def _day(ts: float) -> str:
    d = datetime.fromtimestamp(ts)
    return f"{d.day} {d.strftime('%b')}"


def decide(f: OutreachTxt | None, *, to: str, text: str = "", step: int = 1,
           lead: dict | None = None, sent_recently: int = 0,
           oldest_recent: float | None = None, now: float | None = None) -> Decision:
    """Apply the outreach.txt rules to one email. ``text`` is what it says (subject,
    body, and your pitch); ``sent_recently`` is how many cold emails went to this
    domain within the file's frequency period, the oldest at ``oldest_recent``."""
    if f is None:
        return Decision()
    if not is_cold(lead):
        return Decision(rule="warm")
    who = f"{f.domain}'s outreach.txt" if f.domain else "the company's outreach.txt"
    to = (to or "").lower().strip()
    if f.policy == "no-cold-email":
        return Decision("hold", "policy", f"{who} says no cold email")
    if f.contacts:
        mails = f.mailto_contacts
        if mails and to not in mails:
            return Decision("hold", "contact",
                            f"{who} asks for cold email to go to {mails[0]}", suggest=mails[0])
        if not mails:
            page = f.web_contacts[0]
            return Decision("hold", "contact", f"{who} asks vendors to use {page}",
                            suggest=page)
    bad = topics_in(f.unwanted, text)
    if bad:
        return Decision("hold", "unwanted", f"{who} lists {', '.join(bad)} as unwanted")
    if f.policy == "ask-first" and int(step or 1) > 1:
        return Decision("hold", "policy",
                        f"{who} asks first: no follow-ups until they reply")
    if f.frequency and sent_recently >= f.frequency[0]:
        n, period = f.frequency
        noun = "email" if n == 1 else "emails"
        reason = f"{who} allows {n} {noun} per {period}"
        if oldest_recent:
            nxt = oldest_recent + PERIODS[period] * 86400
            reason += f"; {TEMPORARY_MARK} {_day(nxt)}"
        else:
            reason += f"; {TEMPORARY_MARK} the period ends"
        return Decision("hold", "frequency", reason, temporary=True)
    return Decision()


def held_kind(detail: str) -> str | None:
    """For a send result's ``detail``: ``temporary``, ``lasting`` or None when it
    isn't an outreach.txt hold."""
    d = detail or ""
    if not d.startswith("held: ") or "outreach.txt" not in d:
        return None
    return "temporary" if TEMPORARY_MARK in d else "lasting"


# --- fetching ---------------------------------------------------------------------------- #
def _same_site(domain: str, url: str) -> bool:
    parts = urllib.parse.urlsplit(url)
    if parts.scheme != "https" or not parts.hostname:
        return False
    host, dom = parts.hostname.lower(), (domain or "").lower()
    bare = dom[4:] if dom.startswith("www.") else dom
    return host in (bare, "www." + bare)


class _SameSiteRedirect(urllib.request.HTTPRedirectHandler):
    def __init__(self, domain: str):
        self.domain = domain

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if not _same_site(self.domain, newurl):
            raise NotThere(f"redirects off the domain ({newurl})")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def _open(url: str, timeout: float) -> str:
    """One GET. Returns the text, raises :class:`NotThere` when the server says
    there's no file, and lets network errors through."""
    from openleads._http import USER_AGENT
    domain = urllib.parse.urlsplit(url).hostname or ""
    opener = urllib.request.build_opener(_SameSiteRedirect(domain))
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT,
                                               "Accept": "text/plain"})
    try:
        with opener.open(req, timeout=timeout) as r:
            ctype = (r.headers.get("Content-Type") or "").lower()
            if "html" in ctype:
                raise NotThere("served as HTML")
            data = r.read(MAX_BYTES + 1)
    except urllib.error.HTTPError as e:
        if e.code in (404, 410, 403, 401, 400):
            raise NotThere(f"HTTP {e.code}") from None
        raise
    if len(data) > MAX_BYTES:
        raise NotThere("bigger than 32 KiB")
    return data.decode("utf-8", "replace")


def _probable_domain(domain: str) -> bool:
    from openleads.emails.permute import is_free_provider, is_probable_domain
    return bool(domain) and is_probable_domain(domain) and not is_free_provider(domain)


def lookup(domain: str, cache=None, timeout: float = TIMEOUT,
           refresh: bool = False, strict: bool = False) -> OutreachTxt | None:
    """The outreach.txt for ``domain``, or None. Cached (a miss too) in the
    ``outreach`` namespace; a network failure isn't cached. ``strict`` raises
    :class:`Unreachable` on a network failure instead of answering None."""
    domain = (domain or "").strip().lower().rstrip(".")
    if not _probable_domain(domain):
        return None
    if cache is not None and not refresh:
        hit = cache.get(CACHE_NS, domain)
        if hit is not None:
            return OutreachTxt.from_dict(hit) if hit.get("found") else None
    found = None
    for path in PATHS:
        url = f"https://{domain}{path}"
        try:
            text = _open(url, timeout)
        except NotThere:
            continue
        except Exception as e:  # noqa: BLE001 — offline or slow: say nothing, try next time
            if strict:
                raise Unreachable(_why(e)) from None
            if cache is not None:
                stale = cache.get(CACHE_NS, domain, max_stale=30 * 86400)
                if stale and stale.get("found"):
                    return OutreachTxt.from_dict(stale)
            return None
        found = parse(text, domain=domain, url=url)
        if found is not None:
            break
    if cache is not None:
        cache.set(CACHE_NS, domain, {**found.to_dict(), "found": True} if found
                  else {"found": False})
    return found


def _why(e: Exception) -> str:
    """A network failure in a few plain words."""
    import socket
    import ssl
    if isinstance(e, urllib.error.HTTPError):
        return f"the server answered {e.code}"
    reason = getattr(e, "reason", None) or e
    if isinstance(reason, socket.gaierror):
        return "the domain doesn't resolve"
    if isinstance(reason, ssl.SSLError):
        return "its HTTPS certificate didn't check out"
    if isinstance(reason, ConnectionRefusedError):
        return "the connection was refused"
    text = str(reason) or type(reason).__name__
    return "timed out" if "timed out" in text.lower() else text


def domain_of(email: str) -> str:
    return (email or "").rsplit("@", 1)[-1].lower().strip() if "@" in (email or "") else ""


def recent_sends(db, domain: str, period: str, now: float | None = None) -> tuple:
    """``(count, oldest_ts)`` of emails sent to ``@domain`` in the last period."""
    now = time.time() if now is None else now
    since = now - PERIODS[period] * 86400
    rows = db.query("SELECT ts FROM touches WHERE status='sent' AND ts >= ? "
                    "AND lower(email) LIKE ?", (since, f"%@{domain}"))
    ts = [r["ts"] for r in rows]
    return len(ts), (min(ts) if ts else None)


def check_send(db, draft, step: int = 1, cache=None, now: float | None = None,
               pitch: str | None = None, already: int = 0) -> Decision:
    """Everything :func:`send_drafts` needs for one draft: look up the file for the
    recipient's domain, count recent sends there, and decide. ``already`` counts
    emails earlier in the same batch that a preview would have sent."""
    to = (draft.email or "").lower().strip()
    f = lookup(domain_of(to), cache=cache)
    if f is None:
        return Decision()
    if pitch is None:
        from openleads import settings
        pitch = str(settings.get("sender_context") or "")
    count, oldest = (0, None)
    if f.frequency:
        count, oldest = recent_sends(db, f.domain, f.frequency[1], now)
        if already:
            count += already
            oldest = oldest or (time.time() if now is None else now)
    text = "\n".join((draft.subject or "", draft.body or "", pitch or ""))
    return decide(f, to=to, text=text, step=step, lead=db.get_lead(to),
                  sent_recently=count, oldest_recent=oldest, now=now)


def report(f: OutreachTxt | None, domain: str = "", *, db=None, to: str = "",
           message: str = "", step: int = 1, now: float | None = None) -> dict:
    """One JSON answer for the CLI, the MCP tool and the web API: what the file says,
    in plain English, and (given ``to``) what would happen to an email there."""
    now = time.time() if now is None else now
    if f is None:
        out = {"domain": domain, "found": False,
               "explain": ["No outreach.txt: cold email follows your own settings."]}
        if to:
            out["decision"] = Decision().to_dict()
        return out
    out = {**f.to_dict(now), "found": True, "explain": explain(f, now)}
    if to:
        count, oldest = (0, None)
        if db is not None and f.frequency:
            count, oldest = recent_sends(db, f.domain, f.frequency[1], now)
        lead = db.get_lead(to) if db is not None else None
        out["decision"] = decide(f, to=to, text=message, step=step, lead=lead,
                                 sent_recently=count, oldest_recent=oldest, now=now).to_dict()
    return out


def remember(db, domain: str, f: OutreachTxt | None) -> int:
    """Save a fresh reading for ``domain`` in the workspace: on its account, on every
    contact there (what the writer reads), and in their fit scores. ``None`` clears
    an old reading. Returns how many contacts it touched."""
    import json
    domain = (domain or "").lower().strip()
    if not domain:
        return 0
    summary = f.summary() if f is not None else {}
    db.execute("UPDATE accounts SET outreach=?, updated=? WHERE domain=?",
               (json.dumps(summary, sort_keys=True) if summary else "", time.time(), domain))
    rows = db.query("SELECT email, data FROM leads WHERE domain=?", (domain,))
    changed = []
    for r in rows:
        try:
            data = json.loads(r["data"] or "{}")
        except ValueError:
            data = {}
        if (data.get("outreach") or {}) == summary:
            continue
        if summary:
            data["outreach"] = summary
        else:
            data.pop("outreach", None)
        db.execute("UPDATE leads SET data=? WHERE email=?", (json.dumps(data), r["email"]))
        changed.append(r["email"])
    if rows:
        from openleads.workspace import scoring
        scoring.rescore(db, [r["email"] for r in rows])
    return len(changed)


def prefetch(domains, cache=None, workers: int = 8) -> None:
    """Look up several domains at once, so a batch doesn't wait on them one by one."""
    todo = sorted({d for d in domains if _probable_domain(d)})
    if cache is not None:
        todo = [d for d in todo if cache.get(CACHE_NS, d) is None]
    if len(todo) < 2:
        return
    from concurrent.futures import ThreadPoolExecutor
    with ThreadPoolExecutor(max_workers=min(workers, len(todo))) as pool:
        list(pool.map(lambda d: lookup(d, cache=cache), todo))


# --- the generator and plain-English explanations ------------------------------------------- #
def render(fields: dict, now: float | None = None) -> str:
    """Write an outreach.txt from ``fields`` (policy, contacts, wanted, unwanted,
    frequency, agents, expires, domain). Raises ValueError on a bad value."""
    lines = []
    domain = (fields.get("domain") or "").strip().lower()
    if domain:
        lines.append(f"# https://{domain}/.well-known/outreach.txt")
    lines.append(f"# Spec: {SPEC_URL}")
    policy = (fields.get("policy") or "").strip().lower()
    if policy:
        if policy not in POLICIES:
            raise ValueError("policy must be open, ask-first or no-cold-email")
        lines.append(f"Policy: {policy}")
    for c in fields.get("contacts") or []:
        c = c.strip()
        if not c:
            continue
        uri = c if c.lower().startswith(("mailto:", "https://")) else (
            f"mailto:{c}" if "@" in c else c)
        if not _contact(uri):
            raise ValueError(f"contact {c!r} isn't an email address or an https: page")
        lines.append(f"Contact: {_contact(uri)}")
    for key, label in (("wanted", "Wanted"), ("unwanted", "Unwanted")):
        topics = fields.get(key) or []
        if isinstance(topics, str):
            topics = _split_topics(topics)
        topics = [t.strip() for t in topics if t.strip()]
        if topics:
            lines.append(f"{label}: {', '.join(topics)}")
    freq = (fields.get("frequency") or "").strip()
    if freq:
        if not _parse_frequency(freq):
            raise ValueError("frequency looks like 1/quarter")
        n, period = _parse_frequency(freq)
        lines.append(f"Frequency: {n}/{period}")
    for a in fields.get("agents") or []:
        if a.strip():
            if not a.lower().startswith("https://"):
                raise ValueError("agent must be an https: address")
            lines.append(f"Agent: {a.strip()}")
    expires = (fields.get("expires") or "").strip()
    if not expires:
        base = datetime.fromtimestamp(time.time() if now is None else now, tz=timezone.utc)
        try:
            expires = base.replace(year=base.year + 1).strftime("%Y-%m-%d")
        except ValueError:                                  # 29 February
            expires = (base + timedelta(days=365)).strftime("%Y-%m-%d")
    if _parse_when(expires) is None:
        raise ValueError("expires must be a date like 2027-12-31")
    lines.append(f"Expires: {expires}")
    return "\n".join(lines) + "\n"


def explain(f: OutreachTxt, now: float | None = None) -> list:
    """What the file asks of a sender, one plain sentence per rule."""
    out = []
    policy = f.effective_policy
    if policy == "no-cold-email":
        out.append("No cold email to anyone at this domain. OpenLeads won't send one.")
    elif policy == "ask-first":
        out.append("Ask first: one short email to each person, and no follow-ups until "
                   "they reply.")
    else:
        out.append("Cold email is welcome." if f.policy else
                   "No Policy line, so cold email is treated as welcome.")
    if f.mailto_contacts:
        out.append(f"Cold email goes to {', '.join(f.mailto_contacts)}, not to people's own "
                   "addresses.")
    elif f.web_contacts:
        out.append(f"Use {f.web_contacts[0]} instead of email.")
    if f.wanted:
        if f.is_stale(now):
            out.append("Wanted is ignored: the file has expired.")
        else:
            out.append(f"Looking for: {', '.join(f.wanted)}.")
    if f.unwanted:
        out.append(f"Don't pitch: {', '.join(f.unwanted)}.")
    if f.frequency:
        n, period = f.frequency
        out.append(f"At most {n} cold {'email' if n == 1 else 'emails'} per {period} from "
                   "one sender, across the whole domain.")
    if f.agents:
        out.append(f"An agent answers at {f.agents[0]}.")
    if f.expires:
        out.append(("Expired on " if f.is_stale(now) else "Current until ") + f.expires + ".")
    return out
