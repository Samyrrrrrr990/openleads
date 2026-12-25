"""
MCP server — let Claude, Cursor, and other AI tools find and verify leads.

Speaks the Model Context Protocol over stdio (newline-delimited JSON-RPC 2.0), with
no dependencies. Add it to any MCP client:

    {"mcpServers": {"openleads": {"command": "openleads", "args": ["mcp"]}}}

Tools:

* ``find_leads``   — "dentists in Austin" → people + verified emails
* ``customers_for_site`` — a website → who buys from it (with quotes), and optionally them
* ``find_lookalikes`` — a customer's website → more businesses like it
* ``named_customers`` — a company's website → the customers it names there, with sources
* ``who_do_i_know`` — a company → the people you already know there, for a warm intro
* ``company_software`` — a company's website → the products its public DNS names
* ``company_history`` — a company's website → when its prices, headline and customers changed
* ``unmask_email`` — a cold email → the tool that sent it, what it tracks, how to get out
* ``find_email``   — a name + company domain → the most likely address, with evidence
* ``verify_email`` — check one address: safe / risky / bad, and why
* ``list_sources`` — what OpenLeads can search

…plus workspace tools (see :mod:`openleads.mcp_workspace`) to search contacts and
companies, read a full record, check tasks, the pipeline and sequences — and to
save contacts into lists, set stages, tag, take notes, create tasks and deals,
and enroll people in sequences. None of them send email.

stdout carries only protocol messages; anything else goes to stderr.
"""
from __future__ import annotations

import json
import sys
import traceback

from openleads import __version__

PROTOCOL_VERSIONS = ("2025-06-18", "2025-03-26", "2024-11-05")
# Most MCP clients give a tool call ~60s; a search returns well inside that.
DEFAULT_BUDGET = 45
# Lead keys always present (even when empty), so clients can rely on the shape.
CORE_LEAD_KEYS = ("first_name", "last_name", "email", "title", "organization", "website",
                  "city", "country", "tier", "confidence_pct", "evidence", "contact_type",
                  "source")

