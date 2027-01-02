"""
The workspace JSON API — People, Companies, Lists, Tasks, Deals, Templates,
Sequences, saved searches, scoring, import and the home dashboard.

Every handler opens the local database, calls one ``openleads.workspace`` function
and returns plain JSON. Validation problems raise ``ValueError``, which the server
turns into a 400 with the message, so the UI can show it as-is.

Routes are collected in :data:`GET`, :data:`POST` and :data:`STREAM`, and merged
into the server's tables.
"""
from __future__ import annotations

import threading
import time
from typing import Callable

from openleads.db import DB

GET: dict = {}
POST: dict = {}
STREAM: dict = {}


def route(table: dict, path: str) -> Callable:
    """Register ``fn(db, payload)`` at ``path``; the wrapper owns the DB lifecycle."""
    def deco(fn):
        if table is STREAM:
            def handler(payload, emit):
                db = DB()
                try:
                    return fn(db, payload or {}, emit)
                finally:
                    db.close()
        else:
            def handler(payload=None):
                db = DB()
                try:
                    return fn(db, payload or {})
                finally:
                    db.close()
        handler.__name__ = fn.__name__
        handler.__doc__ = fn.__doc__
        table[path] = handler
        return fn
    return deco


def _int(v, default: int = 0) -> int:
    try:
        return int(v)
    except (TypeError, ValueError):
        return default


def _emails_from(db, p: dict) -> list:
    """A selection: explicit ``emails``, or every contact matching ``filters`` (``all``)."""
    from openleads.workspace import people
    if p.get("all"):
        return people.matching_emails(db, p.get("filters") or {})
    emails = p.get("emails") or []
    if isinstance(emails, str):
        emails = [e for e in emails.replace(",", " ").split() if e]
    return [str(e).lower().strip() for e in emails if str(e).strip()]


# --------------------------------------------------------------------------- #
# Meta + home                                                                 #
# --------------------------------------------------------------------------- #
@route(GET, "/api/meta")
def meta(db, p):
    """Vocabularies the UI renders: stages, seniorities, departments, sizes, …"""
    from openleads.automate.exporters import SINKS
    from openleads.insights import companysize, techstack, titles
    from openleads.workspace import lists, sequences, stages, tasks, templates
    return {
        "contact_stages": stages.as_options(stages.CONTACT_STAGES),
        "account_stages": stages.as_options(stages.ACCOUNT_STAGES),
        "deal_stages": stages.as_options(stages.DEAL_STAGES),
        "seniorities": [{"key": k, "label": v} for k, v in titles.SENIORITIES],
        "departments": [{"key": k, "label": v} for k, v in titles.DEPARTMENTS],
        "company_sizes": list(companysize.BUCKET_KEYS),
        "step_types": [{"key": k, "label": v} for k, v in sequences.STEP_TYPES],
        "task_kinds": [{"key": k, "label": v} for k, v in tasks.KINDS],
        "template_variables": [{"key": k, "label": d, "example": e}
                               for k, d, e in templates.VARIABLES],
        "technologies": list(techstack.NAMES),
        "list_colors": list(lists.COLORS),
        "export_sinks": list(SINKS),
        "export_formats": ["csv", "apollo", "hubspot", "json"],
    }


@route(GET, "/api/home")
def home(db, p):
    from openleads.workspace import stats
    return stats.home(db, days=_int(p.get("days"), 30) or 30)


@route(GET, "/api/today")
def today_get(db, p):
    from openleads import today
    return today.briefing(db)


# --- the ask box: plan first, then run the plan you saw ---------------------------- #
_PLANS: dict = {}          # id -> Plan, for plans shown in the browser and not yet run
_PLANS_MAX = 32
_PLANS_LOCK = threading.Lock()


def _keep_plan(plan) -> str:
    import secrets
    pid = secrets.token_urlsafe(9)
    with _PLANS_LOCK:          # the server answers each request on its own thread
        _PLANS[pid] = plan
        while len(_PLANS) > _PLANS_MAX:
            _PLANS.pop(next(iter(_PLANS)))
    return pid


@route(POST, "/api/ask/plan")
def ask_plan(db, p):
    """Read a request. A question about your workspace is answered; anything else comes
    back as a plan to look at. Nothing runs here."""
    from openleads import ask
    text = " ".join(str(p.get("text") or "").split())
    if not text:
        raise ValueError("type what you want first")
    if len(text) > 2000:
        raise ValueError("that request is too long")
    from openleads import cli_customers, cli_known, cli_log, cli_named, cli_xray
    who = cli_known.know_request(text)
    if who is not None:
        return {"kind": "answer", "answer": cli_known.answer(db, who)}
    looked = cli_xray.xray_request(text)
    if looked:
        return {"kind": "answer", "answer": cli_xray.answer(looked)}
    history = cli_log.log_request(text)
    if history:
        return {"kind": "answer", "answer": cli_log.answer(*history)}
    named_site = cli_named.named_request(text)
    if named_site:
        return _named_answer(named_site)
    like = cli_customers.like_request(text)
    if like:
        return _customers_plan(text, *like, like=True)
    site = cli_customers.from_request(text)
    if site:
        return _customers_plan(text, *site)
    if ask.is_question(text):
        reply = ask.question(text, db)
        if reply:
            return {"kind": "answer", "answer": reply}
    plan = ask.make_plan(text, live=False, sequence_names=ask._sequence_names(db),
                         use_model=True)
    shown = {k: v for k, v in plan.to_dict().items() if k != "graph"}
    shown["steps"] = [ask.web_step(step) for step in plan.steps]
    return {"kind": "plan", "id": _keep_plan(plan), "plan": shown,
            "runnable": plan.kind != "unsupported"}


@route(STREAM, "/api/ask/run")
def ask_run(db, p, emit):
    """Run a plan from :func:`ask_plan`, once. Never live: emails it writes wait for
    your approval on Today."""
    from openleads import ask
    plan = _PLANS.pop(str(p.get("id") or ""), None)
    if plan is None:
        emit({"type": "error", "message": "That plan is gone. Ask again to get a fresh one."})
        return
    from openleads import customers
    if isinstance(plan, customers.CustomerPlan):
        _customers_run(db, plan, emit)
        return
    if plan.kind == "unsupported":
        emit({"type": "error", "message": f"Use: {plan.suggestion}"})
        return
    if plan.needs_yes and p.get("confirmed") is not True:
        emit({"type": "error", "message": "The model read this as more than a search. "
                                          "Say yes to that first."})
        return
    result = ask.run_plan(plan, live=False, db=db, emit=emit)
    emit({"type": "done", "result": result, "answer": ask.answer(result, web=True),
          "counts": _today_counts(db)})


