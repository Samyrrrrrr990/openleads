"""
The pipeline: Query → Source.search() → email resolution → score → Lead.

This is the heart that every front-end (CLI, chat, web) shares. It is
source-agnostic and output-agnostic; it just turns a :class:`Query` into a list
of :class:`Lead`.

v3.1 makes it **fast and honest**: email resolution runs concurrently (so a batch
of MX/SMTP probes overlaps instead of blocking one-by-one), the scan bails early
when a source yields nothing usable (no more multi-minute silent waits), and any
underlying HTTP failure is surfaced instead of vanishing.

v5.1 makes the time budget **a real deadline**: entities are pulled lazily into a
small in-order window, every network call is clamped to the deadline, and when it
passes the run keeps what already finished and returns.
"""
from __future__ import annotations

import math
import threading
import time
from collections import deque
from concurrent.futures import TimeoutError as FutureTimeout
from typing import Callable

from openleads import _concurrency, _http, federation, runreport
from openleads.cache.store import MemoryCache
from openleads.emails.permute import is_free_provider
from openleads.emails.resolve import find_email
from openleads.insights import companysize, phones, titles
from openleads.insights.company import fetch_profile
from openleads.models import EmailResult, Entity, Lead, Query
from openleads.outreach import outreach_txt
from openleads.runreport import SearchReport
from openleads.sources import get_source

# Progress callback: (kind, payload). kinds:
#   "phase" (str msg) · "lead" (Lead) · "scan" ({scanned, found, with_domain})
#   v5.1 (additive): "source" (runreport.SourceReport, when a source finishes)
#   · "report" (runreport.SearchReport, once at the end). Handlers ignore kinds
#   they don't know.
ProgressFn = Callable[[str, object], None]


def _noop(kind: str, payload: object) -> None:
    pass


_DOMAINLESS = dict(confidence="none", score=0, tier="bad",
                   reasons=["no email domain — public record only"],
                   signals={"reason": "no_domain"})


# OpenStreetMap business categories → the industry label a CRM would show.
_OSM_INDUSTRY = {
    "advertising_agency": "Marketing & advertising", "marketing": "Marketing & advertising",
    "it": "Information technology", "company": "Business services",
    "dentist": "Dental", "doctors": "Medical practice", "doctor": "Medical practice",
    "clinic": "Medical practice", "veterinary": "Veterinary", "lawyer": "Legal services",
    "accountant": "Accounting", "tax_advisor": "Accounting", "insurance": "Insurance",
    "financial": "Financial services", "estate_agent": "Real estate",
    "architect": "Architecture", "fitness_centre": "Fitness", "sports_centre": "Fitness",
    "gym": "Fitness", "hairdresser": "Beauty & wellness", "beauty": "Beauty & wellness",
    "spa": "Beauty & wellness", "massage": "Beauty & wellness", "restaurant": "Food & beverage",
    "cafe": "Food & beverage", "bakery": "Food & beverage", "bar": "Food & beverage",
    "pub": "Food & beverage", "hotel": "Hospitality", "motel": "Hospitality",
    "guest_house": "Hospitality", "car": "Automotive", "car_repair": "Automotive",
    "plumber": "Construction & trades", "electrician": "Construction & trades",
    "carpenter": "Construction & trades", "construction_company": "Construction & trades",
    "hvac": "Construction & trades", "roofer": "Construction & trades",
    "gardener": "Construction & trades", "consulting": "Consulting",
    "employment_agency": "Staffing & recruiting", "school": "Education",
    "educational_institution": "Education", "ngo": "Nonprofit", "association": "Nonprofit",
    "designer": "Design", "telecommunication": "Telecommunications",
}


def industry_for(entity: Entity) -> str:
    """The source's industry, else a label for the OSM business category."""
    if entity.extra.get("industry"):
        return str(entity.extra["industry"])
    cat = str(entity.extra.get("category") or "").strip().lower()
    if not cat or cat in ("business", "yes"):
        return ""
    return _OSM_INDUSTRY.get(cat, cat.replace("_", " ").capitalize())


# Location values that are not a city (job-board / profile placeholders).
_NOT_A_CITY = {"remote", "onsite", "on-site", "hybrid", "anywhere", "worldwide", "global",
               "earth", "internet", "online", "n/a", "na", "none"}


def _country_words() -> frozenset:
    from openleads.discover.geo import COUNTRY_NAMES
    words = {n.lower() for names in COUNTRY_NAMES.values() for n in names}
    return frozenset(words | {cc.lower() for cc in COUNTRY_NAMES})


_COUNTRIES = _country_words()


