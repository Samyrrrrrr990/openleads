"""
Building signals: a company in your workspace publishes a new public repository.

A company's GitHub organization comes only from a link on its own homepage, never
from its name: ``github.com/PostHog`` on posthog.com. Then:

1. the first look records the organization's current public repositories (a
   baseline);
2. later looks list its newest repositories, and ones that weren't there before,
   created in the last month, become one signal per company, linked to the repo.
   Forks and archived repositories don't count.

A person's account linked from the homepage isn't an organization and is skipped. The
GitHub API allows 60 lookups an hour without a token (``openleads config set
github_token ...`` raises that), so a run looks at a few companies, least recently
checked first, each about once a week.
"""
from __future__ import annotations

import json
import re
import time
from collections import Counter
from datetime import datetime, timezone

from openleads import signals
from openleads.workspace import activity

API = "https://api.github.com/orgs/{org}/repos?type=public&sort=created&direction=desc&per_page=30"
ORG = "gh_org:"
STATE = "gh_repos:"
EVERY = 7 * 86400
REMEMBER = 30 * 86400        # how long a homepage's GitHub link is trusted
RECENT = 30 * 86400
BUDGET = 20                  # GitHub lookups per run without a token
BUDGET_TOKEN = 200
SHOWN = 10

_LINK = re.compile(r"https?://(?:www\.)?github\.com/([A-Za-z0-9](?:[A-Za-z0-9-]{0,38}))(?=[/\"'#?\s<]|$)",
                   re.IGNORECASE)
_NOT_ORGS = {
    "about", "apps", "blog", "collections", "contact", "customer-stories", "enterprise",
    "events", "explore", "features", "login", "join", "marketplace", "new", "notifications",
    "orgs", "organizations", "pricing", "pulls", "issues", "readme", "search", "security",
    "settings", "signup", "site", "sponsors", "team", "topics", "trending", "users",
    "github", "codespaces", "copilot", "solutions", "resources", "home", "mobile",
}


def org_from(html: str) -> str:
    """The GitHub owner the homepage links to most, or ``""``."""
    owners = [m.group(1) for m in _LINK.finditer(html or "")
              if m.group(1).lower() not in _NOT_ORGS]
    if not owners:
        return ""
    counts = Counter(o.lower() for o in owners)
    best = max(counts.values())
    return next(o for o in owners if counts[o.lower()] == best)


def _ts(iso: str) -> float:
    try:
        return datetime.strptime(iso, "%Y-%m-%dT%H:%M:%SZ").replace(
            tzinfo=timezone.utc).timestamp()
    except (TypeError, ValueError):
        return 0.0


def _short(text: str, n: int = 80) -> str:
    text = " ".join((text or "").split())
    return text if len(text) <= n else text[: n - 1].rsplit(" ", 1)[0] + "..."


def title(new: list) -> str:
    """``Published agent-kit on GitHub: what it is`` or ``Published 3 repos on GitHub: ...``."""
    if len(new) == 1:
        desc = _short(new[0].get("description") or "")
        return f"Published {new[0]['name']} on GitHub" + (f": {desc}" if desc else "")
    names = [r["name"] for r in new[:2]]
    rest = len(new) - 2
    listed = f"{names[0]} and {names[1]}" if not rest else f"{names[0]}, {names[1]} and {rest} more"
    return f"Published {len(new)} repos on GitHub: {listed}"


def _fetch_text(url: str) -> str | None:
    from openleads._http import get_text
    return get_text(url, timeout=10, retries=0)


def _fetch_json(url: str):
    """``(status, data)``; a 403 or 429 is GitHub's rate limit."""
    import urllib.error
    import urllib.request

    from openleads.config import api_headers, github_token
    headers = api_headers(Accept="application/vnd.github+json")
    tok = github_token()
    if tok:
        headers["Authorization"] = f"Bearer {tok}"
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=15) as r:
            return r.status, json.loads(r.read().decode("utf-8", "replace"))
    except urllib.error.HTTPError as e:
        return e.code, None
    except (OSError, ValueError):
        return 0, None


