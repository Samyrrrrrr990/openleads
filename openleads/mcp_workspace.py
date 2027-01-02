"""
Workspace tools for the MCP server — let an AI assistant work your CRM the way
you do in the dashboard: search people and companies, read a contact's full
record, check the pipeline and the task queue, and (with write tools) save
leads to lists, change stages, tag, take notes, create tasks and deals, and
enroll people in sequences. ``draft_email`` writes (never sends) an email with
its quality score and research brief.

Read tools carry ``readOnlyHint``; write tools change only the local
workspace (nothing here sends email — sequences send on their own schedule).
The one exception is ``run_workflow``, which test-runs a workflow by default and
sends only when called with ``mode="run"`` and ``live=true``.
"""
from __future__ import annotations

_RO = {"readOnlyHint": True, "openWorldHint": False}
_RW = {"readOnlyHint": False, "destructiveHint": False, "openWorldHint": False}


def _obj(props: dict, required=()) -> dict:
    out = {"type": "object", "properties": props}
    if required:
        out["required"] = list(required)
    return out


_S = {"type": "string"}
_LIMIT = {"type": "integer", "minimum": 1, "maximum": 200, "default": 25}
_EMAILS = {"type": "array", "items": {"type": "string"}, "description": "Contact emails."}

TOOLS = [
    {"name": "search_contacts", "annotations": {**_RO, "title": "Search contacts"},
     "description": ("Search the people saved in your OpenLeads workspace (like Apollo's People "
                     "tab). Filter by free text (name, email, company, title), stage, email "
                     "status, seniority, department, tag, list, or minimum ICP fit score. "
                     "Returns contacts with stage, fit score (0-100) and email tier."),
     "inputSchema": _obj({
         "query": {**_S, "description": "Words to match in name, email, company or title."},
         "stage": {**_S, "description": "new, approaching, replied, interested, meeting, customer, "
                                        "not_interested, unresponsive, do_not_contact, bad_data"},
         "tier": {**_S, "description": "Email status: safe or risky."},
         "seniority": {**_S, "description": "owner, founder, c_suite, partner, vp, head, director, "
                                            "manager, senior, entry"},
         "department": {**_S, "description": "e.g. sales, marketing, engineering, executive"},
         "tag": _S, "list": {**_S, "description": "List name."},
         "fit_min": {"type": "integer", "minimum": 0, "maximum": 100},
         "never_contacted": {"type": "boolean"},
         "limit": _LIMIT})},
    {"name": "get_contact", "annotations": {**_RO, "title": "Get a contact"},
     "description": ("Everything about one contact: profile, company, tags, lists, notes, open "
                     "tasks, deals, sequences they're in, and recent activity."),
     "inputSchema": _obj({"email": _S}, ["email"])},
    {"name": "list_signals", "annotations": {**_RO, "title": "Signals"},
     "description": ("Recent signals, newest first: a company in the workspace changed the "
                     "tools on its website, posted new roles on its job board (sales roles "
                     "first, in `detail.sales`), set up a new site on its own domain (`launch`, "
                     "from the public certificate logs, in `detail.names`), published a new public "
                     "repo on GitHub (`building`, in `detail.repos`), launched or reached the "
                     "front page on Hacker News (`news`, in `detail.stories`), published a "
                     "changelog or release-notes entry (`shipping`, in `detail.entries`), a watched site "
                     "named a new customer (`customer`, from customers-of --watch), or a business was "
                     "newly added to the map. Each has an `evidence` link to the page, posting "
                     "or record it came from."),
     "inputSchema": _obj({"limit": {"type": "integer"},
                          "kind": {"type": "string",
                                   "enum": ["stack", "opening", "hiring", "launch",
                                            "building", "news", "shipping", "customer"]}})},
    {"name": "get_constitution", "annotations": {**_RO, "title": "Constitution"},
     "description": ("What OpenLeads will and won't send, whoever asks, from the user's "
                     "constitution.toml: the daily email budget and what's left today, who a "
                     "first email may go to (fit grade, countries), phrases that hold an email, "
                     "and reply words that hand a conversation to a person. The engine enforces "
                     "these under every send, including approve_draft. Read it before proposing "
                     "sends. `plain` says it in words; `ledger` says whether the record of every "
                     "send and tool call still checks; `autonomy` says whether unattended first "
                     "emails still wait for approval and how far the record is from earning "
                     "sending on their own."),
     "inputSchema": _obj({})},
    {"name": "contact_receipt", "annotations": {**_RO, "title": "Contact receipt"},
     "description": ("What you keep about one person and how you got it: where the address "
                     "came from, why they fit, every field, email and note. `text` is ready to "
                     "send when someone asks \"where did you get my email?\"."),
     "inputSchema": _obj({"email": _S}, ["email"])},
    {"name": "search_companies", "annotations": {**_RO, "title": "Search companies"},
     "description": ("Search companies in the workspace by text, technology they use (e.g. "
                     "HubSpot, Shopify), industry or stage. Returns people counts and tech stack."),
     "inputSchema": _obj({"query": _S, "technology": _S, "industry": _S, "stage": _S,
                          "limit": _LIMIT})},
    {"name": "get_company", "annotations": {**_RO, "title": "Get a company"},
     "description": "One company: profile, tech stack, its people, deals, open tasks and notes.",
     "inputSchema": _obj({"domain": _S}, ["domain"])},
    {"name": "list_tasks", "annotations": {**_RO, "title": "List tasks"},
     "description": "The follow-up queue (calls, emails, LinkedIn touches, to-dos) by due date.",
     "inputSchema": _obj({"bucket": {"type": "string", "enum": ["open", "overdue", "today",
                                                               "upcoming", "done"],
                                     "default": "open"}})},
    {"name": "pipeline", "annotations": {**_RO, "title": "Deal pipeline"},
     "description": ("The deal pipeline by stage with totals: open value, probability-weighted "
                     "forecast, won value and win rate."),
     "inputSchema": _obj({})},
    {"name": "list_sequences", "annotations": {**_RO, "title": "List sequences"},
     "description": "Outreach sequences with their steps, status and reply/bounce numbers.",
     "inputSchema": _obj({})},
    {"name": "draft_email", "annotations": {"readOnlyHint": True, "openWorldHint": True,
                                            "title": "Draft an email"},
     "description": ("Write a personalized cold email (or a follow-up) for a saved contact, or "
                     "for a lead object from find_leads. Nothing is sent or saved. Returns the "
                     "subject and body, a 0-100 quality score with reasons, the research brief "
                     "(the facts the email may use: company, tech stack, signals like hiring or "
                     "YC, the person's role) and why each line was chosen. Shared inboxes "
                     "(info@, office@) get a 'who should I talk to' email. Uses the configured "
                     "LLM when there is one (facts-checked), else the built-in writer."),
     "inputSchema": _obj({
         "email": {**_S, "description": "A saved contact's email."},
         "lead": {"type": "object", "description": "A lead (e.g. from find_leads) instead of a "
                                                   "saved contact."},
         "angle": {"type": "string", "enum": ["auto", "mutual-signal", "compliment", "curiosity",
                                              "pain", "short-ask", "breakup"]},
         "step": {"type": "integer", "minimum": 1, "maximum": 10, "default": 1,
                  "description": "1 = first email; 2+ = follow-up in the same thread."},
         "variants": {"type": "integer", "minimum": 1, "maximum": 5, "default": 1},
         "tone": {"type": "string", "enum": ["plain", "warm", "direct", "casual"]},
         "use_llm": {"type": "boolean", "description": "false = built-in writer only."}})},
    {"name": "draft_from_signal", "annotations": {"readOnlyHint": False, "openWorldHint": False,
                                                  "destructiveHint": False,
                                                  "title": "Draft from a signal"},
     "description": ("Act on a signal from list_signals: write emails to the people saved at "
                     "that company (best ICP fit first), each opening with what changed, and "
                     "queue them for the user's approval in Today. Nothing is sent. People "
                     "who opted out, are already talking, were emailed in the last two weeks "
                     "or already have an email waiting are left out."),
     "inputSchema": _obj({
         "id": {"type": "integer", "description": "The signal's id from list_signals."},
         "limit": {"type": "integer", "minimum": 1, "maximum": 10, "default": 3,
                   "description": "At most this many emails."}}, ["id"])},
    {"name": "workspace_stats", "annotations": {**_RO, "title": "Workspace stats"},
     "description": ("The workspace at a glance: contacts, sends, reply rate, tasks due, "
                     "pipeline, ICP grades and data-quality issues."),
     "inputSchema": _obj({})},
]