def city_of(entity: Entity) -> str:
    """The lead's city: the source's own city field, else the first part of its
    location — unless that part is really a country ("Germany") or a placeholder
    ("Remote"), which used to land in the City column."""
    city = str(entity.extra.get("city") or "").strip()
    if city:
        return city
    first = (entity.location or "").split(",")[0].strip()
    if not first:
        return ""
    low = first.lower().strip(".")
    country = str(entity.extra.get("country") or "").strip().lower()
    if low in _NOT_A_CITY or low == country or low in _COUNTRIES:
        return ""
    return first


def vertical_of(entity: Entity) -> str:
    """The source's vertical label for this entity (its own, else the source's)."""
    if entity.extra.get("vertical"):
        return str(entity.extra["vertical"])
    src = get_source(entity.source) if entity.source else None
    return getattr(src, "vertical", "") or ""


def entity_to_lead(entity: Entity, email_result) -> Lead:
    """Flatten an Entity + EmailResult into an output-ready Lead."""
    name = entity.full_name.strip()
    first, *rest = name.split() if name else [""]
    last = " ".join(rest)
    seniority, department = titles.classify(entity.title) if name else ("", "")
    found_phones = phones.split_tag(entity.links.get("phone") or entity.extra.get("phone") or "")
    return Lead(
        first_name=first,
        last_name=last,
        email=email_result.email,
        title=entity.title,
        organization=entity.organization,
        industry=industry_for(entity),
        employees=str(entity.extra.get("employees") or ""),
        linkedin_url=entity.links.get("linkedin", ""),
        city=city_of(entity),
        country=entity.extra.get("country", ""),
        website=entity.website,
        confidence=email_result.confidence,
        score=email_result.score,
        source=entity.source,
        vertical=vertical_of(entity),
        tier=email_result.tier,
        reasons=email_result.reasons,
        signals=email_result.signals,
        confidence_pct=email_result.confidence_pct,
        seniority=seniority,
        department=department,
        phone=found_phones[0] if found_phones else "",
        company_size=companysize.bucket(entity.extra.get("employees", "")),
        socials=dict(entity.extra.get("socials") or {}),
        contact_type="person" if name else "company",
    )


# Leave at least this much of the time budget for finding people, not profiling.
PROFILE_RESERVE_SECONDS = 15
PROFILE_TIMEOUT = 5


def apply_profile(lead: Lead, profile: dict | None) -> Lead:
    """Fold a company profile (see ``insights.company``) into ``lead``; never overwrite."""
    if not profile or profile.get("error"):
        return lead
    lead.technologies = list(profile.get("technologies") or lead.technologies or [])
    lead.socials = {**(profile.get("socials") or {}), **(lead.socials or {})}
    lead.description = lead.description or profile.get("description", "")
    lead.phone = lead.phone or profile.get("phone", "")
    lead.industry = lead.industry or profile.get("industry", "")
    lead.company_size = lead.company_size or profile.get("size", "")
    lead.employees = lead.employees or profile.get("employees", "")
    addr = profile.get("address") or {}
    lead.city = lead.city or addr.get("city", "")
    lead.country = lead.country or addr.get("country", "")
    if not lead.organization and profile.get("name"):
        lead.organization = profile["name"]
    if not lead.linkedin_url and not lead.first_name and lead.socials.get("linkedin"):
        lead.linkedin_url = lead.socials["linkedin"]   # company contact → company page
    return lead


def matches_filters(lead: Lead, query: Query) -> bool:
    """Seniority/department filters (empty filter = keep everything)."""
    if query.seniority and lead.seniority not in query.seniority:
        return False
    if query.department and lead.department not in query.department:
        return False
    return True


def build_leads(query: Query, cache=None, db=None, on_progress: ProgressFn = _noop, *,
                report: SearchReport | None = None) -> list[Lead]:
    """Run the pipeline for ``query`` and return up to ``query.count`` leads.

    ``db`` (an :class:`openleads.db.DB`) enables persistent per-domain pattern
    learning so accuracy compounds across runs. ``query.verified_only`` means
    "deliverable only" — it keeps only ``safe``-tier leads the engine is confident
    won't bounce.

    Entities are pulled from the source stream lazily and resolved concurrently in
    a small in-order window; a lead is emitted as soon as the head of the window is
    ready. ``query.budget`` is a real deadline: every network call is clamped to
    it, and when it passes the run keeps whatever already finished (in stream
    order), cancels the rest and returns — about a second after the budget at most.

    Pass ``report=SearchReport()`` to get the per-source run report filled in (also
    emitted as ``("source", SourceReport)`` and ``("report", SearchReport)`` progress
    events).
    """
    # Without a persistent cache (``--no-cache``, or none passed) a run-scoped memo
    # still makes each URL a single fetch per run; nothing is written to disk.
    use_cache = cache if (query.use_cache and cache is not None) else MemoryCache()
    if db is not None:
        from openleads import commons
        commons.refresh_if_stale(db)
    _http.clear_errors()
    budget = getattr(query, "budget", 0) or 0
    rep = report if report is not None else SearchReport()
    rep.query = runreport.query_dict(query)
    rep.requested = query.count
    rep.budget = budget
    t0 = time.monotonic()
    with _concurrency.deadline(budget), _concurrency.lifetime(), _http.run_scope(), \
            runreport.activate(rep, listener=lambda sr: on_progress("source", sr)):
        try:
            leads = _run(query, use_cache, db, on_progress, budget, rep)
        finally:
            rep.seconds = round(time.monotonic() - t0, 2)
    on_progress("report", rep)
    return leads