CUSTOMERS_PER_BUYER = 10


def _read_named(domain: str):
    from openleads import named
    from openleads.cache.store import Cache
    cache = Cache()
    try:
        return named.read(domain, cache=cache)
    finally:
        cache.close()


def _named_answer(domain: str) -> dict:
    """"who uses linear.app": the customers that site names, each with its source."""
    res = _read_named(domain)
    if res.error:
        return {"kind": "answer", "answer": f"{res.error.capitalize()}. Some sites block "
                                            "automated reads."}
    if not res.names:
        return {"kind": "answer", "answer": (
            f"{res.site} doesn't name any customers that OpenLeads can read, on its homepage"
            + (" or customers page" if len(res.pages) > 1 else "")
            + ". Logos drawn without a name can't be read.")}
    sites = sum(1 for n in res.names if n.domain)
    return {"kind": "answer", "named": res.to_dict(), "answer": (
        f"{res.site} names {len(res.names)} customers on its site, {sites} with a website: "
        "linked from the case study or logo, the name itself, or that site's own title. "
        "Nothing is saved until you say so.")}


@route(POST, "/api/named/save")
def named_save(db, p):
    """Save the customers a site names (the ones with a website) as companies on a list."""
    from openleads import customers, named
    domain = customers.clean_domain(str(p.get("site") or ""))
    if not domain:
        raise ValueError("which site?")
    res = _read_named(domain)
    if not res.names:
        raise ValueError(res.error or f"{domain} names no customers that can be read")
    return named.save(res, db)


def _customers_plan(text: str, domain: str, place: str, like: bool = False) -> dict:
    """"find customers for acme.com": read the site, show who buys it with quotes.
    "find more like acme.com": what kind of business it is, and more of them."""
    from openleads import customers
    from openleads.cache.store import Cache
    cache = Cache()
    try:
        plan = customers.lookalike(domain, place=place, cache=cache) if like else \
            customers.plan(domain, place=place, use_model=True, cache=cache)
    finally:
        cache.close()
    if plan.error:
        return {"kind": "answer", "answer": (
            f"I couldn't read {domain}. Some sites block automated reads. Describe the "
            "business instead, like \"dentists in Austin\".")}
    if like and not plan.audiences:
        return {"kind": "answer", "answer": (
            f"I couldn't tell what kind of business {domain} is from its site. Describe it "
            "instead, like \"dentists in Austin\".")}
    steps = [f"Find {CUSTOMERS_PER_BUYER} {'more ' if like else ''}{a.search}, deliverable "
             "emails only" for a in plan.runnable()]
    if steps:
        steps.append(f"Save them to the list \u201c{customers.plan_list(plan)}\u201d")
    notes = list(plan.notes)
    if any(a.needs_place for a in plan.audiences):
        notes = [n for n in notes if not n.startswith("Local businesses need a place")]
        ask_again = f"more like {domain} in Austin" if like else f"customers for {domain} in Austin"
        notes.append(f"Local businesses need a place. Ask again with one: "
                     f"\u201c{ask_again}\u201d.")
    shown = {"text": text, "kind": "customers", "steps": steps, "confirm": False,
             "suggestion": "", "schedule": "", "by": plan.by, "needs_yes": False,
             "product": plan.product, "notes": notes, "site": plan.domain, "like": like,
             "buyers": [{"who": a.who, "search": a.search, "quote": a.quote,
                         "needs_place": a.needs_place} for a in plan.audiences]}
    return {"kind": "plan", "id": _keep_plan(plan), "plan": shown,
            "runnable": bool(plan.runnable())}


def _customers_run(db, plan, emit) -> None:
    from openleads import customers
    from openleads.cache.store import Cache

    def progress(kind, payload):
        if kind == "audience":
            emit({"type": "phase", "message": f"Looking for {payload.search}"})
        elif kind == "phase":
            emit({"type": "phase", "message": str(payload)})
        elif kind == "lead":
            emit({"type": "lead"})

    cache = Cache()
    try:
        res = customers.find(plan, CUSTOMERS_PER_BUYER, cache=cache, db=db,
                             on_progress=progress)
    finally:
        cache.close()
    leads = res["leads"]
    parts = [f"{n} {who}" for who, n in res["by_audience"].items() if n]
    name = customers.plan_list(plan)
    answer = (f"Found {len(leads)} {'person' if len(leads) == 1 else 'people'}: "
              f"{', '.join(parts)}. They're in the list \u201c{name}\u201d." if leads else
              "Nobody came back this time. Try another place, or describe your customer "
              "in your own words.")
    result = {"ok": bool(leads), "leads": len(leads),
              "verified": sum(1 for x in leads if getattr(x, "tier", "") == "safe"),
              "drafts_waiting": 0, "sent": 0, "workflow": "", "message": "",
              "list": name if leads else ""}
    emit({"type": "done", "result": result, "answer": answer, "counts": _today_counts(db)})


@route(GET, "/api/today/line")
def today_line(db, p):
    """The model's one-line read of the morning; fetched after the page is up, since
    it can take a while the first time."""
    from openleads import today
    return {"line": today.morning_line(db)}


def _today_counts(db) -> dict:
    from openleads import today
    return today.briefing(db)["counts"]


@route(GET, "/api/drafts/waiting")
def drafts_waiting(db, p):
    """Every first email waiting for a yes (Today shows the first twenty)."""
    from openleads.workspace import drafts
    limit = max(1, min(_int(p.get("limit"), 200), 500))
    return {"drafts": drafts.waiting(db, limit=limit), "count": drafts.count_waiting(db)}


@route(POST, "/api/drafts/approve")
def drafts_approve(db, p):
    """Send a waiting first email (with optional edits). This really sends."""
    from openleads.workspace import drafts
    res = drafts.approve(db, p.get("id"), subject=p.get("subject"), body=p.get("body"))
    return {**res, "counts": _today_counts(db)}


@route(POST, "/api/drafts/skip")
def drafts_skip(db, p):
    from openleads.workspace import drafts
    return {**drafts.skip(db, p.get("id")), "counts": _today_counts(db)}


@route(POST, "/api/today/snooze")
def today_snooze(db, p):
    from openleads import today
    from openleads.workspace import tasks
    until = tasks.parse_due(p.get("until") or "tomorrow")
    out = today.snooze(db, str(p.get("kind") or ""), str(p.get("ref") or ""), until)
    return {"ok": True, "snoozed": out, "counts": _today_counts(db)}


