"""
News signals: a company in your workspace is on Hacker News.

A launch, a well-read engineering post or an incident write-up is the warmest reason
to write there is, because the team is paying attention to the response. Each check
asks Hacker News' public search (Algolia, free, no key) for stories from the last two
weeks whose link points at the company's own site:

* a story counts only when its link's host is the company's domain or a subdomain of
  it (``posthog.com/blog/...``, ``newsletter.posthog.com``). The search itself is
  fuzzy (``stripe.com`` also finds ``stripes.com``), and a story that only mentions a
  company's name never counts, the same rule every signal follows. On sites that host
  their users' work (Hugging Face, GitHub, Substack...), only the company's own pages
  count (``huggingface.co/blog``), not a user's model or repo;
* Launch HN posts always count, Show HN posts once they have a few points, and other
  stories once enough people upvoted them to reach the front page (``POINTS``);
* a story becomes a signal once. The company's signal lists every new story, the
  most upvoted first, each linked to its discussion.

Companies are looked at about once a day, least recently checked first.
"""
from __future__ import annotations

import re
import time
from urllib.parse import quote, urlparse

from openleads import signals
from openleads.workspace import activity

ALGOLIA = ("https://hn.algolia.com/api/v1/search_by_date?query={q}&tags=story"
           "&restrictSearchableAttributes=url&numericFilters=created_at_i%3E{since}"
           "&hitsPerPage=50")
HN_ITEM = "https://news.ycombinator.com/item?id={}"
STATE = "hn_news:"
EVERY = 86400
WINDOW = 14 * 86400
POINTS = 40                   # an ordinary story: about what reaches the front page
SHOW_POINTS = 5               # a Show HN: someone besides the poster noticed it
BUDGET = 40                   # lookups per run; Algolia allows thousands an hour
KEEP = 400                    # story ids remembered per company
SHOWN = 5

_PREFIX = re.compile(r"^\s*(show|launch)\s+hn\s*[:\-]\s*", re.IGNORECASE)
_DASH = re.compile(r"\s+[–—-]\s+|\s*[:|]\s+")


def _host(url: str) -> str:
    host = (urlparse(url or "").hostname or "").lower()
    return host[4:] if host.startswith("www.") else host


# Sites where most links are to their users' work, not the company's own news.
PLATFORMS = frozenset({
    "huggingface.co", "github.com", "gitlab.com", "bitbucket.org", "codeberg.org",
    "medium.com", "substack.com", "dev.to", "hashnode.com", "wordpress.com", "blogspot.com",
    "tumblr.com", "ghost.io", "beehiiv.com", "youtube.com", "vimeo.com", "x.com",
    "twitter.com", "reddit.com", "linkedin.com", "facebook.com", "instagram.com",
    "tiktok.com", "notion.so", "notion.site", "kaggle.com", "replit.com", "codepen.io",
    "figma.com", "itch.io", "gumroad.com", "producthunt.com", "npmjs.com", "pypi.org",
    "crates.io", "arxiv.org", "archive.org", "observablehq.com", "glitch.com",
    "stackoverflow.com", "wikipedia.org", "github.io", "vercel.app", "netlify.app",
    "pages.dev", "fly.dev", "herokuapp.com", "hf.space", "streamlit.app", "gitbook.io",
    "readthedocs.io", "apple.com", "google.com", "microsoft.com", "amazon.com",
})
# The company's own pages on such a site: huggingface.co/blog, github.com/blog.
OWN = frozenset({
    "", "blog", "news", "newsroom", "press", "changelog", "releases", "updates", "about",
    "company", "careers", "jobs", "pricing", "features", "enterprise", "research",
    "engineering", "product", "products", "launch", "launches", "events", "learn",
    "resources", "security", "customers", "docs",
})


def on_site(url: str, domain: str) -> bool:
    """True when ``url`` is the company's own page: on ``domain`` or a subdomain of it,
    and, on a site that hosts its users' work, one of the company's own sections."""
    host, domain = _host(url), (domain or "").lower().strip(".")
    if not (host and domain) or not (host == domain or host.endswith("." + domain)):
        return False
    if domain not in PLATFORMS:
        return True
    if host != domain and host.split(".", 1)[0] not in ("blog", "news", "engineering"):
        return False                                   # a user's page: someone.github.io
    first = (urlparse(url).path or "/").strip("/").split("/", 1)[0].lower()
    return host != domain or first in OWN


def story_kind(title: str) -> str:
    """``launch`` for Launch HN, ``show`` for Show HN, else ``story``."""
    m = _PREFIX.match(title or "")
    return m.group(1).lower() if m else "story"