def _compact(row: dict, keys) -> dict:
    return {k: row.get(k) for k in keys if row.get(k) not in (None, "", [], {})}


_CONTACT_KEYS = ("email", "name", "title", "organization", "domain", "stage", "tier", "evidence",
                 "fit_score", "seniority", "department", "phone", "linkedin_url", "city", "state",
                 "country", "tags", "lists", "last_contacted", "source")
_COMPANY_KEYS = ("domain", "name", "industry", "company_size", "employees", "stage", "phone",
                 "city", "country", "technologies", "people", "safe", "contacted", "description")


def _contact(r: dict) -> dict:
    out = _compact(r, _CONTACT_KEYS)
    if out.get("lists"):
        out["lists"] = [x["name"] if isinstance(x, dict) else x for x in out["lists"]]
    if r.get("sequence"):
        out["sequence"] = {"name": r["sequence"]["name"], "status": r["sequence"]["status"]}
    return out


def _list_id(db, name: str):
    from openleads.workspace import lists
    lst = lists.by_name(db, name, "people") or (lists.get(db, name) if str(name).isdigit() else None)
    if not lst:
        raise ValueError(f"no people list named '{name}'")
    return lst


def _limit(args) -> int:
    return max(1, min(int(args.get("limit") or 25), 200))


def search_contacts(db, args: dict) -> dict:
    from openleads.workspace import people
    f: dict = {}
    if args.get("query"):
        f["q"] = str(args["query"])
    for key in ("stage", "tier", "seniority", "department"):
        if args.get(key):
            f[key] = [str(args[key])]
    if args.get("tag"):
        f["tags"] = [str(args["tag"])]
    if args.get("list"):
        f["list_id"] = [str(_list_id(db, str(args["list"]))["id"])]
    if args.get("fit_min") is not None:
        f["fit_min"] = int(args["fit_min"])
    if args.get("never_contacted"):
        f["contacted"] = "never"
    res = people.search(db, f, sort="fit", per_page=_limit(args))
    return {"total": res["total"], "contacts": [_contact(r) for r in res["rows"]]}