@route(POST, "/api/replies/done")
def replies_done(db, p):
    from openleads.outreach import replies
    email = str(p.get("email") or "").strip().lower()
    if not email:
        raise ValueError("give the contact's email")
    replies.mark_done(db, email)
    return {"ok": True, "counts": _today_counts(db)}


@route(GET, "/api/analytics/replies")
def analytics_replies(db, p):
    from openleads.workspace import stats
    return stats.reply_breakdown(db, min_contacted=max(1, _int(p.get("min"), 1)))


@route(POST, "/api/backup")
def backup(db, p):
    """Snapshot the workspace into ~/.openleads/backups/ (never a path from the browser)."""
    from openleads.config import home
    folder = home() / "backups"
    res = db.backup(folder)
    backups = sorted(folder.glob("openleads-*.db"))
    return {"ok": True, **res, "count": len(backups)}


@route(GET, "/api/backups")
def backups_list(db, p):
    from openleads.config import home
    folder = home() / "backups"
    rows = [{"name": f.name, "bytes": f.stat().st_size, "ts": f.stat().st_mtime}
            for f in sorted(folder.glob("openleads-*.db"), reverse=True)] if folder.exists() else []
    return {"folder": str(folder), "backups": rows[:20], "db": db.path}


@route(GET, "/api/health")
def health(db, p):
    from openleads.workspace import stats
    return stats.health(db)


# --------------------------------------------------------------------------- #
# People                                                                      #
# --------------------------------------------------------------------------- #
@route(POST, "/api/people/search")
def people_search(db, p):
    from openleads.workspace import people
    res = people.search(db, p.get("filters") or {}, sort=p.get("sort") or "updated",
                        direction=p.get("direction") or "desc", page=_int(p.get("page"), 1),
                        per_page=_int(p.get("per_page"), 50))
    if p.get("facets"):
        res["facets"] = people.facets(db, p.get("filters") or {})
    return res


@route(POST, "/api/people/facets")
def people_facets(db, p):
    from openleads.workspace import people
    return people.facets(db, p.get("filters") or {})


@route(GET, "/api/people/get")
def people_get(db, p):
    from openleads.workspace import people
    d = people.detail(db, p.get("email") or "")
    if d is None:
        raise ValueError("no such contact")
    return d


@route(POST, "/api/people/create")
def people_create(db, p):
    from openleads.workspace import people, scoring
    row = people.create(db, p.get("contact") or p)
    scoring.rescore(db, [row["email"]])
    return {"ok": True, "contact": people.get(db, row["email"])}


@route(POST, "/api/people/update")
def people_update(db, p):
    from openleads.workspace import people, scoring
    row = people.update(db, p.get("email") or "", p.get("fields") or {})
    if row is None:
        raise ValueError("no such contact")
    scoring.rescore(db, [row["email"]])
    return {"ok": True, "contact": people.get(db, row["email"])}


@route(GET, "/api/people/receipt")
def people_receipt(db, p):
    """Everything kept about one person, and the same as a reply you can send them."""
    from openleads.outreach import glassbox
    r = glassbox.receipt(db, p.get("email") or "")
    if r is None:
        raise ValueError("no such contact")
    return {"receipt": r, "text": glassbox.receipt_text(r)}


@route(POST, "/api/people/erase")
def people_erase(db, p):
    """Delete everything about one person and never add them again."""
    from openleads.outreach import glassbox
    email = str(p.get("email") or "").strip().lower()
    if "@" not in email:
        raise ValueError("an email address is required")
    return {"ok": True, **glassbox.erase(db, email)}


@route(GET, "/api/signals")
def signals_recent(db, p):
    """Recent signals with their evidence."""
    from openleads import signals
    from openleads.signals import act
    rows = signals.recent(db, limit=int(p.get("limit") or 30), kind=str(p.get("kind") or ""))
    waiting = act.waiting_by_signal(db)
    for r in rows:
        r["drafts_waiting"] = waiting.get(r["id"], 0)
    counts = {r["kind"]: r["n"] for r in db.query("SELECT kind, COUNT(*) AS n FROM signals "
                                                  "GROUP BY kind")}
    return {"signals": rows, "unseen": signals.unseen(db), "counts": counts}


@route(POST, "/api/signals/draft")
def signals_draft(db, p):
    """Draft emails about one signal to the people saved there; they wait in Today."""
    from openleads.signals import act
    out = act.draft(db, p.get("id"), limit=min(10, int(p.get("limit") or act.LIMIT)))
    return {**out, "counts": _today_counts(db)}


@route(POST, "/api/signals/seen")
def signals_seen(db, p):
    from openleads import signals
    return {"ok": True, "marked": signals.mark_seen(db)}


@route(POST, "/api/signals/openings")
def signals_openings(db, p):
    """Places newly added to the map, e.g. {"search": "gyms in Austin", "days": 7}."""
    from openleads.signals import openings
    try:
        out = openings.check(db, str(p.get("search") or ""), days=int(p.get("days") or 7))
    except OSError as e:
        raise ValueError(str(e)) from None
    return {"ok": True, **out}


@route(POST, "/api/signals/stack")
def signals_stack(db, p):
    """Re-check the companies' websites for tool changes."""
    from openleads.signals import stack
    return {"ok": True, **stack.check(db, domains=p.get("domains") or None)}


@route(POST, "/api/signals/hiring")
def signals_hiring(db, p):
    """Look at the companies' public job boards for new postings."""
    from openleads.signals import hiring
    return {"ok": True, **hiring.check(db, domains=p.get("domains") or None)}


@route(POST, "/api/signals/new-sites")
def signals_new_sites(db, p):
    """Look up the companies' domains in the certificate logs for new sites."""
    from openleads.signals import certs
    return {"ok": True, **certs.check(db, domains=p.get("domains") or None)}


@route(POST, "/api/signals/repos")
def signals_repos(db, p):
    """Look for new public repos at the companies' GitHub organizations."""
    from openleads.signals import building
    return {"ok": True, **building.check(db, domains=p.get("domains") or None)}


@route(POST, "/api/signals/changelog")
def signals_changelog(db, p):
    """Check changelog and release-notes pages for workspace companies."""
    from openleads.signals import shipping
    return {"ok": True, **shipping.check(db, domains=p.get("domains") or None)}


@route(POST, "/api/signals/customers")
def signals_customers(db, p):
    """Re-read the sites watched with customers-of for customers they newly name."""
    from openleads.signals import rivals
    return {"ok": True, **rivals.check(db, sites=p.get("domains") or None)}