TOOLS = [
    {
        "name": "find_leads",
        "description": (
            "Find B2B leads from free public sources and verify their emails. Describe "
            "who you want in plain English, e.g. 'dentists in Austin', 'marketing "
            "agencies in Miami', 'fintech founders', 'rust developers in Berlin', or "
            "'emails at stripe.com'. Returns people/companies with an email, a "
            "deliverability tier (safe/risky), and evidence (found/pattern/guessed)."),
        "inputSchema": {
            "type": "object",
            "properties": {
                "query": {"type": "string", "description": "Who to find, in plain English."},
                "count": {"type": "integer", "minimum": 1, "maximum": 100, "default": 10},
                "verified_only": {"type": "boolean", "default": False,
                                  "description": "Only return deliverable (safe-tier) emails."},
                "budget_seconds": {"type": "integer", "minimum": 10, "maximum": 300,
                                   "default": DEFAULT_BUDGET,
                                   "description": "Hard time limit: the search returns what it "
                                                  "has by then. The default fits the common "
                                                  "60-second tool-call timeout."},
                "location": {"type": "string",
                             "description": "A place, if it isn't in the query ('Austin, TX')."},
                "source": {"type": "string",
                           "description": "Pin one source (see list_sources); default: automatic."},
                "seniority": {"type": "string",
                              "description": "Comma-separated: owner, founder, c_suite, partner, "
                                             "vp, head, director, manager, senior, entry."},
                "department": {"type": "string",
                               "description": "Comma-separated, e.g. 'sales,marketing'."},
                "save_to_list": {"type": "string",
                                 "description": "Also save the results to your workspace, in "
                                                "this list (created if new)."},
            },
            "required": ["query"],
        },
    },
    {
        "name": "customers_for_site",
        "description": (
            "Start from a website: read it, say who buys what it sells (up to three kinds of "
            "buyer, each with the exact words on the site that point to it), and turn each "
            "into a search. With run=true it also finds them (deliverable emails only) and "
            "saves them to the list 'Customers for <site>'. Never sends anything. Use it when "
            "someone asks 'who should I sell to?' or 'find customers for my site'."),
        "inputSchema": {
            "type": "object",
            "properties": {
                "site": {"type": "string", "description": "The website, e.g. 'acme.com'."},
                "place": {"type": "string",
                          "description": "Where to look for local businesses, e.g. 'Austin' "
                                         "(default: the address on the site)."},
                "run": {"type": "boolean", "default": False,
                        "description": "Also find the people (otherwise only the plan)."},
                "count": {"type": "integer", "minimum": 1, "maximum": 25, "default": 5,
                          "description": "People per kind of buyer."},
                "budget_seconds": {"type": "integer", "minimum": 10, "maximum": 300,
                                   "default": DEFAULT_BUDGET,
                                   "description": "Total time limit, shared by the searches."},
            },
            "required": ["site"],
        },
    },
    {
        "name": "find_lookalikes",
        "description": (
            "More like one customer: read a customer's website, say what kind of business "
            "it is (with the exact words on its site that say so) and where, and turn that "
            "into a search for more like it. With run=true it also finds them (deliverable "
            "emails only) and saves them to the list 'Like <site>'. Never sends anything. Use "
            "it for 'find more customers like acme.com' or 'lookalikes of my best client'."),
        "inputSchema": {
            "type": "object",
            "properties": {
                "site": {"type": "string",
                         "description": "The customer's website, e.g. 'northwind-dental.com'."},
                "place": {"type": "string",
                          "description": "Where to look, e.g. 'Dallas' (default: the city on "
                                         "their site)."},
                "run": {"type": "boolean", "default": False,
                        "description": "Also find them (otherwise only the plan)."},
                "count": {"type": "integer", "minimum": 1, "maximum": 25, "default": 10,
                          "description": "How many to find."},
                "budget_seconds": {"type": "integer", "minimum": 10, "maximum": 300,
                                   "default": DEFAULT_BUDGET,
                                   "description": "Time limit for the search."},
            },
            "required": ["site"],
        },
    },
    {
        "name": "named_customers",
        "description": (
            "The customers a company names on its own website: its logo wall ('Trusted "
            "by ...'), case studies and testimonials. Each comes with the page it was found "
            "on; a website is given only when the case study or logo links to it, the name "
            "is a domain, or that site's own title says the name (domain_from says which). "
            "Investor, press and integration logos are left out. With save=true the ones "
            "with a website are saved as companies on the list 'Named by <site>'; with "
            "watch=true a signal comes whenever the site names a new customer. Use it "
            "for 'who uses competitor.com' or 'who are acme.com's customers'. Never sends."),
        "inputSchema": {
            "type": "object",
            "properties": {
                "site": {"type": "string", "description": "The company's website, e.g. 'linear.app'."},
                "save": {"type": "boolean", "default": False,
                         "description": "Save the ones with a website as companies on a list."},
                "watch": {"type": "boolean", "default": False,
                          "description": "Watch the site: a 'customer' signal whenever it "
                                         "names a new customer (checked about daily)."},
            },
            "required": ["site"],
        },
        "annotations": {"readOnlyHint": False, "destructiveHint": False, "openWorldHint": True},
    },
    {
        "name": "who_do_i_know",
        "description": (
            "People the user already knows at a company, from their own mailbox headers, "
            "LinkedIn export or contacts (kept on their computer). Check this before "
            "drafting a cold email: a warm introduction is better. Each person says how "
            "they're known ('12 emails between you, last in Mar 2026'). Without a company it "
            "lists every saved company where the user knows someone. Repeat only what 'how' "
            "says; never describe the relationship beyond it. Searches nothing, sends nothing."),
        "inputSchema": {
            "type": "object",
            "properties": {
                "company": {"type": "string",
                            "description": "A website ('acme.com') or exact company name."},
            },
        },
        "annotations": {"readOnlyHint": True, "openWorldHint": False},
    },
    {
        "name": "company_software",
        "description": (
            "The software a company uses, read from its public DNS in about a second: "
            "verification records (Linear, Cursor, Anthropic, DocuSign), mail settings (Zendesk, "
            "HubSpot, Greenhouse) and where help. or status. point. Every product comes with the "
            "record that names it. A record shows someone there set the product up; it can outlive "
            "the contract, so say 'has set up', not 'pays for' or 'currently uses'."),
        "inputSchema": {
            "type": "object",
            "properties": {"site": {"type": "string", "description": "e.g. 'openai.com'."}},
            "required": ["site"],
        },
        "annotations": {"readOnlyHint": True, "openWorldHint": True},
    },
    {
        "name": "company_history",
        "description": (
            "When a company's pricing, headline, tools and named customers changed, from archived "
            "copies of its website (Internet Archive), newest first, each with a link to the copy. "
            "'by' is the first copy that shows a change, so the change may be earlier. Takes up to "
            "a minute the first time."),
        "inputSchema": {
            "type": "object",
            "properties": {
                "site": {"type": "string", "description": "e.g. 'linear.app'."},
                "only": {"type": "string", "enum": ["pricing", "headline", "customers", "stack"]},
                "since": {"type": "string", "description": "A year or month, e.g. '2023-06'."},
            },
            "required": ["site"],
        },
        "annotations": {"readOnlyHint": True, "openWorldHint": True},
    },
    {
        "name": "unmask_email",
        "description": (
            "Read a cold email's source and say which tool sent it, what it tracks (opens, "
            "clicks), what gives it away and how to unsubscribe. Give the full original message "
            "with its headers. Never opens its links or images."),
        "inputSchema": {
            "type": "object",
            "properties": {"source": {"type": "string",
                                      "description": "The whole message, headers included."}},
            "required": ["source"],
        },
        "annotations": {"readOnlyHint": True, "openWorldHint": True},
    },
    {
        "name": "find_email",
        "description": "Find the most likely work email for a person at a company domain.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "name": {"type": "string", "description": "Full name, e.g. 'Ada Lovelace'."},
                "domain": {"type": "string", "description": "Company domain, e.g. 'acme.com'."},
            },
            "required": ["name", "domain"],
        },
    },
    {
        "name": "verify_email",
        "description": "Check whether an email address is deliverable (safe/risky/bad) and why.",
        "inputSchema": {
            "type": "object",
            "properties": {"email": {"type": "string"}},
            "required": ["email"],
        },
    },
    {
        "name": "list_sources",
        "description": "List the public data sources OpenLeads can search.",
        "inputSchema": {"type": "object", "properties": {}},
    },
    {
        "name": "check_outreach_txt",
        "description": "Read a company's /.well-known/outreach.txt: whether it accepts cold "
                       "email, where cold email should go, what it's looking for and what it "
                       "doesn't want. Give `to` (and what you'd say in `message`) to learn "
                       "whether an email there would be sent or held, and why.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "domain": {"type": "string", "description": "Company domain, e.g. 'acme.com'."},
                "to": {"type": "string", "description": "The address you'd email (optional)."},
                "message": {"type": "string",
                            "description": "What the email is about: subject, body or pitch "
                                           "(optional; checked against Unwanted)."},
                "follow_up": {"type": "boolean",
                              "description": "True if this would be a follow-up, not a first "
                                             "email (optional)."},
            },
            "required": ["domain"],
        },
    },
]
for _t in TOOLS:
    _t.setdefault("annotations", {"readOnlyHint": True, "openWorldHint": True})


