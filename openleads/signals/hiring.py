"""
Hiring signals: new postings on a workspace company's public job board.

A company that starts hiring, and especially one hiring its first salespeople, is
the classic buying signal. Each check:

1. finds the company's job board from links on its own site (the homepage, then its
   careers page): Greenhouse, Lever, Ashby or Workable. A board is never guessed
   from the company's name, since a guess can land on a different company. What was
   found is remembered for a month.
2. reads the board's public postings API, the same one the careers page uses.
3. compares with last time. The first look is a baseline; after that, postings that
   weren't there before become one signal per company, sales roles first, each linked
   to the posting itself.
"""
from __future__ import annotations

import hashlib
import re
import time
from collections import Counter
from urllib.parse import urljoin, urlparse

from openleads import signals
from openleads._concurrency import ordered_map
from openleads.workspace import activity

WORKERS = 6
BOARD = "hiring_board:"
SEEN = "hiring_seen:"
REMEMBER = 30 * 86400
SHOWN = 20

_BOARDS = (
    ("greenhouse", re.compile(r"greenhouse\.io/embed/[A-Za-z_/]+\?(?:[^\"'\s<>]*&)?for=([A-Za-z0-9_-]+)",
                              re.IGNORECASE)),
    ("greenhouse", re.compile(r"boards-api\.greenhouse\.io/v1/boards/([A-Za-z0-9_-]+)", re.IGNORECASE)),
    ("greenhouse", re.compile(r"(?<![\w.-])(?:boards|job-boards)\.greenhouse\.io/([A-Za-z0-9_-]+)",
                              re.IGNORECASE)),
    ("lever-eu", re.compile(r"jobs\.eu\.lever\.co/([A-Za-z0-9_.-]+)", re.IGNORECASE)),
    ("lever", re.compile(r"(?<![\w.-])jobs\.lever\.co/([A-Za-z0-9_.-]+)", re.IGNORECASE)),
    ("ashby", re.compile(r"jobs\.ashbyhq\.com/([A-Za-z0-9_.%-]+)", re.IGNORECASE)),
    ("workable", re.compile(r"apply\.workable\.com/([A-Za-z0-9_-]+)", re.IGNORECASE)),
)
_NOT_A_BOARD = {"embed", "v1", "api", "j", "js", "static", "assets", "jobs", "careers", "widget"}
_API = {
    "greenhouse": "https://boards-api.greenhouse.io/v1/boards/{}/jobs",
    "lever": "https://api.lever.co/v0/postings/{}?mode=json",
    "lever-eu": "https://api.eu.lever.co/v0/postings/{}?mode=json",
    "ashby": "https://api.ashbyhq.com/posting-api/job-board/{}",
    "workable": "https://apply.workable.com/api/v1/widget/accounts/{}",
}
_PAGE = {
    "greenhouse": "https://boards.greenhouse.io/{}",
    "lever": "https://jobs.lever.co/{}",
    "lever-eu": "https://jobs.eu.lever.co/{}",
    "ashby": "https://jobs.ashbyhq.com/{}",
    "workable": "https://apply.workable.com/{}",
}
_HREF = re.compile(r"""href\s*=\s*["']([^"'#][^"']*)["']""", re.IGNORECASE)
_CAREERS = re.compile(r"(?:^|/)(?:careers?|jobs|join(?:-us)?|work-with-us|hiring|open-positions|"
                      r"vacancies)(?:/|$|\.html?$)", re.IGNORECASE)
_SALES = re.compile(r"\b(?:sales|account executive|account exec|ae|sdr|bdr|business development|"
                    r"account manager|revenue operations|revops|go-to-market|gtm|"
                    r"partnerships?)\b", re.IGNORECASE)


def find_board(html: str) -> str:
    """``"provider:token"`` for the job board the page links to most, or ``""``."""
    seen: Counter = Counter()
    order = []
    for provider, rx in _BOARDS:
        for m in rx.finditer(html or ""):
            token = m.group(1).strip(".-")
            if not token or token.lower() in _NOT_A_BOARD:
                continue
            board = f"{provider}:{token}"
            if board not in seen:
                order.append(board)
            seen[board] += 1
    if not seen:
        return ""
    top = max(seen.values())
    return next(b for b in order if seen[b] == top)


def careers_links(html: str, base: str) -> list:
    """Up to two careers-page links on the same site as ``base``."""
    host = _strip_www((urlparse(base).hostname or "").lower())
    out = []
    for href in _HREF.findall(html or ""):
        url = urljoin(base, href.strip()).split("#", 1)[0]
        p = urlparse(url)
        if p.scheme not in ("http", "https") or _strip_www((p.hostname or "").lower()) != host:
            continue
        if _CAREERS.search(p.path or "") and url not in out:
            out.append(url)
        if len(out) == 2:
            break
    return out


def _strip_www(host: str) -> str:
    return host[4:] if host.startswith("www.") else host


def api_url(board: str) -> str:
    provider, _, token = board.partition(":")
    return _API[provider].format(token)


def board_url(board: str) -> str:
    provider, _, token = board.partition(":")
    return _PAGE[provider].format(token)


def _day(value) -> str:
    if isinstance(value, (int, float)) and value > 0:
        return time.strftime("%Y-%m-%d", time.gmtime(value / 1000.0))
    text = str(value or "")
    return text[:10] if re.match(r"\d{4}-\d{2}-\d{2}", text) else ""


def _job(id_, title, url, location="", team="", posted="") -> dict:
    title = " ".join(str(title or "").split())
    return {"id": str(id_), "title": title, "url": str(url or ""), "location": str(location or ""),
            "team": str(team or ""), "posted": posted, "sales": bool(_SALES.search(title))}