@route(POST, "/api/named/watch")
def named_watch(db, p):
    """Watch a site for customers it newly names; what it names now is the start."""
    from openleads import customers
    from openleads.signals import rivals
    domain = customers.clean_domain(str(p.get("site") or ""))
    if not domain:
        raise ValueError("which site?")
    res = _read_named(domain)
    if res.error:
        raise ValueError(res.error)
    rivals.watch(db, res)
    return {"ok": True, "site": domain, "names": len(res.names), "watched": rivals.watched(db)}


# --- who you already know ------------------------------------------------------------ #
@route(GET, "/api/known")
def known_get(db, p):
    """What the map holds, and your saved companies where you already know someone."""
    from openleads import known
    from openleads.outreach import providers
    cfg = providers.imap_config()
    rows = known.warm(db)
    return {**known.summary(db), "total": len(rows),
            "mailbox": bool(cfg.get("host") and cfg.get("user") and cfg.get("password")),
            "companies": [{"domain": c["domain"], "name": c["name"],
                           "people": [k.to_dict() for k in c["people"][:8]]} for c in rows[:100]]}


@route(POST, "/api/known/import")
def known_import(db, p):
    """A LinkedIn Connections.csv, contacts CSV or .vcf, sent as text."""
    from openleads import known
    source, people = known.parse_file(str(p.get("name") or "")[:200], str(p.get("text") or ""))
    return {"ok": True, "source": source, "people": known.store(db, source, people)}


@route(POST, "/api/known/mail")
def known_mail(db, p):
    """Read the connected mailbox's From, To, Cc and Date lines, read-only."""
    from openleads import known
    try:
        people = known.read_mailbox()
    except Exception as e:  # noqa: BLE001 (login, network, or a server's own refusal)
        raise ValueError(str(e) or "The mailbox didn't answer.") from e
    return {"ok": True, "source": "mail", "people": known.store(db, "mail", people)}


@route(POST, "/api/known/intro")
def known_intro(db, p):
    """A note to someone you know, to edit and send yourself."""
    from openleads import known, settings
    domain = str(p.get("domain") or "").lower().strip()
    acc = db.query_one("SELECT name FROM accounts WHERE domain=?", (domain,)) or {}
    people = known.at(db, domain, acc.get("name") or "")
    want = str(p.get("name") or "")
    k = next((x for x in people if x.name == want), people[0] if people else None)
    if k is None:
        raise ValueError("nobody you know there")
    return known.intro(k, acc.get("name") or domain, str(settings.get("sender_context") or ""),
                       str(settings.get("sender_name") or ""))


@route(POST, "/api/known/forget")
def known_forget(db, p):
    from openleads import known
    return {"ok": True, "forgotten": known.forget(db)}


@route(GET, "/api/signals/digest")
def signals_digest_preview(db, p):
    """What the next digest would say, and where it would go."""
    from openleads import settings
    from openleads.signals import digest
    rows = digest.pending(db)
    url = settings.get("notify_webhook") or ""
    return {"webhook": digest.flavor(url) if url else "", "on": bool(settings.get("signals_digest")),
            "hour": int(settings.get("signals_digest_hour") or 0),
            **(digest.compose(rows) if rows else {"title": "", "text": "", "count": 0})}


@route(POST, "/api/signals/digest")
def signals_digest_send(db, p):
    """Post the digest now (to ``url`` if given, else notify_webhook)."""
    from openleads.signals import digest
    return {"ok": True, **digest.send(db, url=(p.get("url") or "").strip())}


@route(POST, "/api/signals/news")
def signals_news(db, p):
    """Ask Hacker News about the companies' sites: launches and front-page stories."""
    from openleads.signals import news
    return {"ok": True, **news.check(db, domains=p.get("domains") or None)}


@route(GET, "/api/autopilot")
def autopilot_status(db, p):
    """The constitution in force, today's budget, and the ledger with its chain check."""
    from openleads.autopilot import constitution, ledger
    return {**constitution.status(db),
            "entries": ledger.recent(db, limit=int(p.get("limit") or 25))}


@route(POST, "/api/autopilot/init")
def autopilot_init(db, p):
    """Write the starter constitution.toml; an existing file is never replaced."""
    from openleads.autopilot import constitution
    path = constitution.path()
    if path.exists():
        raise ValueError(f"{path} already exists; edit it there")
    path.write_text(constitution.STARTER, encoding="utf-8")
    return {"ok": True, **constitution.status(db)}


@route(GET, "/api/commons")
def commons_status(db, p):
    """How many Commons formats this workspace holds, and what it could share."""
    from openleads import commons
    return {**commons.status(db), "export": commons.export_summary(db)}


@route(POST, "/api/commons/pull")
def commons_pull(db, p):
    """Download the Commons. On failure what was there stays."""
    from openleads import commons
    try:
        out = commons.pull(db)
    except OSError as e:
        raise ValueError(f"couldn't reach the Commons: {e}") from None
    return {"ok": True, **out, **commons.status(db)}


@route(POST, "/api/people/tags")
def people_tags(db, p):
    from openleads.workspace import tags
    return {"ok": True, "tags": tags.set_tags(db, p.get("email") or "", p.get("tags") or [])}


@route(POST, "/api/people/bulk")
def people_bulk(db, p):
    from openleads.workspace import people
    emails = _emails_from(db, p)
    return {"ok": True, **people.bulk(db, emails, p.get("action") or "", p.get("value"))}


# --------------------------------------------------------------------------- #
# Companies                                                                   #
# --------------------------------------------------------------------------- #
@route(POST, "/api/companies/search")
def companies_search(db, p):
    from openleads.workspace import companies
    res = companies.search(db, p.get("filters") or {}, sort=p.get("sort") or "people",
                           direction=p.get("direction") or "desc", page=_int(p.get("page"), 1),
                           per_page=_int(p.get("per_page"), 50))
    if p.get("facets"):
        res["facets"] = companies.facets(db, p.get("filters") or {})
    return res


@route(GET, "/api/companies/get")
def companies_get(db, p):
    from openleads.workspace import companies
    d = companies.detail(db, p.get("domain") or "")
    if d is None:
        raise ValueError("no such company")
    return d


@route(POST, "/api/companies/create")
def companies_create(db, p):
    from openleads.workspace import companies
    fields = {k: v for k, v in (p.get("fields") or {}).items()}
    return {"ok": True, "company": companies.create(db, p.get("domain") or "",
                                                    p.get("name") or "", **fields)}


