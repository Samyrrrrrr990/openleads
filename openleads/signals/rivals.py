"""
A company you watch names a new customer.

    openleads customers-of linear.app --watch     start watching (records what's there now)
    openleads signals customers                   look again now

Each watched site is read about once a day with :func:`openleads.named.read`. A name
that wasn't there before becomes a ``customer`` signal whose evidence is the case
study or page that names it. The first look only records what's there. A redesign
that suddenly shows many names at once (a new customers page, say) is taken as the
new starting point rather than a flood of signals.
"""
from __future__ import annotations

import time

from openleads import named, signals

WATCH = "named_watch"
EVERY = 86400
BURST = 8                 # more new names than this at once: a redesign, not news
PER_RUN = 10              # sites read per scheduled run


def _state(db) -> dict:
    st = db.kv_get(WATCH)
    return st if isinstance(st, dict) else {}


def watched(db) -> list:
    return sorted(_state(db))


def watch(db, res: named.NamedResult, now: float | None = None) -> None:
    """Start watching ``res.site``, with what it names now as the starting point."""
    st = _state(db)
    keys = sorted({named._key(n.name) for n in res.names})
    st[res.site] = {"keys": keys, "ts": time.time() if now is None else now}
    db.kv_set(WATCH, st)


def unwatch(db, site: str) -> bool:
    st = _state(db)
    if site not in st:
        return False
    del st[site]
    db.kv_set(WATCH, st)
    return True


def title(site: str, n: named.Named) -> str:
    how = {"case study": "a case study about", "logo": "the logo of",
           "testimonial": "a testimonial from"}.get(n.found, "")
    return f"{site} now shows {how} {n.name}" if how else f"{site} names a new customer: {n.name}"


def check(db, sites=None, fetch=None, now: float | None = None) -> dict:
    """Read the watched sites that are due (or ``sites``) and record new names."""
    now = time.time() if now is None else now
    st = _state(db)
    if sites:
        due = [s for s in (named.clean_domain(x) for x in sites) if s in st]
    else:
        due = sorted((s for s in st if now - float(st[s].get("ts") or 0) >= EVERY),
                     key=lambda s: float(st[s].get("ts") or 0))[:PER_RUN]
    out = {"checked": 0, "unreachable": 0, "signals": 0, "rebaselined": 0, "watched": len(st)}
    for site in due:
        res = named.read(site, fetch=fetch, check_titles=fetch is None)
        if res.error:
            out["unreachable"] += 1
            st[site]["ts"] = now
            continue
        out["checked"] += 1
        known = set(st[site].get("keys") or [])
        new = [n for n in res.names if named._key(n.name) not in known]
        st[site] = {"keys": sorted(known | {named._key(n.name) for n in res.names}), "ts": now}
        if len(new) > BURST:
            out["rebaselined"] += 1
            continue
        for n in new:
            sig = {"kind": "customer", "key": f"customer:{site}:{named._key(n.name)}",
                   "domain": n.domain, "name": n.name, "title": title(site, n),
                   "detail": {"site": site, **n.to_dict()}, "evidence": n.source}
            if signals.record(db, sig, ts=now):
                out["signals"] += 1
    db.kv_set(WATCH, st)
    return out
