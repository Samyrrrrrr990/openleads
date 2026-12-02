"""
New-site signals: a company in your workspace set up a new name on its own domain.

Every HTTPS certificate is written to public Certificate Transparency logs, so a new
``careers.acme.com``, ``shop.acme.com`` or ``eu.acme.com`` shows up there within
hours of being set up, often before anything links to it. This reads the logs through
SSLMate's Cert Spotter API (free, no key) for the domains of workspace companies only:

1. the first look pages through the company's current certificates and records the
   names on them, without signalling anything (a baseline);
2. later looks fetch only certificates issued since (``after=`` the last one seen).
   A name that wasn't there before, from a certificate under a month old, becomes one
   signal per company, linked to the name's crt.sh page.

Infrastructure names (www, mail, staging, internal, CDN, random preview hashes) are
left out, and only names under the company's own domain count. Cert Spotter allows
about ten free lookups an hour, so a run checks a few companies, least recently
checked first, and stops when the limit says so; the next run carries on (a first look
that didn't finish comes first). A first look reads at most 30 pages, so a domain with
thousands of certificates can't hold up everyone else.
"""
from __future__ import annotations

import json
import re
import time
from datetime import datetime, timezone
from urllib.parse import quote

from openleads import signals
from openleads.workspace import activity

API = ("https://api.certspotter.com/v1/issuances?domain={domain}&include_subdomains=true"
       "&expand=dns_names")
EVIDENCE = "https://crt.sh/?q={name}"
STATE = "certs:"
PAGE = 100                 # Cert Spotter's page size
BUDGET = 8                 # lookups per run, under the free ten an hour
EVERY = 7 * 86400          # how often one company is looked at
RECENT = 30 * 86400        # a certificate older than this is not news
FIRST_PAGES = 30           # a first look stops here, even for a domain with thousands
SHOWN = 10

_NOISE = {
    "www", "ww", "www2", "mail", "smtp", "imap", "pop", "pop3", "mx", "email", "webmail",
    "autodiscover", "autoconfig", "mta-sts", "cpanel", "whm", "webdisk", "cpcalendars",
    "cpcontacts", "ftp", "sftp", "ns", "ns1", "ns2", "dns", "vpn", "remote", "owa",
    "exchange", "lyncdiscover", "sip", "enterpriseenrollment", "enterpriseregistration",
    "staging", "stage", "stg", "dev", "develop", "development", "test", "testing", "qa",
    "uat", "preview", "previews", "sandbox", "demo", "tmp", "temp", "old", "legacy",
    "backup", "beta-internal", "internal", "intranet", "local", "localhost",
    "static", "cdn", "assets", "asset", "img", "images", "image", "media", "files",
    "proxy", "origin", "edge", "lb", "gateway", "api-gateway", "cache",
    "sso", "auth", "oauth", "login", "id", "idp", "admin", "grafana", "metrics",
    "monitoring", "prometheus", "kibana", "sentry", "jenkins", "ci", "cd", "git",
    "gitlab", "runbooks", "k8s", "kube", "cluster", "node", "db", "redis", "vault",
    "mg", "em", "bounce", "bounces", "click", "clicks", "links", "link", "track",
    "tracking", "url", "sendgrid", "mailgun", "postmark", "sparkpost", "e", "t", "go",
    "s", "m", "r", "x",
}
_NOISE_PART = re.compile(
    r"(^|-)(internal|staging|stage|dev|test|qa|uat|preview|sandbox|static|cdn|assets|"
    r"proxy|origin|tmp|temp|prod|canary|costs?|manager|metrics|monitor|grafana)(-|$)")
_HINTS = {
    "careers": "a careers site", "jobs": "a careers site", "hiring": "a careers site",
    "work": "a careers site", "talent": "a careers site", "join": "a careers site",
    "shop": "a shop", "store": "a shop", "merch": "a shop",
    "status": "a status page", "docs": "docs", "developers": "a developer site",
    "developer": "a developer site", "api": "an API", "community": "a community",
    "forum": "a community", "blog": "a blog", "app": "an app", "trust": "a trust center",
    "security": "a trust center", "partners": "a partner program",
    "events": "an event site", "learn": "a learning site", "academy": "a learning site",
    "help": "a help center", "support": "a help center", "marketplace": "a marketplace",
    "eu": "an EU site", "us": "a US site", "uk": "a UK site", "de": "a German site",
    "fr": "a French site", "es": "a Spanish site", "it": "an Italian site",
    "nl": "a Dutch site", "au": "an Australian site", "ca": "a Canadian site",
    "jp": "a Japanese site", "in": "an Indian site", "br": "a Brazilian site",
    "mx": "a Mexican site", "apac": "an APAC site", "emea": "an EMEA site",
    "asia": "an Asia site", "latam": "a Latin America site",
}


def _random(label: str) -> bool:
    """A preview or hash name: ``71ffda41``, ``pr-1234``, ``a1b2c3d4e5``."""
    if re.fullmatch(r"(pr|mr|pull|build|deploy|branch|review)-?\d+", label):
        return True
    digits = sum(ch.isdigit() for ch in label)
    return digits >= 3 or (digits and len(label) >= 8) or len(label) > 30


def noise(sub: str) -> bool:
    """True for infrastructure: nothing a person would call news."""
    labels = sub.lower().split(".")
    return any(lb in _NOISE or _NOISE_PART.search(lb) or _random(lb) for lb in labels)


def hint(sub: str) -> str:
    """What a single-word name usually means, or ``""``."""
    return _HINTS.get(sub.lower(), "") if "." not in sub else ""