def product(title: str) -> str:
    """What a Show or Launch HN is about: ``Resend (YC W23)`` from
    ``Launch HN: Resend (YC W23) - Email API for developers``."""
    rest = _PREFIX.sub("", title or "", count=1).strip()
    head = _DASH.split(rest, maxsplit=1)[0].strip()
    return head if 0 < len(head) <= 60 else ""


def counts(hit: dict) -> bool:
    kind = story_kind(hit.get("title") or "")
    points = int(hit.get("points") or 0)
    if kind == "launch":
        return True
    return points >= (SHOW_POINTS if kind == "show" else POINTS)


def item(hit: dict) -> str:
    """The story as words after "Saw Acme's ...": ``Show HN for Hoglog``,
    ``Launch HN`` or ``"Moving off DuckDB" on Hacker News``."""
    title = " ".join((hit.get("title") or "").split())
    kind = story_kind(title)
    name = product(title)
    if kind == "show":
        return f"Show HN for {name}" if name else "Show HN"
    if kind == "launch":
        return "Launch HN"
    if len(title) > 70:
        title = title[:69].rsplit(" ", 1)[0] + "..."
    return f"\"{title}\" on Hacker News"


def title(stories: list) -> str:
    """``On Hacker News: Moving our warehouse off DuckDB (188 points)``, ``... and 2 more``."""
    top = stories[0]
    name = top["title"] if len(top["title"]) <= 54 else top["title"][:53].rsplit(" ", 1)[0] + "..."
    head = f"On Hacker News: {name} ({top['points']} points)"
    rest = len(stories) - 1
    return head + (f" and {rest} more" if rest else "")


def _fetch_json(url: str):
    from openleads._http import get_json
    return get_json(url, timeout=15, retries=0)


def _due(db, rows: list, now: float) -> list:
    looked = []
    for r in rows:
        st = db.kv_get(STATE + r["domain"])
        last = float(st.get("ts") or 0) if isinstance(st, dict) else 0.0
        if now - last >= EVERY:
            looked.append((last, r["domain"], r))
    return [r for _, _, r in sorted(looked, key=lambda x: (x[0], x[1]))]


def stories_for(data, domain: str) -> list:
    """The hits that are really on ``domain`` and count, most upvoted first."""
    out = []
    for h in (data or {}).get("hits") or []:
        if not isinstance(h, dict) or not h.get("objectID") or not on_site(h.get("url"), domain):
            continue
        if not counts(h):
            continue
        out.append({"id": str(h["objectID"]), "title": " ".join((h.get("title") or "").split()),
                    "url": h.get("url") or "", "points": int(h.get("points") or 0),
                    "comments": int(h.get("num_comments") or 0),
                    "created": (h.get("created_at") or "")[:10],
                    "kind": story_kind(h.get("title") or ""),
                    "item": item(h), "link": HN_ITEM.format(h["objectID"])})
    out.sort(key=lambda s: (s["kind"] == "story", -s["points"]))
    return out


def check(db, fetch_json=None, domains=None, now: float | None = None,
          budget: int | None = None) -> dict:
    """Look for Hacker News stories on workspace companies' sites (``domains``, or the
    ones due a look)."""
    fetch_json = fetch_json or _fetch_json
    now = time.time() if now is None else now
    budget = budget or BUDGET
    if domains:
        marks = ",".join("?" for _ in domains)
        rows = db.query(f"SELECT domain, name FROM accounts WHERE domain IN ({marks}) "
                        "ORDER BY domain", tuple(d.lower() for d in domains))
    else:
        rows = _due(db, db.query("SELECT domain, name FROM accounts WHERE domain != ''"), now)
    out = {"checked": 0, "unreachable": 0, "signals": 0, "stories": 0, "queries": 0}
    since = int(now - WINDOW)
    for row in rows:
        if out["queries"] >= budget:
            break
        domain = row["domain"].lower()
        data = fetch_json(ALGOLIA.format(q=quote(domain), since=since))
        out["queries"] += 1
        if not isinstance(data, dict):
            out["unreachable"] += 1
            continue
        st = db.kv_get(STATE + domain)
        seen = list(st.get("ids") or []) if isinstance(st, dict) else []
        new = [s for s in stories_for(data, domain) if s["id"] not in seen]
        db.kv_set(STATE + domain, {"ids": (seen + [s["id"] for s in new])[-KEEP:], "ts": now})
        out["checked"] += 1
        if not new:
            continue
        out["stories"] += len(new)
        name = row.get("name") or domain
        text = title(new)
        sig = {"kind": "news", "key": f"news:{domain}:{','.join(s['id'] for s in new)[:200]}",
               "domain": domain, "name": name, "title": text,
               "detail": {"count": len(new), "stories": new[:SHOWN]},
               "evidence": new[0]["link"]}
        if signals.record(db, sig, ts=now):
            out["signals"] += 1
            activity.log(db, "account", domain, "signal", text, {"evidence": sig["evidence"]})
    return out