def _due(db, rows: list, now: float) -> list:
    looked = []
    for r in rows:
        st = db.kv_get(STATE + r["domain"])
        last = float(st.get("ts") or 0) if isinstance(st, dict) else 0.0
        if now - last >= EVERY:
            looked.append((last, r["domain"], r))
    return [r for _, _, r in sorted(looked, key=lambda x: (x[0], x[1]))]


def _org(db, row: dict, fetch_text, now: float):
    """The org the homepage links to; ``None`` when the homepage didn't answer."""
    domain = row["domain"]
    cached = db.kv_get(ORG + domain)
    if isinstance(cached, dict) and now - float(cached.get("ts") or 0) < REMEMBER:
        return cached.get("org") or ""
    url = (row.get("website") or "").strip() or f"https://{domain}"
    html = fetch_text(url)
    if html is None:
        return None
    org = org_from(html)
    db.kv_set(ORG + domain, {"org": org, "ts": now})
    return org


def check(db, fetch_text=None, fetch_json=None, domains=None, now: float | None = None,
          budget: int | None = None) -> dict:
    """Look for new public repos at workspace companies (``domains``, or the ones due)."""
    from openleads.config import github_token
    fetch_text = fetch_text or _fetch_text
    fetch_json = fetch_json or _fetch_json
    now = time.time() if now is None else now
    budget = budget or (BUDGET_TOKEN if github_token() else BUDGET)
    if domains:
        marks = ",".join("?" for _ in domains)
        rows = db.query(f"SELECT domain, name, website FROM accounts WHERE domain IN ({marks}) "
                        "ORDER BY domain", tuple(d.lower() for d in domains))
    else:
        rows = _due(db, db.query("SELECT domain, name, website FROM accounts "
                                 "WHERE domain != ''"), now)
    out = {"checked": 0, "baseline": 0, "no_org": 0, "unreachable": 0, "signals": 0,
           "queries": 0, "limited": False}
    for row in rows:
        if out["queries"] >= budget or out["limited"]:
            break
        domain = row["domain"].lower()
        org = _org(db, row, fetch_text, now)
        if org is None:
            out["unreachable"] += 1
            continue
        st = db.kv_get(STATE + domain)
        st = st if isinstance(st, dict) else {}
        if not org:
            out["no_org"] += 1
            db.kv_set(STATE + domain, {**st, "ts": now})
            continue
        status, repos = fetch_json(API.format(org=org))
        out["queries"] += 1
        if status in (403, 429):
            out["limited"] = True
            break
        if status == 404:                      # a person's account, not an organization
            out["no_org"] += 1
            db.kv_set(ORG + domain, {"org": "", "ts": now})
            db.kv_set(STATE + domain, {**st, "ts": now})
            continue
        if status != 200 or not isinstance(repos, list):
            out["unreachable"] += 1
            continue
        repos = [r for r in repos if not r.get("fork") and not r.get("archived")]
        ids = {int(r["id"]) for r in repos if r.get("id") is not None}
        first = st.get("org", "").lower() != org.lower()
        known = set(st.get("ids") or [])
        db.kv_set(STATE + domain, {"org": org, "ids": sorted(known | ids) if not first
                                   else sorted(ids), "ts": now})
        out["checked"] += 1
        if first:
            out["baseline"] += 1
            continue
        new = [r for r in repos if int(r["id"]) not in known
               and now - _ts(r.get("created_at") or "") < RECENT]
        if not new:
            continue
        new.sort(key=lambda r: r.get("created_at") or "", reverse=True)
        name = row.get("name") or domain
        text = title(new)
        detail = {"org": org, "count": len(new),
                  "repos": [{"name": r["name"], "full_name": r.get("full_name") or "",
                             "description": _short(r.get("description") or "", 160),
                             "language": r.get("language") or "",
                             "url": r.get("html_url") or "",
                             "created": (r.get("created_at") or "")[:10]} for r in new[:SHOWN]]}
        sig = {"kind": "building",
               "key": f"building:{domain}:{','.join(str(r['id']) for r in new)[:200]}",
               "domain": domain, "name": name, "title": text, "detail": detail,
               "evidence": new[0].get("html_url") or f"https://github.com/{org}"}
        if signals.record(db, sig, ts=now):
            out["signals"] += 1
            activity.log(db, "account", domain, "signal", text, {"evidence": sig["evidence"]})
    return out
