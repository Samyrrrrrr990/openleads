"""MCP prompts: ready-made requests a client shows as slash commands.

Claude Desktop, Cursor and other MCP clients list these next to the tools, so "find
customers for my site" is one click instead of a paragraph. Each prompt only asks;
the tools still do the work, and nothing sends without the user's approval."""
from __future__ import annotations

_HONEST = ("For every email, say its evidence: found (published or confirmed), pattern "
           "(built from a format seen at that company) or guessed (nothing confirms it). "
           "Never call a guessed email verified.")
_NO_SEND = ("Don't send anything: drafts wait for my approval, and only call approve_draft "
            "if I ask you to send a specific draft.")

PROMPTS = (
    {
        "name": "find_customers",
        "title": "Find customers for my website",
        "description": "Read your website, say who buys from you with quotes from the page, "
                       "then find them.",
        "arguments": [
            {"name": "site", "description": "Your website, e.g. acme.com", "required": True},
            {"name": "place", "description": "Where to look for local businesses, e.g. Austin",
             "required": False},
        ],
        "text": ("Who should I sell to? My website is {site}.{place_line} Use the OpenLeads "
                 "customers_for_site tool to read it, and show me each kind of buyer with its "
                 "search and the quote from my site behind it. If a buyer needs a place and I "
                 "haven't given one, ask me. Wait for my yes before calling it again with "
                 "run=true, then tell me how many came back for each buyer and which list "
                 "they're in. " + _HONEST + " " + _NO_SEND),
    },
    {
        "name": "more_like",
        "title": "Find more like one customer",
        "description": "Read a customer's website, say what kind of business it is and where, "
                       "and find more like it.",
        "arguments": [
            {"name": "site", "description": "A customer's website, e.g. northwind-dental.com",
             "required": True},
            {"name": "place", "description": "Where to look instead of their city",
             "required": False},
        ],
        "text": ("Find more customers like {site}.{place_line} Use the OpenLeads "
                 "find_lookalikes tool: show me what kind of business it is, the quote from "
                 "its site that says so, and where it will search. Wait for my yes before "
                 "running it. " + _HONEST + " " + _NO_SEND),
    },
    {
        "name": "prospect",
        "title": "Find people",
        "description": "Find the businesses or people you describe, with labeled emails.",
        "arguments": [
            {"name": "who", "description": "Who to find, e.g. 'dentists in Austin'",
             "required": True},
        ],
        "text": ("Find {who} with the OpenLeads find_leads tool. Show them as a table: name, "
                 "title, company, email and its evidence. If fewer came back than asked, "
                 "tell me what the report says to try next. Offer to save them to a list. "
                 + _HONEST),
    },
    {
        "name": "morning",
        "title": "My morning in OpenLeads",
        "description": "Replies to answer, drafts waiting for approval, tasks due, and what "
                       "changed at the companies you watch.",
        "arguments": [],
        "text": ("Give me my morning from OpenLeads: use the today tool for replies to answer, "
                 "drafts waiting and tasks due, and list_signals for what changed at the "
                 "companies I watch, each with its source link. Keep it short and put what "
                 "needs me first. " + _NO_SEND),
    },
)


def listed() -> list:
    return [{k: v for k, v in p.items() if k != "text"} for p in PROMPTS]


def get(name: str, args: dict) -> dict:
    """``prompts/get``: the prompt's message with its arguments filled in."""
    p = next((x for x in PROMPTS if x["name"] == name), None)
    if p is None:
        raise KeyError(f"unknown prompt: {name}")
    args = {k: " ".join(str(v or "").split()) for k, v in (args or {}).items()}
    missing = [a["name"] for a in p["arguments"] if a["required"] and not args.get(a["name"])]
    if missing:
        raise ValueError(f"missing {', '.join(missing)}")
    place = args.get("place", "")
    text = p["text"].format(site=args.get("site", ""), who=args.get("who", ""),
                            place_line=f" Look in {place}." if place else "")
    return {"description": p["description"],
            "messages": [{"role": "user", "content": {"type": "text", "text": text}}]}