@route(POST, "/api/companies/update")
def companies_update(db, p):
    from openleads.workspace import companies
    row = companies.update(db, p.get("domain") or "", p.get("fields") or {})
    if row is None:
        raise ValueError("no such company")
    return {"ok": True, "company": row}


@route(POST, "/api/companies/bulk")
def companies_bulk(db, p):
    from openleads.workspace import companies
    domains = p.get("domains") or []
    if p.get("all"):
        domains = [r["domain"] for r in companies.search(
            db, p.get("filters") or {}, per_page=500)["rows"]]
    return {"ok": True, **companies.bulk(db, domains, p.get("action") or "", p.get("value"))}


@route(POST, "/api/companies/profile")
def companies_profile(db, p):
    """Fetch a company's homepage profile (one cached GET) and fold it in."""
    from openleads.cache.store import Cache
    from openleads.insights.company import fetch_profile
    from openleads.workspace import companies, scoring
    domain = (p.get("domain") or "").lower().strip()
    if not domain:
        raise ValueError("domain is required")
    cache = Cache()
    try:
        prof = fetch_profile(domain, cache=cache, refresh=bool(p.get("refresh")))
    finally:
        cache.close()
    if prof.get("error"):
        return {"ok": False, "error": f"{domain}: {prof['error']}", "profile": prof}
    acc = companies.apply_profile(db, domain, prof)
    scoring.rescore(db, [r["email"] for r in db.query("SELECT email FROM leads WHERE domain=?",
                                                       (domain,))])
    return {"ok": True, "company": acc, "profile": prof}


@route(STREAM, "/api/companies/enrich")
def companies_enrich(db, p, emit):
    """Profile many companies, streaming one event per domain."""
    from openleads.cache.store import Cache
    from openleads.insights.company import fetch_profile
    from openleads.workspace import companies, scoring
    domains = p.get("domains") or companies.needs_profile(db, limit=_int(p.get("limit"), 25) or 25)
    emit({"type": "phase", "message": f"profiling {len(domains)} companies…"})
    cache = Cache()
    ok = 0
    try:
        for d in domains:
            prof = fetch_profile(d, cache=cache, refresh=bool(p.get("refresh")))
            if prof.get("error"):
                emit({"type": "company", "domain": d, "ok": False, "error": prof["error"]})
                continue
            acc = companies.apply_profile(db, d, prof)
            ok += 1
            emit({"type": "company", "domain": d, "ok": True,
                  "technologies": acc["technologies"], "name": acc["name"]})
    finally:
        cache.close()
    scoring.rescore(db)
    emit({"type": "done", "count": len(domains), "profiled": ok})


# --------------------------------------------------------------------------- #
# Lists, tags, notes, activity                                                #
# --------------------------------------------------------------------------- #
@route(GET, "/api/lists")
def lists_all(db, p):
    from openleads.workspace import lists
    return {"lists": lists.all_lists(db, p.get("kind") or None)}


@route(POST, "/api/lists/save")
def lists_save(db, p):
    from openleads.workspace import lists
    if p.get("id"):
        row = lists.update(db, p["id"], name=p.get("name"), description=p.get("description"),
                           color=p.get("color"))
        if row is None:
            raise ValueError("no such list")
        return {"ok": True, "list": row}
    return {"ok": True, "list": lists.create(db, p.get("name") or "", p.get("kind") or "people",
                                             p.get("description") or "", p.get("color") or "")}


@route(POST, "/api/lists/delete")
def lists_delete(db, p):
    from openleads.workspace import lists
    return {"ok": lists.delete(db, p.get("id"))}


@route(POST, "/api/lists/add")
def lists_add(db, p):
    """Add a selection to a list (by id, or by name — created if new)."""
    from openleads.workspace import lists
    kind = p.get("kind") or "people"
    lst = lists.get(db, p.get("id")) if p.get("id") else \
        lists.ensure(db, p.get("name") or "", kind)
    if not lst:
        raise ValueError("no such list")
    refs = p.get("refs") or (_emails_from(db, p) if lst["kind"] == "people" else [])
    added = lists.add(db, lst["id"], refs)
    return {"ok": True, "added": added, "list": lists.get(db, lst["id"])}


@route(POST, "/api/lists/remove")
def lists_remove(db, p):
    from openleads.workspace import lists
    return {"ok": True, "removed": lists.remove(db, p.get("id"), p.get("refs") or [])}


@route(GET, "/api/tags")
def tags_all(db, p):
    from openleads.workspace import tags
    return {"tags": tags.all_tags(db)}


@route(POST, "/api/tags/rename")
def tags_rename(db, p):
    from openleads.workspace import tags
    return {"ok": True, "count": tags.rename(db, p.get("old") or "", p.get("new") or "")}


@route(POST, "/api/tags/delete")
def tags_delete(db, p):
    from openleads.workspace import tags
    return {"ok": True, "count": tags.delete(db, p.get("tag") or "")}


@route(POST, "/api/notes/add")
def notes_add(db, p):
    from openleads.workspace import notes
    return {"ok": True, "note": notes.add(db, p.get("ref_type") or "contact", p.get("ref"),
                                          p.get("body") or "", bool(p.get("pinned")))}


@route(POST, "/api/notes/update")
def notes_update(db, p):
    from openleads.workspace import notes
    row = notes.update(db, p.get("id"), body=p.get("body"),
                       pinned=p.get("pinned") if "pinned" in p else None)
    if row is None:
        raise ValueError("no such note")
    return {"ok": True, "note": row}


@route(POST, "/api/notes/delete")
def notes_delete(db, p):
    from openleads.workspace import notes
    return {"ok": notes.delete(db, p.get("id"))}


@route(GET, "/api/activity")
def activity_feed(db, p):
    """A record's timeline (``ref_type`` + ``ref``) or the workspace feed."""
    from openleads.workspace import activity
    limit = max(1, min(_int(p.get("limit"), 50), 500))
    if p.get("ref_type") and p.get("ref"):
        return {"activity": activity.timeline(db, p["ref_type"], p["ref"], limit=limit)}
    kinds = [k for k in (p.get("kinds") or "").split(",") if k]
    before = p.get("before")
    try:
        before = float(before) if before not in (None, "") else None
    except ValueError:
        raise ValueError("before must be a timestamp") from None
    out = {"activity": activity.recent(db, limit=limit, kinds=kinds or None, before=before,
                                       ref_type=p.get("type") or None)}
    if p.get("counts"):
        out["counts"] = activity.counts_by_kind(db, since=time.time() - 30 * 86400)
        out["kinds"] = [{"key": k, "label": v[0], "icon": v[1]} for k, v in activity.KINDS.items()]
    return out


