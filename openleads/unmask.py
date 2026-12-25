"""
What's behind a cold email you received: the tool that sent it, what it tracks, and how
to get off the list.

``openleads unmask message.eml`` reads one message on your computer. It never opens a
link or loads an image, because that is exactly what a tracker is waiting for. Unless
you pass ``--offline`` it makes two kinds of lookup, both about domains and neither with
your address in it:

* the public DNS record of the hosts the links go through. A "custom tracking domain"
  like ``go.acme.com`` has to point at the vendor's servers, and that record says whose;
* the registration date of the sending domain (RDAP, the successor to WHOIS).

Every finding says what it rests on. The rules are data (``senders.json``) with a source
for each, and the page at ``site/unmask`` runs the same ones in the browser.
"""
from __future__ import annotations

import email
import html as ihtml
import json
import re
import urllib.parse
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from email.header import decode_header, make_header
from functools import lru_cache
from pathlib import Path

DNS = "https://dns.google/resolve?name={name}&type=CNAME"
RDAP = "https://rdap.org/domain/{name}"
MAX_HOSTS = 12
YOUNG = 180                       # days: a sending domain younger than this is worth saying
KINDS = {"sales": "cold email tool", "crm": "CRM", "tracker": "open and click tracker",
         "newsletter": "newsletter tool", "delivery": "delivery service"}
_ORDER = list(KINDS)

_LINK = re.compile(r"""<a\b[^>]*?\bhref\s*=\s*(?:"([^"]*)"|'([^']*)')[^>]*>(.*?)</a\s*>""", re.I | re.S)
_IMG = re.compile(r"<img\b[^>]*>", re.I)
_ATTR = r"""\b{}\s*=\s*(?:"([^"]*)"|'([^']*)'|([^\s>]+))"""
_TAG = re.compile(r"<[^>]+>")
_HIDDEN = re.compile(r"display\s*:\s*none|visibility\s*:\s*hidden|(?:^|[;\s\"'])(?:width|height)\s*:\s*[01](?:px)?\s*(?:;|$|!)",
                     re.I)
_URL = re.compile(r"https?://[^\s<>\"')\]]+", re.I)
_DOMAIN = re.compile(r"\b(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,}\b", re.I)
_MERGE = re.compile(r"\{\{\s*[A-Za-z_][\w .|]{0,40}\}\}|\{(?:first|last|company|full)[ _]?name\}|"
                    r"\[(?:first|last|company)[ _]?name\]|%(?:first|last|company)_?name%", re.I)
_REPLY = re.compile(r"^\s*(?:re|fwd?|aw|sv)\s*:", re.I)
_UNSUB = re.compile(r"unsubscribe|opt[ -]?out|stop (?:receiving|emailing)|remove (?:me|yourself)|not interested", re.I)
_ZW = re.compile("(?<=[A-Za-z])[\u200b\u200c\u200d\u2060\ufeff]+(?=[A-Za-z])")
_TWO_PART = {"co", "com", "org", "net", "ac", "gov", "edu"}


@dataclass
class Tool:
    name: str
    kind: str
    why: str
    sure: bool = True
    source: str = ""


@dataclass
class Report:
    sender: str = ""
    sender_name: str = ""
    domain: str = ""
    subject: str = ""
    tools: list = field(default_factory=list)
    pixels: list = field(default_factory=list)      # hosts of images only a tracker needs
    tracked_links: int = 0
    links: int = 0
    through: list = field(default_factory=list)     # hosts the tracked links pass first
    tells: list = field(default_factory=list)
    unsubscribe: str = ""                           # "one-click" | "header" | "in the text" | ""
    unsubscribe_to: str = ""
    auth: dict = field(default_factory=dict)
    registered: str = ""
    looked_up: list = field(default_factory=list)
    error: str = ""

    def to_dict(self) -> dict:
        return asdict(self)


@lru_cache(maxsize=1)
def rules() -> dict:
    return json.loads((Path(__file__).with_name("senders.json")).read_text(encoding="utf-8"))


# --- small parsers (pure) ----------------------------------------------------------------- #