def get_contact(db, args: dict) -> dict:
    from openleads.workspace import people
    d = people.detail(db, str(args.get("email") or ""))
    if not d:
        raise ValueError(f"{args.get('email')} is not in the workspace")
    acc = d.get("account") or {}
    return {
        "contact": _contact(d["contact"]),
        "company": _compact(acc, _COMPANY_KEYS) if acc else None,
        "notes": [{"text": n["body"], "pinned": bool(n.get("pinned")), "at": n["created"]}
                  for n in d["notes"]],
        "open_tasks": [_compact(t, ("id", "kind", "title", "due", "priority"))
                       for t in d["tasks"] if t["status"] == "open"],
        "deals": [_compact(x, ("id", "name", "stage", "amount", "currency", "close_date"))
                  for x in d["deals"]],
        "sequences": [{"name": e["sequence_name"], "status": e["status"], "step": e["step"] + 1}
                      for e in d["enrollments"]],
        "suppressed": d["suppressed"] or None,
        "recent_activity": [_compact(a, ("kind", "label", "summary", "ts"))
                            for a in d["timeline"][:15]],
    }


def list_signals(db, args: dict) -> dict:
    from openleads import signals
    rows = signals.recent(db, limit=int(args.get("limit") or 20), kind=str(args.get("kind") or ""))
    return {"signals": rows, "unseen": signals.unseen(db)}


def get_constitution(db, args: dict) -> dict:
    from openleads import mcp
    from openleads.autopilot import constitution, scopes
    caps = mcp._scope()
    return {**constitution.status(db),
            "agent": {"name": mcp.AGENT or scopes.DEFAULT,
                      "may": list(caps if caps is not None else scopes.CAPABILITIES)}}


def contact_receipt(db, args: dict) -> dict:
    from openleads.outreach import glassbox
    r = glassbox.receipt(db, str(args.get("email") or ""))
    if r is None:
        raise ValueError(f"{args.get('email')} is not in the workspace")
    return {**r, "text": glassbox.receipt_text(r)}


def search_companies(db, args: dict) -> dict:
    from openleads.workspace import companies
    f: dict = {}
    if args.get("query"):
        f["q"] = str(args["query"])
    if args.get("technology"):
        f["technologies"] = [str(args["technology"])]
    for key in ("industry", "stage"):
        if args.get(key):
            f[key] = [str(args[key])]
    res = companies.search(db, f, per_page=_limit(args))
    return {"total": res["total"], "companies": [_compact(r, _COMPANY_KEYS) for r in res["rows"]]}