def _run(query: Query, use_cache, db, on_progress: ProgressFn, budget,
         rep: SearchReport) -> list[Lead]:
    gen, label = _entity_stream(query, use_cache, db, on_progress)
    profiles: dict = {}
    plock = threading.Lock()

    def profile_for(domain: str):
        if not getattr(query, "company_profile", True) or not domain or is_free_provider(domain):
            return None
        with plock:
            if domain in profiles:
                return profiles[domain]
        if _concurrency.remaining() < PROFILE_RESERVE_SECONDS:
            return None
        prof = fetch_profile(domain, cache=use_cache, timeout=PROFILE_TIMEOUT)
        with plock:
            profiles[domain] = prof
        return prof

    rules: dict = {}

    def outreach_for(domain: str) -> dict:
        """What ``domain``'s outreach.txt says, once per domain (same guard as profiles)."""
        if not getattr(query, "company_profile", True) or not domain or is_free_provider(domain):
            return {}
        with plock:
            if domain in rules:
                return rules[domain]
        if _concurrency.remaining() < PROFILE_RESERVE_SECONDS:
            return {}
        found = outreach_txt.lookup(domain, cache=use_cache or None)
        summary = found.summary() if found else {}
        with plock:
            rules[domain] = summary
        return summary

    # People at the same domain resolve one at a time, in stream order: each one
    # can teach the domain's email pattern to the next, so concurrent resolution
    # made emails and evidence depend on thread timing. It also means the second
    # person reuses the first one's MX / site fetches instead of racing them.
    turns = _concurrency.KeyedTurns()

    def resolve(entity: Entity, ticket: int):
        if entity.domain:
            with turns.turn(entity.domain, ticket):
                res = find_email(entity.full_name, entity.domain, cache=use_cache,
                                 db=db, links=entity.links, deep=query.deep,
                                 known_email=entity.extra.get("public_email"))
                good = res.tier != "bad"
                prof = profile_for(entity.domain) if good else None
                rule = outreach_for(entity.domain) if good else {}
            return res, prof, rule
        # Domain-less vertical (e.g. NPI): the public record is itself the value.
        return EmailResult(**_DOMAINLESS), None, {}

    leads: list[Lead] = []
    state = {"scanned": 0, "with_domain": 0}
    futility = max(25, query.count * 4)   # give up if nothing usable after this many
    workers = max(1, min(8, query.count))
    gen = iter(gen)
    pool = _concurrency.Pool(workers, name="openleads-resolve")
    window: deque = deque()                # (entity, future), in stream order
    pulled = 0
    exhausted = False
    stop = ""

    def take(entity: Entity, outcome) -> None:
        """Fold one resolved entity into the results (tier gates, profile, filters)."""
        state["scanned"] += 1
        result, profile, rule = outcome
        if entity.domain:
            state["with_domain"] += 1
            if result.tier == "bad":   # no MX / disposable / unguessable
                rep.dropped["undeliverable"] += 1
                return
        if query.verified_only and result.tier != "safe":
            rep.dropped["not_safe"] += 1
            return
        lead = apply_profile(entity_to_lead(entity, result), profile)
        if rule:
            lead.outreach = dict(rule)
        if not matches_filters(lead, query):
            rep.dropped["filtered"] += 1
            return
        leads.append(lead)
        sr = rep.sources.get(entity.source)
        if sr is None and len(rep.sources) == 1:
            sr = next(iter(rep.sources.values()))
        if sr is not None:
            sr.leads += 1
        on_progress("lead", lead)

    def take_finished_head() -> None:
        while window and window[0][1].done() and len(leads) < query.count:
            entity, fut = window.popleft()
            outcome = _outcome(fut)
            if outcome is not None:
                take(entity, outcome)
            if state["scanned"] % workers == 0:
                _scan(on_progress, state, leads)

    try:
        while True:
            take_finished_head()
            if len(leads) >= query.count:
                stop = "count_reached"
                break
            if not leads and state["scanned"] >= futility:
                stop = "futility"
                break
            if _concurrency.remaining() <= 0:
                stop = "budget"
                break
            # Keep the window full: pull the next entity from the stream lazily.
            if not exhausted and len(window) < workers * 2 and pulled < query.max_companies:
                try:
                    entity = next(gen)
                except StopIteration:
                    exhausted = True
                except _concurrency.BudgetExhausted:
                    exhausted = True
                except Exception as e:  # noqa: BLE001 — a broken stream ends the scan, not the run
                    exhausted = True
                    on_progress("phase", f"note: {label} stopped early ({type(e).__name__}: {e})")
                else:
                    pulled += 1
                    ticket = turns.ticket(entity.domain) if entity.domain else 0
                    window.append((entity, _concurrency.submit(pool, resolve, entity, ticket)))
                continue
            if not window:
                stop = "max_companies" if pulled >= query.max_companies else "exhausted"
                if _concurrency.remaining() <= 0:
                    stop = "budget"
                break
            # Nothing to pull right now: wait for the head of the window.
            left = _concurrency.remaining()
            try:
                window[0][1].result(timeout=None if left == math.inf else max(0.0, left))
            except FutureTimeout:
                stop = "budget"
                break
            except Exception:  # noqa: BLE001 — a failed resolve is skipped when taken
                pass
        if stop == "budget":
            # Keep the work that already finished, in stream order; drop the rest.
            for entity, fut in list(window):
                if len(leads) >= query.count:
                    break
                if fut.done():
                    outcome = _outcome(fut)
                    if outcome is not None:
                        take(entity, outcome)
            on_progress("phase", f"time budget ({budget}s) reached — returning "
                        f"{len(leads)} lead(s); raise it with --budget")
    finally:
        for _, fut in window:
            fut.cancel()
        turns.abort()             # a cancelled ticket must never block a running one
        pool.shutdown(wait=False)
        _close(gen)
        rep.scanned = state["scanned"]
        rep.leads = len(leads)
        rep.finish(stop or "exhausted")

    _scan(on_progress, state, leads)
    if stop == "futility":
        if state["with_domain"] == 0:
            on_progress("phase", f"{label}: these records carry no email "
                        "domain — try a source with emails (local · hn · yc).")
        else:
            on_progress("phase", f"{label}: no deliverable matches — try "
                        "without 'verified only' or a broader query.")
    _surface_errors(label, leads, on_progress)
    on_progress("phase", f"done: {len(leads)} lead(s)")
    return leads