def jobs_from(provider: str, data) -> list | None:
    """The board's postings, the same shape for every provider. ``None`` if the answer
    isn't a list of postings (no such board, an error page)."""
    if provider.startswith("lever"):
        items = data
    else:
        items = data.get("jobs") if isinstance(data, dict) else None
    if not isinstance(items, list):
        return None
    out = []
    for j in items:
        if not isinstance(j, dict) or j.get("isListed") is False:
            continue
        if provider == "greenhouse":
            out.append(_job(j.get("id"), j.get("title"), j.get("absolute_url"),
                            (j.get("location") or {}).get("name"), "",
                            _day(j.get("first_published") or j.get("updated_at"))))
        elif provider.startswith("lever"):
            cat = j.get("categories") or {}
            out.append(_job(j.get("id"), j.get("text"), j.get("hostedUrl"), cat.get("location"),
                            cat.get("team"), _day(j.get("createdAt"))))
        elif provider == "ashby":
            out.append(_job(j.get("id"), j.get("title"), j.get("jobUrl"), j.get("location"),
                            j.get("team") or j.get("department"), _day(j.get("publishedAt"))))
        elif provider == "workable":
            where = ", ".join(x for x in (j.get("city"), j.get("country")) if x)
            out.append(_job(j.get("shortcode"), j.get("title"), j.get("url"), where,
                            j.get("department"), _day(j.get("published_on"))))
    return [j for j in out if j["id"] and j["title"]]


def title(new: list, first: bool) -> str:
    """``Hiring for sales: Account Executive, SDR and 1 more`` and the like."""
    sales = [j for j in new if j["sales"]]
    lead = (sales or new)[:2]
    more = len(new) - len(lead)
    names = [j["title"] for j in lead]
    text = ", ".join(names) + f" and {more} more" if more > 0 else " and ".join(names)
    if first:
        return f"Started hiring: {text}"
    return f"Hiring for sales: {text}" if sales else f"Hiring: {text}"


def _fetch_text(url: str) -> str | None:
    from openleads._http import get_text
    return get_text(url, timeout=10, retries=0)


def _fetch_json(url: str):
    from openleads._http import get_json
    return get_json(url, timeout=15, retries=0)


def _discover(row: dict, fetch_text) -> str:
    """The board linked from the homepage, else from its careers page."""
    home = (row.get("website") or "").strip() or f"https://{row['domain']}"
    html = fetch_text(home)
    board = find_board(html or "")
    if board:
        return board
    pages = careers_links(html or "", home) or [f"https://{row['domain']}/careers",
                                                f"https://{row['domain']}/jobs"]
    for page in pages:
        board = find_board(fetch_text(page) or "")
        if board:
            return board
    return ""


def check(db, fetch_text=None, fetch_json=None, domains=None, now: float | None = None) -> dict:
    """Look at the job boards of workspace companies (all, or ``domains``)."""
    fetch_text, fetch_json = fetch_text or _fetch_text, fetch_json or _fetch_json
    now = time.time() if now is None else now
    if domains:
        marks = ",".join("?" for _ in domains)
        rows = db.query(f"SELECT domain, name, website FROM accounts WHERE domain IN ({marks})",
                        tuple(domains))
    else:
        rows = db.query("SELECT domain, name, website FROM accounts ORDER BY domain")
    known = {r["domain"]: db.kv_get(BOARD + r["domain"]) for r in rows}

    def look(row):
        cached = known.get(row["domain"])
        fresh = None
        if isinstance(cached, dict) and now - float(cached.get("ts") or 0) < REMEMBER:
            board = cached.get("board") or ""
        else:
            try:
                board = fresh = _discover(row, fetch_text)
            except Exception:  # noqa: BLE001 (one bad site never stops the run)
                board = fresh = ""
        jobs = None
        if board:
            try:
                provider = board.partition(":")[0]
                jobs = jobs_from(provider, fetch_json(api_url(board)))
            except Exception:  # noqa: BLE001
                jobs = None
        return row, board, fresh, jobs

    out = {"checked": 0, "with_board": 0, "no_board": 0, "unreachable": 0, "signals": 0}
    for row, board, fresh, jobs in ordered_map(look, rows, WORKERS):
        domain = row["domain"]
        out["checked"] += 1
        if fresh is not None:
            db.kv_set(BOARD + domain, {"board": fresh, "ts": now})
        if not board:
            out["no_board"] += 1
            continue
        out["with_board"] += 1
        if jobs is None:
            out["unreachable"] += 1
            continue
        before = db.kv_get(SEEN + domain)
        db.kv_set(SEEN + domain, {"board": board, "ids": sorted({j["id"] for j in jobs})})
        if not isinstance(before, dict) or before.get("board") != board:
            continue                                           # the first look: a baseline
        old = set(before.get("ids") or [])
        new = [j for j in jobs if j["id"] not in old]
        if not new:
            continue
        new.sort(key=lambda j: (not j["sales"], j["title"].lower()))
        first = not old
        text = title(new, first)
        name = row.get("name") or domain
        ids = hashlib.sha1(",".join(sorted(j["id"] for j in new)).encode()).hexdigest()[:16]
        detail = {"board": board, "board_url": board_url(board), "count": len(new),
                  "jobs": new[:SHOWN], "sales": [j["title"] for j in new if j["sales"]],
                  "first": first}
        sig = {"kind": "hiring", "key": f"hiring:{domain}:{ids}", "domain": domain,
               "name": name, "title": text, "detail": detail,
               "evidence": new[0]["url"] or board_url(board)}
        if signals.record(db, sig, ts=now):
            out["signals"] += 1
            activity.log(db, "account", domain, "signal", text,
                         {"count": len(new), "evidence": sig["evidence"]})
    return out