def get_company(db, args: dict) -> dict:
    from openleads.workspace import companies
    d = companies.detail(db, str(args.get("domain") or "").lower())
    if not d:
        raise ValueError(f"{args.get('domain')} is not in the workspace")
    return {"company": _compact(d["account"], _COMPANY_KEYS),
            "people": [_contact(p) for p in d["people"]],
            "deals": [_compact(x, ("id", "name", "stage", "amount")) for x in d["deals"]],
            "open_tasks": [_compact(t, ("id", "title", "due")) for t in d["tasks"]],
            "notes": [n["body"] for n in d["notes"]]}


def list_tasks(db, args: dict) -> dict:
    from openleads.workspace import tasks
    bucket = args.get("bucket") or "open"
    if bucket not in tasks.BUCKETS:
        raise ValueError(f"bucket must be one of {tasks.BUCKETS}")
    rows = tasks.list_tasks(db, bucket, limit=200)
    return {"counts": tasks.counts(db),
            "tasks": [_compact(t, ("id", "kind", "title", "contact", "contact_name", "due",
                                   "priority", "status", "sequence_name", "note")) for t in rows]}


def pipeline(db, args: dict) -> dict:
    from openleads.workspace import deals
    b = deals.board(db)
    return {"totals": b["totals"],
            "stages": [{"stage": c["key"], "probability": c["probability"], "count": c["count"],
                        "value": c["total"],
                        "deals": [_compact(d, ("id", "name", "amount", "currency", "account",
                                               "contact", "close_date")) for d in c["deals"]]}
                       for c in b["columns"]]}


def list_sequences(db, args: dict) -> dict:
    from openleads.workspace import sequences
    out = []
    for s in sequences.list_sequences(db):
        out.append({"id": s["id"], "name": s["name"], "status": s["status"],
                    "steps": [{"type": st["type"], "delay_days": st["delay_days"]}
                              for st in s["steps"]],
                    "stats": _compact(s["stats"], ("active", "contacted", "replied", "reply_rate",
                                                   "bounced", "due_now", "open_tasks"))})
    return {"sequences": out}


def workspace_stats(db, args: dict) -> dict:
    from openleads.workspace import stats
    h = stats.home(db, checklist=False)
    hl = stats.health(db)
    return {"contacts": h["contacts"], "emails": {k: v for k, v in h["emails"].items()
                                                  if k != "warmup"},
            "tasks": h["tasks"], "sequences": h["sequences"], "pipeline": h["deals"],
            "fit_grades": h["grades"],
            "stages": {f["key"]: f["count"] for f in h["funnel"] if f["count"]},
            "data_issues": {c["key"]: c["count"] for c in hl["checks"] if c["count"]},
            "duplicate_groups": hl["duplicates"]["groups"]}


def draft_from_signal(db, args: dict) -> dict:
    from openleads.signals import act
    return act.draft(db, args.get("id"), limit=min(10, int(args.get("limit") or act.LIMIT)))


def draft_email(db, args: dict) -> dict:
    from openleads.writing import write_email
    lead = None
    if args.get("email"):
        lead = db.get_lead(str(args["email"]))
        if not lead and not args.get("lead"):
            raise ValueError(f"{args['email']} is not in the workspace (pass a lead object)")
    if args.get("lead"):
        given = args["lead"] if isinstance(args["lead"], dict) else {}
        lead = {**(lead or {}), **{k: v for k, v in given.items() if v not in (None, "", [], {})}}
    if not lead or not lead.get("email"):
        raise ValueError("give a saved contact's email or a lead with an email")
    use_llm = args.get("use_llm")
    d = write_email(lead, angle=args.get("angle") or None, step=int(args.get("step") or 1),
                    variants=int(args.get("variants") or 1), tone=args.get("tone") or None,
                    llm=None if use_llm is None else bool(use_llm))
    q = d.quality or {}
    b = d.brief or {}
    return {
        "email": d.email, "subject": d.subject, "body": d.body, "angle": d.angle,
        "step": d.step, "writer": d.model,
        "quality": {"score": q.get("score"), "grade": q.get("grade"),
                    "reasons": [r["message"] for r in q.get("reasons") or []],
                    "good": q.get("good") or [], "words": q.get("words")},
        "brief": {"kind": b.get("kind"), "first_name": b.get("first_name"),
                  "title": b.get("title"), "company": b.get("company"),
                  "facts": [{"key": f["key"], "fact": f["value"]} for f in b.get("facts") or []],
                  "gaps": b.get("gaps") or [], "pitch_topic": b.get("topic_object")},
        "explain": [f"{x['slot']}: {x['why']}" for x in d.explain or []],
        "variants": [{"subject": v["subject"], "body": v["body"], "angle": v["angle"],
                      "quality": (v.get("quality") or {}).get("score")}
                     for v in d.variants[1:]] if d.variants else [],
    }


