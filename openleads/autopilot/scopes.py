"""
What an AI agent over MCP may do: capabilities, not trust.

The constitution's ``[agents]`` section lists, per agent, which kinds of tool it may
use::

    [agents]
    default = ["read", "draft"]                  # any agent that doesn't give a name
    researcher = ["read", "find", "workspace"]   # openleads mcp --as researcher

* ``read``: look at the workspace, the constitution, Today. Always allowed.
* ``find``: search for leads, find and verify emails (the network, your API credits).
* ``draft``: write an email without sending it.
* ``workspace``: save contacts, tag, move stages, notes, tasks, deals, skip a draft.
* ``send``: anything that can send: approve a draft, enroll in a sequence, run a
  workflow.

Without the section an agent may use every tool, as before. With it, an agent that
gives no name uses ``default``, and a name the file doesn't list, like a file with a
mistake, may only read. Tools outside the scope aren't listed to the agent, and a call
to one anyway is refused and ledgered.
"""
from __future__ import annotations

import re

CAPABILITIES = ("read", "find", "draft", "workspace", "send")
DEFAULT = "default"
NAME = re.compile(r"^[A-Za-z0-9_-]{1,40}$")

TOOLS = {
    # read
    "list_sources": "read", "check_outreach_txt": "read", "search_contacts": "read",
    "get_contact": "read", "list_signals": "read", "get_constitution": "read",
    "contact_receipt": "read", "search_companies": "read", "get_company": "read",
    "list_tasks": "read", "pipeline": "read", "list_sequences": "read",
    "workspace_stats": "read", "list_workflows": "read", "today": "read",
    "who_do_i_know": "read",
    # find
    "find_leads": "find", "find_email": "find", "verify_email": "find",
    "customers_for_site": "find",
    "find_lookalikes": "find",
    "named_customers": "find",
    "company_software": "find", "company_history": "find", "unmask_email": "find",
    # draft
    "draft_email": "draft", "draft_from_signal": "draft",
    # workspace
    "save_contacts": "workspace", "add_to_list": "workspace", "set_stage": "workspace",
    "tag_contacts": "workspace", "add_note": "workspace", "create_task": "workspace",
    "complete_task": "workspace", "create_deal": "workspace", "move_deal": "workspace",
    "skip_draft": "workspace", "snooze": "workspace", "mark_reply_done": "workspace",
    # send
    "approve_draft": "send", "enroll_in_sequence": "send", "run_workflow": "send",
}


def capability(tool: str) -> str:
    """The kind of tool ``tool`` is. One this table doesn't know counts as ``send``."""
    return TOOLS.get(tool, "send")


def parse(section) -> dict:
    """``{name: ("read", ...)}`` from the ``[agents]`` table (raises ``ValueError``)."""
    if not isinstance(section, dict):
        raise ValueError('[agents] should be a section, like [agents] with default = ["read"]')
    out = {}
    for name, caps in section.items():
        if not NAME.match(name):
            raise ValueError(f'[agents] "{name}" should be a single word, like researcher')
        if not isinstance(caps, list) or not all(isinstance(c, str) for c in caps):
            raise ValueError(f'[agents] {name} should be a list, like ["read", "draft"]')
        got = []
        for c in caps:
            c = c.strip().lower()
            if c not in CAPABILITIES:
                raise ValueError(f'[agents] {name}: "{c}" isn\'t a capability; use '
                                 + ", ".join(CAPABILITIES))
            got.append(c)
        out[name] = tuple(c for c in CAPABILITIES if c == "read" or c in got)
    return out


def allowed(rules, name: str = "") -> tuple | None:
    """What agent ``name`` may do under ``rules``; ``None`` means every tool."""
    if rules is None:
        return None
    if rules.error:
        return ("read",)
    if rules.agents is None:
        return None
    return rules.agents.get(name or DEFAULT, ("read",))


def may(caps: tuple | None, tool: str) -> bool:
    return caps is None or capability(tool) in caps


def refusal(tool: str, name: str, caps: tuple) -> str:
    who = f"agent {name}" if name else "an agent that gives no name"
    return (f"The constitution doesn't let {who} use {tool}: it needs {capability(tool)}, "
            f"and [agents] {name or DEFAULT} allows {', '.join(caps)}. Ask the user to do "
            "it, or to change constitution.toml.")


def plain(agents: dict) -> list:
    """The scopes in words."""
    def caps_words(caps):
        return ", ".join(caps[:-1]) + " and " + caps[-1] if len(caps) > 1 else caps[0]

    out = []
    default = agents.get(DEFAULT, ("read",))
    out.append(f"AI agents over MCP may {caps_words(default)}"
               + ("" if DEFAULT in agents else " (no default scope is set)") + ".")
    for name, caps in agents.items():
        if name != DEFAULT:
            out.append(f"Started with `openleads mcp --as {name}`, an agent may "
                       f"{caps_words(caps)}.")
    return out