# --------------------------------------------------------------------------- #
# Tasks + deals                                                               #
# --------------------------------------------------------------------------- #
@route(GET, "/api/tasks")
def tasks_list(db, p):
    from openleads.workspace import tasks
    bucket = p.get("bucket") or "open"
    if bucket not in tasks.BUCKETS:
        raise ValueError(f"bucket must be one of {tasks.BUCKETS}")
    return {"tasks": tasks.list_tasks(db, bucket, kind=p.get("kind") or None,
                                      contact=p.get("contact") or None),
            "counts": tasks.counts(db)}


@route(POST, "/api/tasks/save")
def tasks_save(db, p):
    from openleads.workspace import tasks
    if p.get("id"):
        row = tasks.update(db, p["id"], p)
        if row is None:
            raise ValueError("no such task")
        return {"ok": True, "task": row}
    return {"ok": True, "task": tasks.create(
        db, p.get("title") or "", kind=p.get("kind") or "todo", contact=p.get("contact") or "",
        account=p.get("account") or "", due=p.get("due"), note=p.get("note") or "",
        priority=p.get("priority") or "normal", deal_id=p.get("deal_id"))}


def _task_action(fn_name: str):
    def handler(db, p):
        from openleads.workspace import tasks
        row = getattr(tasks, fn_name)(db, p.get("id"))
        if row is None:
            raise ValueError("no such task")
        return {"ok": True, "task": row, "counts": tasks.counts(db)}
    handler.__name__ = f"tasks_{fn_name}"
    return handler


for _name in ("complete", "skip", "reopen"):
    route(POST, f"/api/tasks/{_name}")(_task_action(_name))


@route(POST, "/api/tasks/delete")
def tasks_delete(db, p):
    from openleads.workspace import tasks
    return {"ok": tasks.delete(db, p.get("id"))}


@route(GET, "/api/deals")
def deals_board(db, p):
    from openleads.workspace import deals
    return deals.board(db, q=p.get("q") or None, owner=p.get("owner") or None)


@route(POST, "/api/deals/save")
def deals_save(db, p):
    from openleads.workspace import deals
    if p.get("id"):
        row = deals.update(db, p["id"], p)
        if row is None:
            raise ValueError("no such deal")
        return {"ok": True, "deal": row}
    return {"ok": True, "deal": deals.create(
        db, p.get("name") or "", account=p.get("account") or "", contact=p.get("contact") or "",
        stage=p.get("stage") or "qualify", amount=p.get("amount"),
        currency=p.get("currency") or "USD", close_date=p.get("close_date") or "",
        owner=p.get("owner") or "", note=p.get("note") or "")}


@route(POST, "/api/deals/move")
def deals_move(db, p):
    from openleads.workspace import deals
    pos = p.get("position")
    row = deals.move(db, p.get("id"), p.get("stage") or "",
                     float(pos) if pos not in (None, "") else None)
    if row is None:
        raise ValueError("no such deal")
    return {"ok": True, "deal": row}


@route(POST, "/api/deals/delete")
def deals_delete(db, p):
    from openleads.workspace import deals
    return {"ok": deals.delete(db, p.get("id"))}


# --------------------------------------------------------------------------- #
# Templates + sequences                                                       #
# --------------------------------------------------------------------------- #
@route(GET, "/api/templates")
def templates_all(db, p):
    from openleads.workspace import templates
    return {"templates": templates.list_templates(db, p.get("category") or None)}


@route(POST, "/api/templates/save")
def templates_save(db, p):
    from openleads.workspace import templates
    if p.get("id"):
        row = templates.update(db, p["id"], p)
        if row is None:
            raise ValueError("no such template")
        return {"ok": True, "template": row}
    return {"ok": True, "template": templates.create(db, p.get("name") or "",
                                                     p.get("subject") or "", p.get("body") or "",
                                                     p.get("category") or "")}


@route(POST, "/api/templates/delete")
def templates_delete(db, p):
    from openleads.workspace import templates
    return {"ok": templates.delete(db, p.get("id"))}


_SAMPLE = {"email": "jane@acme.example", "first_name": "Jane", "last_name": "Doe",
           "title": "VP of Sales", "organization": "Acme", "city": "Austin", "country": "US",
           "industry": "Software"}


@route(POST, "/api/templates/preview")
def templates_preview(db, p):
    """Render a subject/body for one contact (or a sample) and lint it."""
    from openleads.workspace import templates
    contact = db.get_lead(p["email"]) if p.get("email") else None
    sender = {"sender_context": p["context"]} if p.get("context") else None
    draft, missing = templates.render_draft(p.get("subject") or "", p.get("body") or "",
                                            contact or _SAMPLE, sender)
    return {"draft": draft.to_dict(), "missing": missing, "sample": contact is None,
            "unknown": templates.unknown_variables((p.get("subject") or "") + "\n"
                                                   + (p.get("body") or ""))}


@route(POST, "/api/templates/generate")
def templates_generate(db, p):
    """Write a reusable step with {{variables}}: ``{angle, step, tone, final}``."""
    from openleads.writing import generate_template
    step = max(1, _int(p.get("step"), 1) or 1)
    return generate_template(angle=p.get("angle") or None, step=step,
                             tone=p.get("tone") or None, final=bool(p.get("final")),
                             settings={"sender_context": p["context"]} if p.get("context") else None)


@route(POST, "/api/templates/improve")
def templates_improve(db, p):
    """Fix what the quality gate flags in a subject/body, keeping its {{variables}}."""
    from openleads.writing import improve_template
    return improve_template(p.get("subject") or "", p.get("body") or "",
                            llm=bool(p.get("llm")))


@route(GET, "/api/ai")
def ai_status(db, p):
    """The connected model and what this machine could use (no paths or keys)."""
    from openleads import ai
    m = ai.resolve()
    return {"current": ({"provider": m.provider, "model": m.model, "label": m.label}
                        if m else None),
            "problem": ai.problem(),
            "detected": [{"provider": d["provider"], "kind": d["kind"], "label": d["label"]}
                         for d in ai.detect()]}