HANDLERS = {
    "list_signals": list_signals,
    "draft_from_signal": draft_from_signal,
    "get_constitution": get_constitution,
    "contact_receipt": contact_receipt,
    "search_contacts": search_contacts, "get_contact": get_contact,
    "search_companies": search_companies, "get_company": get_company,
    "list_tasks": list_tasks, "pipeline": pipeline, "list_sequences": list_sequences,
    "workspace_stats": workspace_stats, "draft_email": draft_email,
}


WRITE_TOOLS = [
    {"name": "save_contacts", "annotations": {**_RW, "title": "Save contacts"},
     "description": ("Save people to the workspace (e.g. results from find_leads), optionally "
                     "into a list and with tags. Existing contacts are updated without blanking "
                     "fields. Each contact needs an email; other fields are optional."),
     "inputSchema": _obj({
         "contacts": {"type": "array", "items": _obj({
             "email": _S, "first_name": _S, "last_name": _S, "name": _S, "title": _S,
             "organization": _S, "phone": _S, "linkedin_url": _S, "city": _S, "country": _S,
             "tier": _S}, ["email"])},
         "list": {**_S, "description": "Add them to this list (created if new)."},
         "tags": {"type": "array", "items": _S}}, ["contacts"])},
    {"name": "add_to_list", "annotations": {**_RW, "title": "Add to list"},
     "description": "Add saved contacts to a people list (created if it doesn't exist).",
     "inputSchema": _obj({"list": _S, "emails": _EMAILS}, ["list", "emails"])},
    {"name": "set_stage", "annotations": {**_RW, "title": "Set stage"},
     "description": ("Move contacts to a stage: new, approaching, replied, interested, meeting, "
                     "customer, not_interested, unresponsive, do_not_contact, bad_data."),
     "inputSchema": _obj({"emails": _EMAILS, "stage": _S}, ["emails", "stage"])},
    {"name": "tag_contacts", "annotations": {**_RW, "title": "Tag contacts"},
     "description": "Add (or with remove=true, remove) tags on contacts.",
     "inputSchema": _obj({"emails": _EMAILS, "tags": {"type": "array", "items": _S},
                          "remove": {"type": "boolean", "default": False}}, ["emails", "tags"])},
    {"name": "add_note", "annotations": {**_RW, "title": "Add a note"},
     "description": "Add a note to a contact's record (call notes, context, next steps).",
     "inputSchema": _obj({"email": _S, "text": _S, "pinned": {"type": "boolean"}},
                         ["email", "text"])},
    {"name": "create_task", "annotations": {**_RW, "title": "Create a task"},
     "description": ("Create a follow-up task. kind: call, email, linkedin or todo. due accepts "
                     "today, tomorrow, +3d, +2h, a weekday (fri) or YYYY-MM-DD."),
     "inputSchema": _obj({"title": _S, "contact": {**_S, "description": "Contact email."},
                          "kind": {"type": "string", "enum": ["call", "email", "linkedin", "todo"]},
                          "due": _S, "note": _S,
                          "priority": {"type": "string", "enum": ["low", "normal", "high"]}},
                         ["title"])},
    {"name": "complete_task", "annotations": {**_RW, "title": "Complete a task"},
     "description": "Mark a task done (a sequence task moves that contact to their next step).",
     "inputSchema": _obj({"id": {"type": "integer"}}, ["id"])},
    {"name": "create_deal", "annotations": {**_RW, "title": "Create a deal"},
     "description": ("Open a deal. stage: qualify, meeting, proposal, negotiation, won, lost. "
                     "amount accepts 12000, 12k or $2.5k."),
     "inputSchema": _obj({"name": _S, "contact": _S, "company": {**_S, "description": "Domain."},
                          "amount": _S, "stage": _S, "close_date": _S}, ["name"])},
    {"name": "move_deal", "annotations": {**_RW, "title": "Move a deal"},
     "description": "Move a deal to another stage (won makes its contact and company customers).",
     "inputSchema": _obj({"id": {"type": "integer"}, "stage": _S}, ["id", "stage"])},
    {"name": "enroll_in_sequence", "annotations": {**_RW, "title": "Enroll in a sequence"},
     "description": ("Add contacts (by email or a whole list) to an existing sequence. People "
                     "who are suppressed, unverified, or already in a sequence are skipped "
                     "with a reason. Nothing is sent immediately; steps run on schedule."),
     "inputSchema": _obj({"sequence": {**_S, "description": "Sequence name or id."},
                          "emails": _EMAILS, "list": _S}, ["sequence"])},
]
TOOLS += WRITE_TOOLS