def _ts(iso: str) -> float:
    try:
        return datetime.strptime(iso, "%Y-%m-%dT%H:%M:%SZ").replace(
            tzinfo=timezone.utc).timestamp()
    except (TypeError, ValueError):
        return 0.0


def names_of(issuances: list, domain: str) -> dict:
    """``{name: earliest not_before}`` for the names under ``domain`` (wildcards
    stripped), noise left out."""
    domain = domain.lower().strip(".")
    out: dict = {}
    for c in issuances or []:
        when = _ts(c.get("not_before") or "")
        for raw in c.get("dns_names") or []:
            name = str(raw).lower().strip().lstrip("*.").rstrip(".")
            if not name.endswith("." + domain):
                continue
            sub = name[: -len(domain) - 1]
            if not sub or noise(sub):
                continue
            out[name] = min(out.get(name, when), when) if name in out else when
    return out


def title(new: list, domain: str) -> str:
    """``Set up careers.acme.com, a careers site`` or ``Set up 3 new sites: ...``."""
    if len(new) == 1:
        h = hint(new[0][: -len(domain) - 1])
        return f"Set up {new[0]}" + (f", {h}" if h else "")
    shown = new[:2]
    rest = len(new) - len(shown)
    names = ", ".join(shown[:-1]) + " and " + shown[-1] if not rest else \
        ", ".join(shown) + f" and {rest} more"
    return f"Set up {len(new)} new sites: {names}"


def _fetch(url: str):
    """``(status, issuances)``; ``(429, None)`` when the free limit is used up."""
    import urllib.error
    import urllib.request

    from openleads.config import api_headers
    req = urllib.request.Request(url, headers={**api_headers(), "Accept": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            return r.status, json.loads(r.read().decode("utf-8", "replace"))
    except urllib.error.HTTPError as e:
        return e.code, None
    except (OSError, ValueError):
        return 0, None


def _due(db, rows: list, now: float) -> list:
    """Companies not looked at for a week, least recently looked at first."""
    looked = []
    for r in rows:
        st = db.kv_get(STATE + r["domain"])
        last = float(st.get("ts") or 0) if isinstance(st, dict) else 0.0
        if now - last >= EVERY:
            looked.append((last, r["domain"], r))
    return [r for _, _, r in sorted(looked, key=lambda x: (x[0], x[1]))]


def check(db, fetch=None, domains=None, now: float | None = None, budget: int = BUDGET) -> dict:
    """Look at the certificate logs for workspace companies (``domains``, or the ones due)."""
    fetch = fetch or _fetch
    now = time.time() if now is None else now
    if domains:
        marks = ",".join("?" for _ in domains)
        rows = db.query(f"SELECT domain, name FROM accounts WHERE domain IN ({marks}) "
                        "ORDER BY domain", tuple(d.lower() for d in domains))
    else:
        rows = _due(db, db.query("SELECT domain, name FROM accounts WHERE domain != ''"), now)
    out = {"checked": 0, "baseline": 0, "unreachable": 0, "signals": 0, "queries": 0,
           "limited": False, "waiting": 0}
    for i, row in enumerate(rows):
        if out["queries"] >= budget or out["limited"]:
            out["waiting"] = len(rows) - i
            break
        domain = row["domain"].lower()
        st = db.kv_get(STATE + domain)
        st = st if isinstance(st, dict) else {}
        first = not st.get("done")
        known = set(st.get("names") or [])
        after = str(st.get("after") or "")
        found: dict = {}
        failed = False
        while out["queries"] < budget:
            url = API.format(domain=quote(domain)) + (f"&after={quote(after)}" if after else "")
            status, page = fetch(url)
            out["queries"] += 1
            if status == 429:
                out["limited"] = True
                break
            if status != 200 or not isinstance(page, list):
                failed = True
                break
            for name, when in names_of(page, domain).items():
                found[name] = min(found.get(name, when), when)
            if page:
                after = str(page[-1].get("id") or after)
            if first:
                st["pages"] = int(st.get("pages") or 0) + 1
            if len(page) < PAGE or (first and st["pages"] >= FIRST_PAGES):
                st["done"] = True
                break
        if failed:
            out["unreachable"] += 1
            continue
        if out["limited"] and not found and after == str(st.get("after") or ""):
            break                                      # nothing learned: try it next run
        new = sorted((n for n in found if n not in known and now - found[n] < RECENT),
                     key=lambda n: (not hint(n[: -len(domain) - 1]), found[n], n))
        st.update(after=after, names=sorted(known | set(found)))
        if st.get("done"):
            st["ts"] = now                             # mid-baseline stays due: next run
        db.kv_set(STATE + domain, st)
        if not st.get("done"):
            continue
        out["checked"] += 1
        if first:
            out["baseline"] += 1
            continue
        if not new:
            continue
        name = row.get("name") or domain
        text = title(new, domain)
        detail = {"names": [{"name": n, "hint": hint(n[: -len(domain) - 1]),
                             "since": datetime.fromtimestamp(found[n], timezone.utc)
                             .strftime("%Y-%m-%d")} for n in new[:SHOWN]],
                  "count": len(new)}
        sig = {"kind": "launch", "key": f"launch:{domain}:{','.join(new)[:200]}",
               "domain": domain, "name": name, "title": text, "detail": detail,
               "evidence": EVIDENCE.format(name=new[0])}
        if signals.record(db, sig, ts=now):
            out["signals"] += 1
            activity.log(db, "account", domain, "signal", text, {"evidence": sig["evidence"]})
    return out
