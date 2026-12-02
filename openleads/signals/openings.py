"""
Opening signals: businesses newly added to OpenStreetMap in a place.

``openings.check(db, "dentists in Austin", days=7)`` asks Overpass for places of
that kind changed in the last week, with their version numbers, and keeps the ones at
version 1: added to the map in that window. That often means a business just opened,
and sometimes that a mapper only now got to it. The evidence link opens the place on
openstreetmap.org, where its history shows which.
"""
from __future__ import annotations

import calendar
import re
import time

from openleads import signals
from openleads.emails.permute import domain_of

QUERY_TIMEOUT = 60
LIMIT = 300
_SPLIT = re.compile(r"^(.+?)\s+(?:in|near|around)\s+(.+)$", re.IGNORECASE)


def build_query(selectors, bbox_clause: str, since_iso: str, limit: int = LIMIT,
                timeout: int = QUERY_TIMEOUT) -> str:
    """Overpass QL for places matching ``selectors`` in a box, changed since a date,
    with versions and timestamps (``out meta``)."""
    parts = []
    for key, value in selectors:
        tag = f'["{key}"]' if value == "*" else f'["{key}"="{value}"]'
        # version 1 = created in the window. Filtering on the server keeps the output
        # limit for new places; edits to old ones would otherwise fill it first.
        parts.append(f'  nwr{tag}{bbox_clause}(newer:"{since_iso}")(if: version() == 1);')
    body = "\n".join(parts)
    return f"[out:json][timeout:{int(timeout)}];\n(\n{body}\n);\nout meta center {int(limit)};"


def _epoch(iso: str) -> float:
    try:
        return float(calendar.timegm(time.strptime(iso, "%Y-%m-%dT%H:%M:%SZ")))
    except (TypeError, ValueError):
        return 0.0


def _tag(tags: dict, *keys: str) -> str:
    for k in keys:
        v = (tags.get(k) or "").strip()
        if v:
            return v
    return ""


def extract(data: dict, since: float) -> list:
    """Places at version 1 added at or after ``since`` (epoch seconds), with a name."""
    out, seen = [], set()
    for el in (data or {}).get("elements") or []:
        tags = el.get("tags") or {}
        name = _tag(tags, "name", "brand")
        added = _epoch(el.get("timestamp") or "")
        if el.get("version") != 1 or not name or added < since:
            continue
        ref = f"{el.get('type')}/{el.get('id')}"
        if ref in seen:
            continue
        seen.add(ref)
        website = _tag(tags, "website", "contact:website", "url")
        email = _tag(tags, "email", "contact:email")
        domain = domain_of(website) or (email.split("@", 1)[1].lower() if "@" in email else "")
        street = " ".join(p for p in (_tag(tags, "addr:housenumber"), _tag(tags, "addr:street"))
                          if p)
        city = _tag(tags, "addr:city", "addr:town", "addr:suburb")
        category = _tag(tags, "amenity", "shop", "office", "craft", "leisure", "healthcare",
                        "tourism") or "place"
        out.append({
            "ref": ref, "name": name, "domain": domain, "website": website, "email": email,
            "phone": _tag(tags, "phone", "contact:phone"),
            "address": ", ".join(p for p in (street, city) if p),
            "category": category.replace("_", " ").capitalize(),
            "added": time.strftime("%Y-%m-%d", time.gmtime(added)),
            "evidence": f"https://www.openstreetmap.org/{ref}",
        })
    return out


def split(text: str) -> tuple:
    """``"dentists in Austin"`` -> ``("dentists", "Austin")``."""
    m = _SPLIT.match((text or "").strip())
    if not m:
        raise ValueError('say a place too, e.g. "gyms in Austin"')
    return m.group(1).strip(), m.group(2).strip()


def check(db, text: str, days: int = 7, now: float | None = None, cache=None) -> dict:
    """Find places of a kind newly added to the map in a place; record each once."""
    from openleads.discover import geo
    from openleads.sources import local

    term, place = split(text)
    bbox = geo.resolve_place(place, cache=cache)
    if bbox is None:
        raise ValueError(f"couldn't find {place} on the map")
    now = time.time() if now is None else now
    since = now - max(1, int(days)) * 86400
    since_iso = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(since))
    ql = build_query(local.category_selectors(term), bbox.as_overpass(), since_iso)
    data = local.run_overpass(ql, cache=None, timeout=QUERY_TIMEOUT + 5)
    if data is None:
        raise OSError("OpenStreetMap's servers didn't answer. Try again in a few minutes.")
    found = extract(data, since)
    new = []
    for f in found:
        sig = {"kind": "opening", "key": f"opening:{f['ref']}", "domain": f["domain"],
               "name": f["name"], "title": f"{f['name']} is new on the map",
               "detail": {**{k: f[k] for k in ("address", "category", "website", "phone",
                                               "added")}, "place": place, "search": term},
               "evidence": f["evidence"]}
        if signals.record(db, sig):
            new.append(f)
    return {"new": len(new), "found": len(found), "place": place, "category": term,
            "since": since_iso[:10], "places": new}
