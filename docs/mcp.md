# Use it from Claude, Cursor, or any AI tool (MCP)

OpenLeads ships a [Model Context Protocol](https://modelcontextprotocol.io)
server, so an AI assistant can find and verify leads for you mid-conversation:

> "Find 10 dentists in Austin with emails we can actually send to, and draft a
> short intro for each."

…and work your CRM with you:

> "Who in my workspace is an A-grade fit and has never been contacted? Put them in
> a list called *Q4 dentists*, add them to the *Local practices* sequence, and
> make me a call task for the three most senior."

It runs locally over stdio, with no extra dependencies and no keys. Searches go
from your machine to the same public sources the CLI uses.

## Set it up

**Claude Code: the plugin.** The MCP server plus five skills (a company brief, find customers from
your website, prospect, a morning signals briefing, reviewing drafts) and three
commands, `/openleads:customers`, `/openleads:lookalike` and `/openleads:today`:

```text
/plugin marketplace add Samyrrrrrr990/openleads
/plugin install openleads@openleads
```

**One click:** [Add to Cursor](https://cursor.com/en/install-mcp?name=openleads&config=eyJjb21tYW5kIjoidXZ4IiwiYXJncyI6WyJvcGVubGVhZHMiLCJtY3AiXX0=) ·
[Install in VS Code](https://insiders.vscode.dev/redirect/mcp/install?name=openleads&config=%7B%22type%22%3A%22stdio%22%2C%22command%22%3A%22uvx%22%2C%22args%22%3A%5B%22openleads%22%2C%22mcp%22%5D%7D). Both run `uvx openleads mcp`, so they need
[uv](https://docs.astral.sh/uv/); with OpenLeads installed, `openleads mcp` works the
same.

**Claude Code, the server only**

```bash
claude mcp add openleads -- uvx openleads mcp       # or: -- openleads mcp
```

**Codex CLI**

```bash
codex mcp add openleads -- uvx openleads mcp
```

**Claude Desktop** (`claude_desktop_config.json`), **Cursor** (`~/.cursor/mcp.json`),
**Windsurf**, **Zed** and others use the same shape:

```json
{
  "mcpServers": {
    "openleads": { "command": "uvx", "args": ["openleads", "mcp"] }
  }
}
```

Installed it with pip or pipx? Use `{"command": "openleads", "args": ["mcp"]}` instead.
Everything runs on your machine, and the workspace in `~/.openleads` is the same one
the CLI and the app use.

## Tools

| Tool | What it does |
|---|---|
| `find_leads` | Plain-English search ("fintech founders", "law firms in London"). Returns people and companies with an email, a deliverability tier (`safe`/`risky`) and evidence (`found`, `pattern`, `guessed`). Takes `count`, `verified_only`, `budget_seconds` (default 45), optional `location`, `source`, `seniority` and `department` filters, and `save_to_list` to also save the results into a workspace list. |
| `customers_for_site` | A website gives who buys from it: up to three kinds of buyer, each with the exact words on the site that point to it, as searches. With `run=true` it also finds them (`count` per buyer, `budget_seconds` shared) and saves them to the list "Customers for <site>". See [Start from your website](customers.md). |
| `find_lookalikes` | A customer's website gives more like it: what kind of business it is (with the words on its site that say so) and where, as one search. With `run=true` it finds them and saves the list "Like <site>". |
| `company_software` | The software a company has set up, from its public DNS, with the record behind each product ([how](./xray.md)) |
| `company_history` | When a company's pricing, headline, tools and customers changed, with archived copies ([how](./log.md)) |
| `unmask_email` | Which tool sent a cold email, what it tracks, how to get out ([how](./unmask.md)) |
| `who_do_i_know` | People you already know at a company, from your own mailbox headers, LinkedIn export or contacts ([how](./known.md)) |
| `named_customers` | The customers a company names on its own site (logo wall, case studies, testimonials), each with the page it was found on and how its website is known. `save: true` saves them as companies on the list "Named by <site>". |
| `find_email` | A name plus a company domain gives the most likely address, with evidence. |
| `verify_email` | Checks one address: `safe`, `risky` or `bad`, and why. |
| `list_sources` | Lists what OpenLeads can search. |
| `check_outreach_txt` | Reads a company's [`outreach.txt`](outreach-txt.md): whether it takes cold email, where it should go, what it wants and doesn't. With `to` (and `message`), says whether that email would be sent or held, and why. |

### `find_leads` in detail

- **Time limit.** `budget_seconds` is a hard limit: the search returns whatever it
  has found by then. The default, 45 seconds, fits inside the 60-second tool-call
  timeout most clients use; raise it (up to 300) only if your client waits longer.
- **Filters.** `location` ("Austin, TX") when the place isn't in the query;
  `source` to pin one source (an unknown name comes back as an error with the
  closest match); `seniority` (`owner, founder, c_suite, partner, vp, head,
  director, manager, senior, entry`) and `department` (e.g. `sales,marketing`),
  comma-separated.
- **Stable shape.** Every lead always has `first_name`, `last_name`, `email`,
  `title`, `organization`, `website`, `city`, `country`, `tier`,
  `confidence_pct`, `evidence`, `contact_type` (`person` or `company`) and
  `source`, even when empty; other fields appear when known.
- **Short results explain themselves.** When fewer leads come back than asked,
  the result adds a compact `report` — a one-line `summary`, the `stop_reason`
  (`exhausted`, `budget`, …) and each source's `status` (`ok`, `degraded`,
  `empty`, `failed`, `timeout`, `skipped`) with its first problem — and a `hint`
  such as "OpenStreetMap is busy right now — re-run in a minute or raise
  --budget". An assistant can pass that on instead of guessing.

### Workspace tools

These read and change your saved workspace — the same data as the dashboard and
`openleads people`. They never send email (only `approve_draft`, below, does): enrolling someone in a sequence queues
the steps, which then run on their own schedule inside your warmup cap.

| Tool | What it does |
|---|---|
| `search_contacts` | Search saved people by text, stage, email status, seniority, department, tag, list, minimum fit score, or never contacted. |
| `get_contact` | One person's full record: profile, company, notes, open tasks, deals, sequences and recent activity. |
| `contact_receipt` | What you keep about one person and how you got it, with a reply ready to send when they ask where you got their email. |
| `get_constitution` | The limits every send obeys, from the user's `constitution.toml`, in plain words: today's email budget and what's left, who first emails may go to, phrases that hold an email, and reply words that hand a conversation to a person. Plus whether the ledger still checks. |
| `list_signals` | Recent signals with their evidence: a company in your workspace changed the tools on its website or posted new roles on its job board, or a business was newly added to the map. |
| `search_companies` · `get_company` | Companies by text, technology (e.g. HubSpot), industry or stage; one company with its people and deals. |
| `list_tasks` | The follow-up queue (open, overdue, today, upcoming, done). |
| `pipeline` | Deals by stage with open, weighted, won and win-rate totals. |
| `list_sequences` | Sequences with their steps, status and reply numbers. |
| `workspace_stats` | Contacts, sends, reply rate, tasks, pipeline, fit grades and data issues at a glance. |
| `draft_from_signal` | Act on a signal from `list_signals`: write emails to the people saved at that company, each opening with what changed, and queue them for approval in Today. Nothing is sent. |
| `draft_email` | Write (never send) a first email or follow-up for a saved contact or a `find_leads` lead. Returns subject, body, a 0-100 quality score with reasons, the research brief it used, and A/B variants. |
| `save_contacts` | Save people (e.g. `find_leads` results) into the workspace, optionally into a list with tags. Existing contacts are updated without blanking fields. |
| `add_to_list` · `set_stage` · `tag_contacts` · `add_note` | Organize people: lists, stages, tags, notes. |
| `create_task` · `complete_task` | Follow-ups with natural due dates (`tomorrow`, `+3d`, `fri`). |
| `create_deal` · `move_deal` | Open and advance deals (`12k`, `$2.5k`); winning one makes the contact a customer. |
| `enroll_in_sequence` | Add people or a whole list to a sequence; anyone it skips comes back with the reason. |

### Today tools

| Tool | What it does |
|---|---|
| `today` | What needs the user now: replies waiting (with a snippet), first emails waiting for approval (subject, body, quality score), tasks due, new leads and heads-ups. |
| `approve_draft` | Approve a waiting first email, optionally with an edited subject and body. **This really sends it**, through the normal sender (suppression, warmup cap and pre-send hook still apply). |
| `skip_draft` | Skip a waiting email so it never sends. |
| `snooze` | Hide a reply (`kind: "reply"`, `ref`: the email) or move a task (`kind: "task"`, `ref`: its id) until `tomorrow`, `+3d`, `fri` or a date. |
| `mark_reply_done` | Mark a contact's reply as handled. |

`approve_draft` is the only tool that sends email, and only a draft that is already
waiting in the queue. It is annotated as destructive and open-world, so clients that
ask before such tools will ask you. See [Today](today.md).

Read-only tools are annotated `readOnlyHint`, so clients that ask before running
write tools will do so for the ones that change your data.

### Prompts

The server also offers four ready-made requests. Claude Desktop, Cursor, VS Code and
other clients that support MCP prompts list them as slash commands or in a prompt
picker, so starting is one click:

| Prompt | Asks for | What it does |
|---|---|---|
| `find_customers` | `site`, optional `place` | Reads your site, shows each kind of buyer with the quote behind it, and runs only after you say yes. |
| `more_like` | `site`, optional `place` | Says what kind of business a customer is and where, quoting its site, then finds more like it. |
| `prospect` | `who` | Finds the people or businesses you describe and shows each email's evidence. |
| `morning` | nothing | Replies to answer, drafts waiting, tasks due, and what changed at the companies you watch. |

Each prompt only asks; the tools do the work, under the same scopes as everything
else. Every prompt tells the model to label each email found, pattern or guessed and
not to send anything you haven't approved.

### Limit what an agent may use

Your constitution decides which kinds of tool an agent gets: `read`, `find`, `draft`,
`workspace` and `send`. Tools outside its list aren't shown to it, and a call to one
anyway is refused and recorded in the ledger:

```toml
# ~/.openleads/constitution.toml
[agents]
default = ["read", "draft"]                  # any agent that doesn't give a name
researcher = ["read", "find", "workspace"]   # the one started with --as researcher
```

Give an agent its own list by starting it with a name:

```json
{ "mcpServers": { "openleads-research": { "command": "openleads", "args": ["mcp", "--as", "researcher"] } } }
```

The ledger records its actions as `agent (researcher)`. See
[Autopilot](autopilot.md#what-an-agent-may-use).

## What the evidence means

The model sees the same honesty labels you do:

- **found**: the address was published on the web, or the mail server confirmed it.
- **pattern**: built from a pattern we saw a real address use at that domain.
- **guessed**: a common pattern with nothing confirming it. Don't send these
  without checking.

Tell your assistant to prefer `tier: safe` for anything it will email.