def _workspace_tools() -> list:
    from openleads import mcp_workspace
    return mcp_workspace.TOOLS


def all_tools() -> list:
    return TOOLS + _workspace_tools()


def _lead_dict(ld) -> dict:
    """A lead for the model: the core keys always, other fields only when set."""
    d = ld.to_dict()
    d.pop("signals", None)
    d.pop("score", None)
    return {k: v for k, v in d.items()
            if k in CORE_LEAD_KEYS or v not in ("", None, [], {})}


def _compact_report(rep) -> dict:
    """Just enough of the run report for a model to explain a short result."""
    return {"summary": rep.summary(), "stop_reason": rep.stop_reason,
            "sources": {n: {"status": sr.status, "leads": sr.leads,
                            **({"problem": (sr.errors or sr.fallbacks)[0]}
                               if (sr.errors or sr.fallbacks) else {})}
                        for n, sr in rep.sources.items()}}


def _email_dict(r, checking: bool = False) -> dict:
    from openleads.models import evidence_of
    ev = evidence_of(r.email, r.signals)
    if checking and ev == "guessed":
        ev = "unconfirmed"          # the caller supplied it; we just couldn't confirm it
    return {"email": r.email, "tier": r.tier, "confidence_pct": r.confidence_pct,
            "evidence": ev, "reasons": r.reasons}