@route(POST, "/api/ai/test")
def ai_test(db, p):
    """One tiny call to the connected model: is it working?"""
    from openleads import ai
    m = ai.resolve()
    if m is None:
        return {"ok": False, "detail": ai.problem() or "No model connected."}
    t0 = time.time()
    try:
        text = ai.chat([{"role": "system", "content": "Reply with the single word: ready"},
                        {"role": "user", "content": "Are you there?"}], m, max_tokens=20,
                       temperature=0)
    except ai.AIError as e:
        return {"ok": False, "detail": ai.public_error(str(e))}
    return {"ok": True, "detail": f"{m.label} answered {text[:30]!r} in {time.time() - t0:.1f}s"}


@route(POST, "/api/ai/use")
def ai_use(db, p):
    """Switch the model, but only if it answers a test message (like `setup ai`)."""
    from openleads import ai, cli_ai
    from openleads import settings as st
    provider = str(p.get("provider") or "").lower()
    if provider not in cli_ai.CHOICES:
        raise ValueError(f"unknown provider '{provider}'")
    if provider == "off":
        st.set("ai_provider", "off")
        return {"ok": True, "detail": "No model: built-in rules do the work."}
    m = ai.resolve({"ai_provider": provider, "ai_provider_model": ""})
    if m is None:
        return {"ok": False, "detail": ai.problem_for(provider)}
    ok, detail = cli_ai.test_call(m)
    if not ok:
        return {"ok": False, "detail": ai.public_error(detail)}
    st.set("ai_provider", provider)
    if provider not in ("openrouter", "ollama", "custom"):
        st.set("ai_provider_model", "")
    return {"ok": True, "detail": f"{m.label} {detail}"}


@route(POST, "/api/mailbox/test")
def mailbox_test(db, p):
    """Log in and send nothing: do this address and app password work?

    With ``user`` and ``password`` it tries those (so the dashboard can check before it
    saves anything); without, it tries the mailbox already saved."""
    from openleads.outreach import providers
    cfg = None
    if p.get("user") or p.get("password"):
        name = str(p.get("provider") or "custom")
        preset = providers.preset(name)
        port = int(p.get("port") or preset["smtp_port"])
        cfg = {"provider": name, "host": str(p.get("host") or preset["smtp_host"]),
               "port": port, "ssl": port == 465,
               "user": str(p.get("user") or ""), "password": str(p.get("password") or ""),
               "help": ""}
        if not cfg["host"]:
            return {"ok": False, "detail": "Add the outgoing server for this mailbox."}
    try:
        ok, detail = providers.test_login(cfg)
    except Exception as e:  # noqa: BLE001 - any failure here is an answer, not a crash
        ok, detail = False, str(e)
    return {"ok": bool(ok), "detail": str(detail)[:300]}


@route(GET, "/api/writing/meta")
def writing_meta(db, p):
    """Angles, tones and rewrite modes for the writer's controls."""
    from openleads.writing import library
    from openleads.writing.llm import config as llm_config
    cfg = llm_config()
    return {"angles": list(library.ANGLES), "tones": list(library.TONES),
            "rewrites": list(library.REWRITES), "llm": cfg.label if cfg else ""}


@route(GET, "/api/sequences")
def sequences_all(db, p):
    from openleads.workspace import sequences
    return {"sequences": sequences.list_sequences(db)}


@route(GET, "/api/sequences/get")
def sequences_get(db, p):
    from openleads.workspace import sequences
    seq = sequences.get(db, p.get("id"))
    if not seq:
        raise ValueError("no such sequence")
    return {"sequence": seq, "stats": sequences.stats(db, seq["id"]),
            "enrollments": sequences.enrollments(db, seq["id"], p.get("status") or None,
                                                 limit=_int(p.get("limit"), 500) or 500)}


@route(GET, "/api/sequences/starter")
def sequences_starter(db, p):
    from openleads.workspace import sequences
    return {"steps": sequences.starter_steps(), "settings": sequences.DEFAULT_SETTINGS}


@route(POST, "/api/sequences/save")
def sequences_save(db, p):
    from openleads.workspace import sequences
    if p.get("id"):
        seq = sequences.update(db, p["id"], name=p.get("name"), steps=p.get("steps"),
                               settings=p.get("settings"))
    else:
        steps = p.get("steps")
        if steps is None and p.get("starter"):
            steps = sequences.starter_steps()
        seq = sequences.create(db, p.get("name") or "", steps or [], p.get("settings"))
    return {"ok": True, "sequence": seq}


@route(POST, "/api/sequences/clone")
def sequences_clone(db, p):
    from openleads.workspace import sequences
    return {"ok": True, "sequence": sequences.clone(db, p.get("id"), p.get("name") or None)}


@route(POST, "/api/sequences/status")
def sequences_status(db, p):
    from openleads.workspace import sequences
    return {"ok": True, "sequence": sequences.set_status(db, p.get("id"), p.get("status") or "")}


@route(POST, "/api/sequences/delete")
def sequences_delete(db, p):
    from openleads.workspace import sequences
    return {"ok": sequences.delete(db, p.get("id"))}


@route(POST, "/api/sequences/enroll")
def sequences_enroll(db, p):
    """Enroll a selection, a list (``list_id``) or everyone matching ``filters``."""
    from openleads.workspace import lists, sequences
    emails = lists.members(db, p["list_id"]) if p.get("list_id") else _emails_from(db, p)
    res = sequences.enroll(db, p.get("id"), emails, force=bool(p.get("force")))
    return {"ok": True, **res}


@route(POST, "/api/sequences/unenroll")
def sequences_unenroll(db, p):
    from openleads.workspace import sequences
    return {"ok": True, "removed": sequences.unenroll(db, p.get("id"), _emails_from(db, p))}


@route(POST, "/api/sequences/pause")
def sequences_pause(db, p):
    """Pause (status=paused) or resume (status=active) contacts inside a sequence."""
    from openleads.workspace import sequences
    return {"ok": True, "count": sequences.set_enrollment_status(
        db, p.get("id"), _emails_from(db, p), p.get("status") or "paused")}


@route(POST, "/api/sequences/preview")
def sequences_preview(db, p):
    """What step N's email looks like for one contact (or a sample)."""
    from openleads.workspace import sequences
    seq = sequences.get(db, p.get("id"))
    if not seq:
        raise ValueError("no such sequence")
    idx = _int(p.get("step"), 0)
    if not 0 <= idx < len(seq["steps"]):
        raise ValueError("no such step")
    step = seq["steps"][idx]
    lead = db.get_lead(p["email"]) if p.get("email") else None
    enr = {"email": (lead or _SAMPLE)["email"], "thread_subject": ""}
    if step["type"] not in ("auto_email", "manual_email"):
        return {"type": step["type"], "note": step.get("note", "")}
    draft, variant, missing = sequences._draft_for(db, seq, step, enr, lead or _SAMPLE)
    return {"type": step["type"], "draft": draft.to_dict(), "variant": variant,
            "missing": missing, "sample": lead is None, "quality": draft.quality}