def _outcome(fut):
    """A finished resolve future's ``(EmailResult, profile, outreach)``, or None."""
    if fut.cancelled():
        return None
    try:
        return fut.result(timeout=0)
    except Exception:  # noqa: BLE001 — one entity that can't resolve is skipped
        return None


def _close(gen) -> None:
    """Close a source stream now (its finally blocks cancel pending fetches)."""
    close = getattr(gen, "close", None)
    if close is None:
        return
    try:
        close()
    except Exception:  # noqa: BLE001 — cleanup must never mask the result
        pass


def _scan(on_progress: ProgressFn, state: dict, leads: list) -> None:
    on_progress("scan", {"scanned": state["scanned"], "found": len(leads),
                         "with_domain": state["with_domain"]})


def _entity_stream(query: Query, cache, db, on_progress: ProgressFn):
    """Resolve a ``(entity_iterator, label)`` for ``query``.

    A pinned ``query.source`` runs that one source (back-compat). Otherwise the
    federation layer fans the query out across the sources that fit its shape and
    expands companies into real people — the "one box that just works" path.
    """
    rep = runreport.current()
    if query.source and query.source != "auto":
        source = get_source(query.source)
        if source is None:
            raise ValueError(f"unknown source: {query.source!r}. Try `openleads sources`.")
        source.cache = cache
        on_progress("phase", f"source={source.name} ({source.vertical}) — searching…")
        if rep is not None:
            rep.set_plan([source.name], {source.name: "pinned with --source"})
        # Same wrapper as the federated path: errors and time attributed, a raising
        # source ends its stream instead of the run.
        return federation._instrument(source.name, source.search(query)), source.name

    names = federation.plan(query)
    if rep is not None:
        rep.set_plan(names, federation.plan_reasons(query, names))
    on_progress("phase", "federated search · " + " · ".join(names) + " …")
    gen = federation.search(query, cache=cache, db=db, on_progress=on_progress)
    return gen, "federated"


def _surface_errors(source_name: str, leads: list, on_progress: ProgressFn) -> None:
    """If we came up empty and a request failed, say why (instead of silence)."""
    if leads:
        return
    errs = _http.recent_errors()
    if not errs:
        return
    url, reason = errs[-1]
    host = url.split("/")[2] if "//" in url else url
    extra = " — set GITHUB_TOKEN for higher limits" if "github" in host else ""
    on_progress("phase", f"note: {host} returned {reason}{extra}")