def _save_found(db, leads, list_name: str) -> dict:
    """Upsert found leads into the workspace (scored) and add them to a list."""
    from openleads.workspace import lists, scoring
    emails, new = [], 0
    for ld in leads:
        if ld.email:
            new += bool(db.upsert_lead(ld.to_dict()))
            emails.append(ld.email.lower())
    scoring.rescore(db, emails)
    lst = lists.ensure(db, list_name, "people")
    lists.add(db, lst["id"], emails)
    return {"list": lst["name"], "saved": len(emails), "new": new}


def _customers(args: dict, cache, db, like: bool = False) -> dict:
    from openleads import customers
    site = customers.clean_domain(str(args.get("site") or ""))
    if not site:
        raise ValueError("site is required")
    place = str(args.get("place") or "")
    p = customers.lookalike(site, place=place, cache=cache) if like else \
        customers.plan(site, place=place, cache=cache)
    out = {"plan": p.to_dict()}
    if p.error or not args.get("run"):
        if p.runnable() and not p.error:
            out["next"] = "Call again with run=true to find them."
        return out
    jobs = p.runnable()
    if not jobs:
        out["hint"] = "These are local businesses: give a place."
        return out
    total = max(10, min(int(args.get("budget_seconds") or DEFAULT_BUDGET), 300))
    res = customers.find(p, count=max(1, min(int(args.get("count") or (10 if like else 5)), 25)),
                         budget=max(10, total // len(jobs)), cache=cache, db=db)
    out.update(count=len(res["leads"]), by_audience=res["by_audience"], saved=res["saved"],
               leads=[_lead_dict(x) for x in res["leads"]])
    return out


AGENT = ""          # the name this server was started with: openleads mcp --as NAME


def _scope():
    from openleads.autopilot import constitution, scopes
    return scopes.allowed(constitution.load(), AGENT)


def listed_tools() -> list:
    """The tools this agent may use, by the constitution's [agents] section."""
    from openleads.autopilot import scopes
    caps = _scope()
    return [t for t in all_tools() if scopes.may(caps, t["name"])]


def _changes_things(name: str) -> bool:
    for t in all_tools():
        if t["name"] == name:
            return not (t.get("annotations") or {}).get("readOnlyHint", False)
    return False


def call_tool(name: str, args: dict) -> dict:
    """Run one tool as the agent and return a JSON-ready result (raises on bad input).

    Everything it sends is recorded in the ledger as asked for by ``agent``, and a tool
    that changes something is ledgered itself, failed or not."""
    from openleads.autopilot import ledger, scopes
    with ledger.acting_as(f"agent ({AGENT})" if AGENT else "agent"):
        caps = _scope()
        if not scopes.may(caps, name):
            ledger.note_tool(name, args or {}, error="not allowed by the constitution's [agents]",
                             refused=True)
            raise PermissionError(scopes.refusal(name, AGENT, caps))
        try:
            out = _call_tool(name, args)
        except Exception as e:
            if _changes_things(name):
                ledger.note_tool(name, args or {}, error=str(e) or type(e).__name__)
            raise
        if _changes_things(name):
            ledger.note_tool(name, args or {})
        return out


def _call_tool(name: str, args: dict) -> dict:
    from openleads.cache.store import Cache
    from openleads.db import DB
    args = args or {}
    from openleads import mcp_workspace
    if name in mcp_workspace.HANDLERS:
        return mcp_workspace.call(name, args)
    if name == "list_sources":
        from openleads.sources import list_sources
        return {"sources": [{"name": s.name, "kind": s.kind, "vertical": s.vertical,
                             "description": s.description} for s in list_sources()]}
    cache, db = Cache(), DB()
    try:
        if name == "find_leads":
            from openleads import runreport
            from openleads.engine import build_leads
            from openleads.intent import build_query
            text = str(args.get("query") or "").strip()
            if not text:
                raise ValueError("query is required")
            budget = max(10, min(int(args.get("budget_seconds") or DEFAULT_BUDGET), 300))
            q = build_query(text, count=max(1, min(int(args.get("count") or 10), 100)),
                            verified_only=bool(args.get("verified_only", False)),
                            budget=budget, location=args.get("location") or None,
                            source=args.get("source") or None,
                            seniority=args.get("seniority") or None,
                            department=args.get("department") or None)
            with runreport.capture() as cap:
                leads = build_leads(q, cache=cache, db=db)
            out = {"query": text, "count": len(leads), "leads": [_lead_dict(x) for x in leads]}
            rep = cap.report
            if rep is not None and len(leads) < q.count:
                out["report"] = _compact_report(rep)
                hints = rep.hints()
                if hints:
                    out["hint"] = hints[0]
            if args.get("save_to_list") and leads:
                out["saved"] = _save_found(db, leads, str(args["save_to_list"]))
            return out
        if name == "customers_for_site":
            return _customers(args, cache, db)
        if name == "find_lookalikes":
            return _customers(args, cache, db, like=True)
        if name == "named_customers":
            from openleads import named
            site = str(args.get("site") or "").strip()
            if not site:
                raise ValueError("site is required")
            res = named.read(site, cache=cache)
            out = res.to_dict()
            out["saved"] = named.save(res, db) if args.get("save") and res.names else None
            if args.get("watch") and not res.error:
                from openleads.signals import rivals
                rivals.watch(db, res)
                out["watching"] = True
            if not res.names and not res.error:
                out["hint"] = ("It names no customers that can be read: logos drawn without "
                               "a name can't be. Try its /customers page in a browser.")
            return out
        if name in ("company_software", "company_history"):
            site = str(args.get("site") or "").strip()
            if not site:
                raise ValueError("site is required")
            if name == "company_software":
                from openleads import xray
                return xray.scan(site, cache=cache).to_dict()
            from openleads import timeline
            only, since = str(args.get("only") or ""), str(args.get("since") or "")
            if only and only not in timeline.KINDS:
                raise ValueError(f"only can be {', '.join(timeline.KINDS)}")
            return json.loads(timeline.dumps(timeline.read(
                site, cache=cache, since=since, kinds=(only,) if only else timeline.KINDS, probes=3)))
        if name == "unmask_email":
            from openleads import unmask
            source = str(args.get("source") or "")
            if not source.strip():
                raise ValueError("source is required: the whole message, headers included")
            return unmask.unmask(source.encode("utf-8", "replace")).to_dict()
        if name == "who_do_i_know":
            from openleads import cli_known, known
            asked = str(args.get("company") or "").strip()
            have = known.summary(db)
            if not have["people"]:
                return {"people": [], "hint": "Nothing imported yet. The user can run `openleads "
                        "know --mail` or `openleads know --import Connections.csv`."}
            if asked:
                return {"company": asked,
                        "people": [k.to_dict() for k in cli_known._lookup(db, asked)[:25]]}
            return {"companies": [{"domain": c["domain"], "name": c["name"],
                                   "people": [k.to_dict() for k in c["people"][:3]]}
                                  for c in known.warm(db, limit=50)]}
        if name == "find_email":
            from openleads.emails.resolve import find_email
            nm, dom = str(args.get("name") or ""), str(args.get("domain") or "")
            if not nm or not dom:
                raise ValueError("name and domain are required")
            return _email_dict(find_email(nm, dom, cache=cache, db=db))
        if name == "check_outreach_txt":
            from openleads.outreach import outreach_txt as ot
            to = str(args.get("to") or "").strip().lower()
            dom = str(args.get("domain") or "").strip().lower() or ot.domain_of(to)
            if not dom:
                raise ValueError("domain is required")
            return ot.report(ot.lookup(dom, cache=cache), dom, db=db, to=to,
                             message=str(args.get("message") or ""),
                             step=2 if args.get("follow_up") else 1)
        if name == "verify_email":
            from openleads.emails.resolve import verify_address
            return _email_dict(verify_address(str(args.get("email") or ""), cache=cache, db=db),
                               checking=True)
        raise ValueError(f"unknown tool: {name}")
    finally:
        cache.close()
        db.close()


def handle(msg: dict) -> dict | None:
    """Handle one JSON-RPC message; return the response (None for notifications)."""
    method = msg.get("method")
    mid = msg.get("id")
    if mid is None:                       # notifications (initialized, cancelled, …)
        return None

    def ok(result):
        return {"jsonrpc": "2.0", "id": mid, "result": result}

    def err(code, message):
        return {"jsonrpc": "2.0", "id": mid, "error": {"code": code, "message": message}}

    params = msg.get("params") or {}
    if method == "initialize":
        asked = params.get("protocolVersion")
        version = asked if asked in PROTOCOL_VERSIONS else PROTOCOL_VERSIONS[0]
        return ok({
            "protocolVersion": version,
            "capabilities": {"tools": {"listChanged": False},
                             "prompts": {"listChanged": False}},
            "serverInfo": {"name": "openleads", "version": __version__},
            "instructions": ("Use find_leads with a plain-English description of the "
                             "people or businesses wanted. Emails marked evidence="
                             "'guessed' are unconfirmed; prefer tier 'safe' for sending. "
                             "When find_leads returns fewer leads than asked, its 'report' "
                             "says what each source did and 'hint' what to try next. "
                             "The workspace tools (search_contacts, get_contact, "
                             "search_companies, list_tasks, pipeline, …) read the user's "
                             "saved CRM; save_contacts stores find_leads results in a "
                             "list, and enroll_in_sequence queues outreach without "
                             "sending anything immediately."),
        })
    if method == "ping":
        return ok({})
    if method == "tools/list":
        return ok({"tools": listed_tools()})
    if method == "prompts/list":
        from openleads import mcp_prompts
        return ok({"prompts": mcp_prompts.listed()})
    if method == "prompts/get":
        from openleads import mcp_prompts
        try:
            return ok(mcp_prompts.get(str(params.get("name") or ""), params.get("arguments")))
        except (KeyError, ValueError) as e:
            return err(-32602, str(e).strip("'\""))
    if method == "tools/call":
        name = params.get("name", "")
        try:
            result = call_tool(name, params.get("arguments") or {})
        except Exception as e:  # noqa: BLE001 — tool errors go back to the model
            traceback.print_exc(file=sys.stderr)
            return ok({"content": [{"type": "text", "text": f"Error: {e}"}], "isError": True})
        return ok({"content": [{"type": "text", "text": json.dumps(result, indent=2)}],
                   "structuredContent": result, "isError": False})
    return err(-32601, f"method not found: {method}")


def serve(stdin=None, stdout=None) -> int:
    """Run the stdio loop until stdin closes."""
    stdin = stdin or sys.stdin
    stdout = stdout or sys.stdout
    # Anything a library prints must not corrupt the protocol stream.
    real_stdout, sys.stdout = sys.stdout, sys.stderr
    try:
        return _loop(stdin, stdout)
    finally:
        sys.stdout = real_stdout


def _loop(stdin, stdout) -> int:
    for line in stdin:
        line = line.strip()
        if not line:
            continue
        try:
            msg = json.loads(line)
        except ValueError:
            resp = {"jsonrpc": "2.0", "id": None,
                    "error": {"code": -32700, "message": "parse error"}}
        else:
            resp = handle(msg) if isinstance(msg, dict) else {
                "jsonrpc": "2.0", "id": None,
                "error": {"code": -32600, "message": "batches are not supported"}}
        if resp is not None:
            stdout.write(json.dumps(resp) + "\n")
            stdout.flush()
    return 0