@route(STREAM, "/api/sequences/run")
def sequences_run(db, p, emit):
    """Run due steps now. Dry-run unless ``live``; outside the send window unless forced."""
    from datetime import datetime

    from openleads.automate.sendtime import in_send_window
    from openleads.workspace import sequences
    live = bool(p.get("live"))
    window = True if p.get("ignore_window") else in_send_window(datetime.now())
    emit({"type": "phase", "message": ("running" if live else "previewing")
          + " due sequence steps…"})

    def on_progress(kind, payload):
        if kind == "send":
            emit({"type": "send", "result": payload.to_dict()})
        elif kind == "phase":
            emit({"type": "phase", "message": str(payload)})
    res = sequences.process(db, dry_run=not live, send_window_ok=window,
                            seq_id=p.get("id") or None, on_progress=on_progress)
    emit({"type": "done", "live": live, **res})


# --------------------------------------------------------------------------- #
# Saved searches, scoring, import, duplicates, export                         #
# --------------------------------------------------------------------------- #
@route(GET, "/api/saved")
def saved_all(db, p):
    from openleads.workspace import saved
    return {"saved": saved.list_saved(db, p.get("kind") or None)}


@route(POST, "/api/saved/save")
def saved_save(db, p):
    from openleads.workspace import saved
    return {"ok": True, "saved": saved.save(db, p.get("name") or "", p.get("filters") or {},
                                            p.get("kind") or "people")}


@route(POST, "/api/saved/delete")
def saved_delete(db, p):
    from openleads.workspace import saved
    return {"ok": saved.delete(db, p.get("id"), p.get("kind") or "people")}


@route(GET, "/api/scoring")
def scoring_get(db, p):
    from openleads.workspace import scoring
    return {"model": scoring.get_model(db), "distribution": scoring.distribution(db),
            "default": scoring.DEFAULT_MODEL}


@route(POST, "/api/scoring/save")
def scoring_save(db, p):
    from openleads.workspace import scoring
    model = scoring.save_model(db, p.get("model") or {})
    changed = scoring.rescore(db)
    return {"ok": True, "model": model, "rescored": changed,
            "distribution": scoring.distribution(db)}


@route(POST, "/api/scoring/preview")
def scoring_preview(db, p):
    """What a draft model would do, before saving it."""
    from openleads.workspace import scoring
    return scoring.simulate(db, p.get("model") or {})


@route(POST, "/api/scoring/explain")
def scoring_explain(db, p):
    from openleads.workspace import scoring
    lead = db.get_lead(p.get("email") or "")
    if not lead:
        raise ValueError("no such contact")
    techs, wanted = scoring.account_context(db, [lead["domain"]])
    score, parts = scoring.explain(lead, scoring.get_model(db), techs.get(lead["domain"]),
                                   wanted.get(lead["domain"]))
    return {"score": score, "grade": scoring.grade(score),
            "reasons": [{"reason": r, "points": pts} for r, pts in parts]}


@route(POST, "/api/outreach-txt/check")
def outreach_txt_check(db, p):
    """Fetch a domain's outreach.txt now, keep the reading, and explain it. With
    ``email``, also what would happen to a cold email to that person."""
    from openleads.cache.store import Cache
    from openleads.outreach import outreach_txt as ot
    from openleads.workspace import scoring
    email = str(p.get("email") or "").strip().lower()
    domain = str(p.get("domain") or "").strip().lower() or ot.domain_of(email)
    if not domain:
        raise ValueError("domain is required")
    cache = Cache()
    try:
        try:
            f = ot.lookup(domain, cache=cache, refresh=p.get("refresh", True) is not False,
                          strict=True)
        except ot.Unreachable as e:
            return {"domain": domain, "found": False, "unreachable": str(e),
                    "explain": [f"Couldn't reach {domain} ({e}). Cold email goes ahead as if "
                                "there's no file, and OpenLeads checks again next time."]}
    finally:
        cache.close()
    ot.remember(db, domain, f)
    return ot.report(f, domain, db=db, to=email, message=scoring.pitch_text())


@route(POST, "/api/outreach-txt/render")
def outreach_txt_render(db, p):
    """Write an outreach.txt from a form: {policy, contacts, wanted, unwanted, ...}."""
    from openleads.outreach import outreach_txt as ot
    fields = p.get("fields") or p
    text = ot.render(fields)
    f = ot.parse(text, domain=str(fields.get("domain") or ""))
    return {"text": text, "explain": ot.explain(f) if f else []}


@route(POST, "/api/import/preview")
def import_preview(db, p):
    from openleads.workspace import importer
    return importer.preview(p.get("csv") or "", p.get("mapping") or None)


@route(POST, "/api/import")
def import_run(db, p):
    from openleads.workspace import importer
    if not (p.get("csv") or "").strip():
        raise ValueError("paste or upload a CSV first")
    res = importer.import_rows(db, p["csv"], p.get("mapping") or None,
                               list_name=p.get("list_name") or "", tags=p.get("tags") or [],
                               stage=p.get("stage") or "", source=p.get("source") or "import")
    res["emails"] = res["emails"][:1000]
    return {"ok": True, **res}


@route(GET, "/api/duplicates")
def duplicates_find(db, p):
    from openleads.workspace import duplicates
    groups = duplicates.find(db, limit=_int(p.get("limit"), 200) or 200)
    return {"groups": groups, "count": len(groups)}


@route(POST, "/api/duplicates/merge")
def duplicates_merge(db, p):
    from openleads.workspace import duplicates
    if p.get("all"):
        return {"ok": True, **duplicates.merge_all(db)}
    return {"ok": True, **duplicates.merge(db, p.get("primary") or "", p.get("others") or [])}


@route(POST, "/api/people/export")
def people_export(db, p):
    """A selection (or everyone matching filters) as CSV / Apollo / HubSpot / JSON text."""
    from openleads.workspace import export
    emails = _emails_from(db, p) if (p.get("emails") or p.get("all")) else \
        _emails_from(db, {"all": True, "filters": p.get("filters") or {}})
    fmt = p.get("format") or "csv"
    leads = export.leads_for(db, emails)
    body, ext = export.render(leads, fmt)
    return {"ok": True, "count": len(leads), "format": fmt, "content": body,
            "filename": f"openleads-{fmt}-{len(leads)}.{ext}"}