def _emails(args) -> list:
    out = [str(e).lower().strip() for e in (args.get("emails") or []) if str(e).strip()]
    if not out:
        raise ValueError("emails is required")
    return out


def save_contacts(db, args: dict) -> dict:
    from openleads.workspace import lists, people, scoring, tags
    contacts = args.get("contacts") or []
    if not isinstance(contacts, list) or not contacts:
        raise ValueError("contacts must be a non-empty list")
    created, updated, saved, skipped = 0, 0, [], []
    for c in contacts[:1000]:
        email = str((c or {}).get("email") or "").lower().strip()
        if not people._EMAIL_RE.match(email):
            skipped.append({"email": email, "reason": "not a valid email"})
            continue
        row = {k: str(v) for k, v in c.items() if k in (
            "first_name", "last_name", "name", "title", "organization", "phone", "linkedin_url",
            "city", "country", "tier", "website", "industry") and v}
        if row.get("name") and not (row.get("first_name") or row.get("last_name")):
            parts = row.pop("name").split()
            row["first_name"], row["last_name"] = parts[0], " ".join(parts[1:])
        row.pop("name", None)
        if db.get_lead(email):
            people.update(db, email, {k: v for k, v in row.items() if k in people.EDITABLE})
            updated += 1
        else:
            db.upsert_lead({**row, "email": email, "source": "assistant"})
            created += 1
        saved.append(email)
    if saved:
        scoring.rescore(db, saved)
        if args.get("tags"):
            tags.add(db, saved, [str(t) for t in args["tags"]])
    lst = None
    if saved and args.get("list"):
        lst = lists.ensure(db, str(args["list"]), "people")
        lists.add(db, lst["id"], saved)
    return {"created": created, "updated": updated, "skipped": skipped,
            "list": lst["name"] if lst else None}


def add_to_list(db, args: dict) -> dict:
    from openleads.workspace import lists
    emails = [e for e in _emails(args) if db.get_lead(e)]
    lst = lists.ensure(db, str(args.get("list") or ""), "people")
    n = lists.add(db, lst["id"], emails)
    return {"list": lst["name"], "added": n, "not_in_workspace": len(_emails(args)) - len(emails)}


def set_stage(db, args: dict) -> dict:
    from openleads.workspace import people
    return {"updated": people.bulk(db, _emails(args), "stage", str(args.get("stage") or ""))["count"]}


def tag_contacts(db, args: dict) -> dict:
    from openleads.workspace import tags
    names = [str(t) for t in args.get("tags") or [] if str(t).strip()]
    if not names:
        raise ValueError("tags is required")
    fn = tags.remove if args.get("remove") else tags.add
    return {"changed": fn(db, _emails(args), names)}


def add_note(db, args: dict) -> dict:
    from openleads.workspace import notes
    email = str(args.get("email") or "").lower().strip()
    if not db.get_lead(email):
        raise ValueError(f"{email} is not in the workspace")
    n = notes.add(db, "contact", email, str(args.get("text") or ""), bool(args.get("pinned")))
    return {"note_id": n["id"]}


def create_task(db, args: dict) -> dict:
    from openleads.workspace import tasks
    t = tasks.create(db, str(args.get("title") or ""), kind=args.get("kind") or "todo",
                     contact=str(args.get("contact") or ""), due=args.get("due"),
                     note=str(args.get("note") or ""), priority=args.get("priority") or "normal")
    return _compact(t, ("id", "kind", "title", "contact", "due", "priority"))