def host(url: str) -> str:
    try:
        return (urllib.parse.urlsplit(url.strip()).hostname or "").lower().rstrip(".")
    except ValueError:
        return ""


def root(name: str) -> str:
    """``mail.acme.co.uk`` -> ``acme.co.uk``."""
    parts = (name or "").lower().strip(".").split(".")
    if len(parts) > 2 and len(parts[-1]) == 2 and parts[-2] in _TWO_PART:
        return ".".join(parts[-3:])
    return ".".join(parts[-2:])


def on(name: str, domains) -> bool:
    return any(name == d or name.endswith("." + d) for d in domains or ())


def _attr(tag: str, name: str) -> str:
    m = re.search(_ATTR.format(name), tag, re.I)
    return ihtml.unescape(next((g for g in m.groups() if g is not None), "")) if m else ""


def _words(value) -> str:
    try:
        return " ".join(str(make_header(decode_header(value or ""))).split())
    except (LookupError, UnicodeError, ValueError):
        return " ".join(str(value or "").split())


def address(value) -> tuple:
    """``(name, address)`` of a From or Reply-To header. The name is decoded after the header
    is split, so a name like "[Acme] Sales" can't be taken for part of the address."""
    raw = " ".join(str(value or "").split())
    m = re.search(r"<\s*([^<>\s]+@[^<>\s]+)\s*>\s*$", raw) or re.search(r"<\s*([^<>\s]+@[^<>\s]+)\s*>", _words(raw))
    if m:
        return re.sub(r"\\(.)", r"\1", _words(m.string[:m.start()]).strip().strip('"')).strip(), m.group(1)
    name, addr = email.utils.parseaddr(raw)
    return _words(name), addr


def bodies(msg) -> tuple:
    """``(html, text)`` of a message."""
    html, text = "", ""
    for part in msg.walk():
        kind = part.get_content_type()
        if part.is_multipart() or kind not in ("text/html", "text/plain") or part.get_filename():
            continue
        raw = part.get_payload(decode=True) or b""
        try:
            body = raw.decode(part.get_content_charset() or "utf-8", "replace")
        except LookupError:
            body = raw.decode("utf-8", "replace")
        if kind == "text/html":
            html += body
        else:
            text += body
    return html, text


def _is_pixel(tag: str) -> bool:
    small = [_attr(tag, a).strip().lower().replace("px", "") for a in ("width", "height")]
    return any(v in ("0", "1") for v in small) or bool(_HIDDEN.search(_attr(tag, "style")))


# --- the report ---------------------------------------------------------------------------- #

def _add(rep: Report, rule: dict, why: str) -> None:
    if all(t.name != rule["name"] for t in rep.tools):
        rep.tools.append(Tool(rule["name"], rule["kind"], why, rule.get("sure", True), rule.get("source", "")))


def _rule_for(url: str) -> tuple:
    """``(rule, clue)`` for a link or image URL."""
    h = host(url)
    for rule in rules()["tools"]:
        if h and on(h, rule.get("hosts")):
            return rule, h
        for p in rule.get("paths", ()):
            if re.search(p, url, re.I):
                return rule, h
    return None, ""