def complete_task(db, args: dict) -> dict:
    from openleads.workspace import tasks
    t = tasks.complete(db, args.get("id"))
    if not t:
        raise ValueError(f"no task {args.get('id')}")
    return {"id": t["id"], "status": t["status"]}


def create_deal(db, args: dict) -> dict:
    from openleads.workspace import deals
    d = deals.create(db, str(args.get("name") or ""), account=str(args.get("company") or ""),
                     contact=str(args.get("contact") or ""), stage=args.get("stage") or "qualify",
                     amount=args.get("amount"), close_date=str(args.get("close_date") or ""))
    return _compact(d, ("id", "name", "stage", "amount", "account", "contact", "close_date"))


def move_deal(db, args: dict) -> dict:
    from openleads.workspace import deals
    d = deals.move(db, args.get("id"), str(args.get("stage") or ""))
    if not d:
        raise ValueError(f"no deal {args.get('id')}")
    return {"id": d["id"], "stage": d["stage"]}


def enroll_in_sequence(db, args: dict) -> dict:
    from openleads.workspace import people, sequences
    seq = sequences.get(db, args.get("sequence"))
    if not seq:
        raise ValueError(f"no sequence '{args.get('sequence')}'")
    emails = [str(e).lower() for e in args.get("emails") or []]
    if args.get("list"):
        emails += people.matching_emails(db, {"list_id": [str(_list_id(db, str(args["list"]))["id"])]})
    if not emails:
        raise ValueError("give emails or a list")
    res = sequences.enroll(db, seq["id"], emails)
    return {"sequence": seq["name"], "status": seq["status"], "enrolled": len(res["enrolled"]),
            "skipped": res["skipped"][:50]}


HANDLERS.update({
    "save_contacts": save_contacts, "add_to_list": add_to_list, "set_stage": set_stage,
    "tag_contacts": tag_contacts, "add_note": add_note, "create_task": create_task,
    "complete_task": complete_task, "create_deal": create_deal, "move_deal": move_deal,
    "enroll_in_sequence": enroll_in_sequence,
})


# --------------------------------------------------------------------------- #
# Workflows (node graphs). Runs are test runs unless asked otherwise.          #
# --------------------------------------------------------------------------- #
WORKFLOW_TOOLS = [
    {"name": "list_workflows", "annotations": {**_RO, "title": "List workflows"},
     "description": ("Your automation workflows (node graphs: triggers, find leads, filters, "
                     "write, send, export…) and recipes, with whether each is active, live, "
                     "when it runs and how many items are waiting."),
     "inputSchema": _obj({})},
    {"name": "run_workflow",
     "annotations": {"readOnlyHint": False, "destructiveHint": True, "openWorldHint": True,
                     "title": "Run a workflow"},
     "description": ("Run one workflow and report what each node did (items in/out, notes, "
                     "errors). By default this is a TEST RUN: it searches and drafts but never "
                     "sends, exports, notifies or changes the workspace. mode='run' does a real "
                     "run (workspace changes and exports happen; Send only previews). Only "
                     "live=true with mode='run' sends real email, inside the warmup cap. "
                     "Never set live=true unless the user explicitly asked to send."),
     "inputSchema": _obj({"name": _S,
                          "mode": {"type": "string", "enum": ["test", "run"], "default": "test"},
                          "live": {"type": "boolean", "default": False}}, ["name"])},
]
TOOLS += WORKFLOW_TOOLS


def list_workflows(db, args: dict) -> dict:
    from openleads.automate.workflow import store
    out = []
    for g in store.list_all(db):
        row = store.describe(g)
        if g.get("kind") == "workflow":
            row["waiting"] = store.waiting(db, g["name"])["count"]
        item = _compact(row, ("name", "kind", "description", "nodes", "when", "last_run_at",
                              "waiting"))
        item.update(active=row["active"], live=row["live"])
        out.append(item)
    return {"workflows": out}


def run_workflow(db, args: dict) -> dict:
    from openleads.automate.workflow import executor, nodes, store
    from openleads.automate.workflow.runtime import RUN, TEST
    g = store.get(db, str(args.get("name") or ""))
    if not g:
        raise ValueError(f"no workflow named '{args.get('name')}'")
    mode = RUN if args.get("mode") == "run" else TEST
    res = executor.run(g, db=db, mode=mode, live=bool(args.get("live")) and mode == RUN,
                       trigger_label="mcp")
    steps = []
    for r in res["nodes"]:
        if r["status"] == "skipped":
            continue
        t = nodes.get_type(r["type"])
        steps.append(_compact({"node": r["id"], "type": t.label if t else r["type"],
                               "status": r["status"], "in": r["in"], "out": r["out"],
                               "notes": r.get("notes"), "error": r.get("error")},
                              ("node", "type", "status", "in", "out", "notes", "error")))
    return {"workflow": res["workflow"], "mode": res["mode"], "live": res["live"],
            "status": res["status"], "error": res["error"] or None, "summary": res["summary"],
            "steps": steps}


HANDLERS.update({"list_workflows": list_workflows, "run_workflow": run_workflow})


# --------------------------------------------------------------------------- #
# Today: replies waiting, first emails to approve, tasks due, heads-ups.       #
# --------------------------------------------------------------------------- #
TODAY_TOOLS = [
    {"name": "today", "annotations": {**_RO, "title": "Today"},
     "description": ("What needs the user right now: replies waiting for an answer (with a "
                     "snippet), first emails waiting for approval (with subject, body and "
                     "quality score), tasks due today or overdue, leads found since they last "
                     "looked, and heads-ups (mailbox not connected, bounces climbing, a failed "
                     "workflow). Start a morning review here."),
     "inputSchema": _obj({})},
    {"name": "approve_draft",
     "annotations": {"readOnlyHint": False, "destructiveHint": True, "openWorldHint": True,
                     "title": "Approve and send a draft"},
     "description": ("Approve a waiting first email: this really sends it, from the user's "
                     "mailbox, now (suppression, warmup cap and the pre-send hook still apply). "
                     "Optionally pass an edited subject and body. Only approve drafts the user "
                     "has said yes to."),
     "inputSchema": _obj({"id": {"type": "integer"}, "subject": _S, "body": _S}, ["id"])},
    {"name": "skip_draft", "annotations": {**_RW, "title": "Skip a draft"},
     "description": "Skip a waiting first email so it never sends (a sequence contact leaves it).",
     "inputSchema": _obj({"id": {"type": "integer"}}, ["id"])},
    {"name": "snooze", "annotations": {**_RW, "title": "Snooze"},
     "description": ("Hide a waiting reply (kind='reply', ref=email) or move a task "
                     "(kind='task', ref=task id) until a later time. until accepts today, "
                     "tomorrow, +3d, +2h, a weekday (fri) or YYYY-MM-DD."),
     "inputSchema": _obj({"kind": {"type": "string", "enum": ["reply", "task"]}, "ref": _S,
                          "until": _S}, ["kind", "ref", "until"])},
    {"name": "mark_reply_done", "annotations": {**_RW, "title": "Mark a reply handled"},
     "description": "Mark a contact's waiting reply as handled, so it leaves Today.",
     "inputSchema": _obj({"email": _S}, ["email"])},
]
TOOLS += TODAY_TOOLS


def today_tool(db, args: dict) -> dict:
    from openleads import today
    return today.briefing(db)


def approve_draft(db, args: dict) -> dict:
    from openleads.workspace import drafts
    return drafts.approve(db, args.get("id"), subject=args.get("subject"), body=args.get("body"))


def skip_draft(db, args: dict) -> dict:
    from openleads.workspace import drafts
    return drafts.skip(db, args.get("id"))


def snooze(db, args: dict) -> dict:
    from openleads import today
    from openleads.workspace import tasks
    until = tasks.parse_due(args.get("until"))
    if until is None:
        raise ValueError("snooze needs an until time, like tomorrow or +3d")
    return today.snooze(db, str(args.get("kind") or ""), str(args.get("ref") or ""), until)


def mark_reply_done(db, args: dict) -> dict:
    from openleads.outreach import replies
    email = str(args.get("email") or "").strip().lower()
    if not email:
        raise ValueError("give the contact's email")
    replies.mark_done(db, email)
    return {"email": email, "status": "done"}


HANDLERS.update({"today": today_tool, "approve_draft": approve_draft, "skip_draft": skip_draft,
                 "snooze": snooze, "mark_reply_done": mark_reply_done})


def call(name: str, args: dict) -> dict:
    """Run one workspace tool against the local database."""
    from openleads.db import DB
    db = DB()
    try:
        return HANDLERS[name](db, args or {})
    finally:
        db.close()