def read(raw) -> Report:
    """Everything the message itself shows (pure: no lookups)."""
    if isinstance(raw, str):
        raw = raw.encode("utf-8", "surrogateescape")
    msg = email.message_from_bytes(raw.lstrip())
    rep = Report()
    name, addr = address(msg.get("From"))
    if "@" not in addr:
        rep.error = ("this doesn't look like a whole email. In Gmail open the message, then the three "
                     "dots, then Download message; in Outlook, Save as; in Apple Mail, File, Save As, "
                     "Raw Message Source")
        return rep
    rep.sender, rep.sender_name, rep.domain = addr.lower(), name, root(addr.rsplit("@", 1)[1])
    rep.subject = _words(msg.get("Subject"))
    html, text = bodies(msg)
    seen_text = " ".join(ihtml.unescape(_TAG.sub(" ", re.sub(
        r"<(style|script)\b.*?</\1\s*>", " ", html, flags=re.I | re.S))).split()) or " ".join(text.split())

    links = [(ihtml.unescape(a or b), _TAG.sub(" ", t)) for a, b, t in _LINK.findall(html)]
    if not html:
        links = [(u, u) for u in _URL.findall(text)]
    links = [(u, t) for u, t in links if u.lower().startswith(("http://", "https://"))]
    rep.links = len(links)
    for url, label in links:
        rule, clue = _rule_for(url)
        shown = _DOMAIN.search(ihtml.unescape(label))
        detour = bool(shown) and root(shown.group(0)) != root(host(url)) and "@" not in label
        if rule:
            _add(rep, rule, f"its links go through {clue}")
        if rule or detour:
            rep.tracked_links += 1
            if host(url) not in rep.through:
                rep.through.append(host(url))

    for tag in _IMG.findall(html):
        src = _attr(tag, "src")
        if not src.lower().startswith(("http://", "https://")):
            continue
        rule, clue = _rule_for(src)
        if rule:
            _add(rep, rule, f"it loads an image from {clue}")
        if on(host(src), ("googleusercontent.com",)):
            continue                      # Gmail's own copy of an image, not the sender's
        if (rule or _is_pixel(tag)) and host(src) not in rep.pixels:
            rep.pixels.append(host(src))

    feedback = " ".join((msg.get("Feedback-ID") or "").split())
    carriers = [("Message-ID", root_host(msg.get("Message-ID"))), ("Return-Path", root_host(msg.get("Return-Path")))]
    carriers += [("DKIM signature", d.lower()) for h in msg.get_all("DKIM-Signature", [])
                 for d in re.findall(r"\bd\s*=\s*([\w.-]+)", str(h))]
    for rule in rules()["tools"]:
        head = next((h for h in rule.get("headers", ()) if msg.get(h) is not None), "")
        if head:
            _add(rep, rule, f"it carries the header {head}")
        elif rule.get("feedback") and re.search(rule["feedback"], feedback, re.I):
            _add(rep, rule, "its Feedback-ID header says so")
        else:
            where = next((w for w, d in carriers if d and on(d, rule.get("infra")) and not on(rep.domain, rule["infra"])), "")
            if where:
                _add(rep, rule, f"its {where} is on {next(d for w, d in carriers if w == where and on(d, rule['infra']))}")
    rep.tools.sort(key=lambda t: _ORDER.index(t.kind))

    if _REPLY.match(rep.subject) and not msg.get("In-Reply-To") and not msg.get("References"):
        rep.tells.append(f'The subject starts with "{rep.subject.split(":")[0].strip()}:", but it isn\'t a reply to anything.')
    left = _MERGE.search(rep.subject) or _MERGE.search(seen_text)
    if left:
        rep.tells.append(f"A template field was left unfilled: {left.group(0)}")
    hidden = len(_ZW.findall(html or text))
    if hidden:
        rep.tells.append(f"{hidden} invisible character{'s' if hidden > 1 else ''} inside words, a trick to make "
                         "each copy look different to spam filters.")
    reply_to = address(msg.get("Reply-To"))[1]
    if "@" in reply_to and root(reply_to.rsplit("@", 1)[1]) != rep.domain:
        rep.tells.append(f"Replies go to a different domain: {root(reply_to.rsplit('@', 1)[1])}")
    twin = lookalike(rep.domain, [root(host(u)) for u, _ in links] +
                     [root(d) for d in _DOMAIN.findall(seen_text)])
    if twin:
        rep.tells.append(f"Sent from {rep.domain}, not {twin}. Cold senders use a second domain so "
                         "complaints don't hurt the real one.")

    header = " ".join(str(msg.get("List-Unsubscribe") or "").split())
    if header:
        rep.unsubscribe = "one-click" if msg.get("List-Unsubscribe-Post") else "header"
        to = re.findall(r"<([^>]+)>", header)
        rep.unsubscribe_to = next((t for t in to if t.lower().startswith("mailto:")), to[0] if to else "")
    elif _UNSUB.search(seen_text):
        rep.unsubscribe = "in the text"
    results = " ".join(str(h) for h in msg.get_all("Authentication-Results", []))
    rep.auth = {k: m.group(1).lower() for k in ("spf", "dkim", "dmarc")
                for m in [re.search(rf"\b{k}=(\w+)", results, re.I)] if m}
    return rep


def root_host(value) -> str:
    m = re.search(r"@([\w.-]+)", str(value or ""))
    return m.group(1).lower().rstrip(".") if m else ""


def lookalike(domain: str, others: list) -> str:
    """``getacme.com`` with links to ``acme.com`` -> ``acme.com`` (pure)."""
    stem = re.sub(r"[^a-z0-9]", "", domain.split(".")[0])
    for other in others:
        name = re.sub(r"[^a-z0-9]", "", other.split(".")[0])
        if other != domain and len(name) >= 4 and name in stem:
            return other
    return ""


# --- lookups --------------------------------------------------------------------------------- #

def _json(url: str):
    from openleads._http import get_json
    from openleads.config import api_headers
    return get_json(url, headers=api_headers(), timeout=8, retries=0)


def look_up(rep: Report, hosts: list | None = None, fetch=None, now: datetime | None = None) -> Report:
    """Name the vendor behind each tracking host from its public CNAME record, and date
    the sending domain."""
    from openleads._concurrency import gather
    fetch = fetch or _json
    hosts = [h for h in dict.fromkeys(hosts if hosts is not None else rep.through + rep.pixels) if h][:MAX_HOSTS]
    calls = [lambda h=h: fetch(DNS.format(name=urllib.parse.quote(h))) for h in hosts]
    calls.append(lambda: fetch(RDAP.format(name=urllib.parse.quote(rep.domain))))
    *dns, rdap = gather(calls)
    for h, got in zip(hosts, dns):
        rep.looked_up.append(h)
        targets = [str(a.get("data", "")).rstrip(".").lower() for a in (got or {}).get("Answer") or []
                   if a.get("type") == 5]
        for rule in rules()["tools"]:
            hit = next((t for t in targets if on(t, rule.get("infra")) or on(t, rule.get("hosts"))), "")
            if hit:
                _add(rep, rule, f"{h} is a cover for {hit} (public DNS)")
    born = next((e.get("eventDate", "")[:10] for e in (rdap or {}).get("events") or []
                 if e.get("eventAction") == "registration"), "")
    if re.match(r"\d{4}-\d\d-\d\d$", born):
        rep.registered = born
        age = ((now or datetime.now(timezone.utc)).date() - datetime.strptime(born, "%Y-%m-%d").date()).days
        if 0 <= age < YOUNG:
            rep.tells.append(f"{rep.domain} was registered {age} days ago.")
    rep.tools.sort(key=lambda t: _ORDER.index(t.kind))
    return rep


def link_hosts(raw) -> list:
    """Every host the message links to or loads from, for the DNS check."""
    if isinstance(raw, str):
        raw = raw.encode("utf-8", "surrogateescape")
    html, text = bodies(email.message_from_bytes(raw.lstrip()))
    urls = [ihtml.unescape(a or b) for a, b, _ in _LINK.findall(html)] or _URL.findall(text)
    urls += [_attr(t, "src") for t in _IMG.findall(html)]
    return [h for h in dict.fromkeys(host(u) for u in urls if u.lower().startswith("http")) if h.count(".") >= 2]


def unmask(raw, online: bool = True, fetch=None) -> Report:
    rep = read(raw)
    if online and not rep.error:
        look_up(rep, link_hosts(raw), fetch=fetch)
    return rep


def ask(rep: Report) -> str:
    """A reply that asks where they got your address, and to be deleted."""
    return (f"To: {rep.sender}\nSubject: Re: {_REPLY.sub('', rep.subject).strip()}\n\n"
            "Hi,\n\nWhere did you get my email address? Please tell me the source (the database, list "
            "or page), then delete my details and don't contact me again.\n\n"
            "If GDPR applies to you or to me, this is a request under Articles 15(1)(g) and 17.\n\nThanks")
