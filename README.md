<div align="center">

# OpenLeads

**Describe a customer. Get the people, with every email labeled by how we know it.**

OpenLeads searches free public sources for the businesses and people you describe,
finds their work emails, and marks each one *found*, *pattern* or *guessed*. Then it
works them like Apollo does: lists, ICP scoring, sequences, tasks and a deal pipeline.
It runs on your machine, with no API keys and nothing to pay.

[![PyPI](https://img.shields.io/pypi/v/openleads.svg?color=blue)](https://pypi.org/project/openleads/)
[![npm](https://img.shields.io/npm/v/openleads.svg?color=blue)](https://www.npmjs.com/package/openleads)
[![Python 3.8+](https://img.shields.io/badge/python-3.8%2B-3776AB.svg?logo=python&logoColor=white)](https://www.python.org/)
[![CI](https://github.com/Samyrrrrrr990/openleads/actions/workflows/ci.yml/badge.svg)](https://github.com/Samyrrrrrr990/openleads/actions/workflows/ci.yml)
[![Live benchmark](https://github.com/Samyrrrrrr990/openleads/actions/workflows/bench.yml/badge.svg)](./BENCHMARK.md)
[![License: AGPL v3](https://img.shields.io/badge/license-AGPL--3.0-blue.svg)](./LICENSE)

[Website](https://samyrrrrrr990.github.io/openleads/) &nbsp;|&nbsp;
[Docs](https://samyrrrrrr990.github.io/openleads/docs/) &nbsp;|&nbsp;
[Live benchmark](./BENCHMARK.md) &nbsp;|&nbsp;
[Roadmap](./ROADMAP.md) &nbsp;|&nbsp;
[Changelog](./CHANGELOG.md)

**New:** [Signals](./docs/signals.md) tell you who just changed (new roles, a new
tool on their site, a place new on the map) and can start a workflow.
[Autopilot](./docs/autopilot.md) lets an AI agent send inside a constitution it can't
talk its way past, with autonomy it earns and a ledger that proves what it did.

</div>

```bash
pipx install "openleads[all]"          # or: pip install "openleads[all]", or: npx openleads
openleads "find 30 rust devs in Berlin and email them about our hiring tool"
openleads today                        # replies, emails to approve, tasks due
openleads find "dentists in Austin"    # ten leads, every email labeled
openleads web                          # the app at http://127.0.0.1:8787
```

Say what you want and OpenLeads shows the plan before anything runs:

```text
$ openleads "email 5 fintech founders about our tool"
Plan
  1. Find      5 fintech founders, deliverable emails only
  2. Write     an email to each about our tool
  3. Queue     them for you to approve in openleads today (nothing sends yet)

Run it? [Y/n]
```

Emails wait for your yes in [Today](./docs/today.md) unless you add `--live`.

<img src="https://raw.githubusercontent.com/Samyrrrrrr990/openleads/main/docs/assets/app-plan.jpg" alt="The OpenLeads app on Today. A request typed into the ask box, every weekday at 9am email 20 agencies in Miami about our SEO audit, has come back as a six-step plan read by the built-in rules, with Not now and Save schedule buttons. The sidebar lists Today, People, Outreach, Workflows, Pipeline and Settings." width="100%" />

<sub>The app (`openleads web`) on the demo workspace (`openleads demo`, invented data): the plan comes first, and nothing runs until you say so.</sub>

## One tool instead of five subscriptions

| What you'd otherwise pay for | What OpenLeads does, free and on your machine |
|---|---|
| A people and email database | `find` across 12 public sources, every email labeled *found*, *pattern* or *guessed* |
| An email finder and verifier | `verify`: seven checks, most of which work without port 25 |
| A sequencer with warm-up | sequences, an approval queue, and warm-up with seed inboxes and health gates |
| Workflow automation | workflows you describe in a sentence or wire on a canvas, with test runs that never send |
| A CRM for outbound | people, companies, lists, tasks, a deal pipeline and ICP fit scoring |
| An AI writer | the Claude or ChatGPT subscription you already have, with a check that nothing is invented |
| Intent data | [signals](./docs/signals.md): new roles on a company's job board or on Hacker News, a changed tool stack, a new site on its domain, a new public repo, a launch on Hacker News, new places on the map, each linked to its source |
| An AI SDR you have to trust | [Autopilot](./docs/autopilot.md): limits in a file the engine enforces, autonomy earned from a clean record, a hash-chained ledger |

No account, no API keys and no telemetry. Your leads stay in a SQLite file in
`~/.openleads`.

## Every email says how we know it

Most free finders call a `first.last@` guess "valid". OpenLeads labels each address
with where it came from, then decides separately whether it is safe to send:

| Evidence | Meaning |
|---|---|
| **found** | Published on the company's site, in a public commit or security.txt, or confirmed by the mail server |
| **pattern** | Built from an address format already seen at that company |
| **guessed** | The most common format for that name. Nothing confirms it, and the label says so |

| Tier | What happens |
|---|---|
| **safe** | Sent by default |
| **risky** | Held for your review unless you opt in |
| **bad** | Dropped (no mail server, disposable, or it bounced) |

Seven checks decide the tier, and most of them work without port 25, which home
internet providers block: two DNS-over-HTTPS resolvers that must agree on the mail
server, SPF and DMARC, disposable/role/free-mail lists, Gravatar, published
addresses, learned company patterns, and SMTP with catch-all detection when port 25
is open. [How the scoring works](./docs/deliverability.md).

## Companies can say no, and it listens

A company can publish an [`outreach.txt`](./docs/outreach-txt.md): one text file that
says whether it takes cold email, where cold email should go, and what it's shopping
for. OpenLeads reads it for every company it finds and follows it for every email it
sends. There's no setting to turn that off.

```text
# acme.com/.well-known/outreach.txt
Policy: ask-first
Contact: mailto:vendors@acme.com
Wanted: payroll software
Unwanted: SEO
```

Email to jane@acme.com is held and the panel offers vendors@acme.com instead. If your
pitch is payroll software, Acme ranks higher and the draft may say they're looking.
[Write one for your company](https://samyrrrrrr990.github.io/openleads/outreach-txt/)
or check one with `openleads outreach-txt check acme.com`.

## Measured against live data every night

Unit tests can't tell you whether "dentists in Austin" returns dentists, so a GitHub
Action runs the same real searches against the live sources every night, asks for ten
leads each, and commits what came back to [BENCHMARK.md](./BENCHMARK.md), empty
nights included. Run it yourself with `openleads bench`.

## An open dataset, not a private database

Paid finders know `acme.com` uses `first.last@` because they've seen it. So does
OpenLeads, and [the Commons](./docs/commons.md) is where installs share it: an open
file of company email formats in this repository
([`commons/formats.csv`](./commons/formats.csv)). A row is a domain, a format and a
count. No names, no addresses, never a free-mail domain, and never a format seen for
fewer than three different people. It starts small and grows by pull request
(`openleads commons export` shows what you could add). Searches refresh it once a
week, and when OpenLeads has seen nobody at a company it builds the address from the
Commons format instead of guessing.

## Who just changed, with the evidence

A list tells you who exists. [Signals](./docs/signals.md) tell you who just changed:
a company in your workspace added or removed a tool on its website ("added Crisp,
removed Intercom"), posted new roles on its job board ("hiring for sales: Account
Executive, SDR"), or a business was newly added to the map in your city. Each one
links to the page or record it came from, shows up on Today, and is free to check.

```sh
openleads signals openings "dentists in Austin"   # places new on the map this week
openleads signals stack                           # your companies' websites, re-checked
openleads signals hiring                          # new roles on their job boards
```

A workflow can act on one the hour it lands. Describe it in the workflow editor,
"when a company starts hiring for sales, write an email and create a task", and each
draft opens with what happened: "Saw Acme is hiring for an Account Executive, so I'll
keep this short." Drafts wait for your approval on Today.

## Let an agent send, within limits it can't talk its way around

Agents can find leads, write emails and read replies; almost nobody lets them send,
because the limits live in a prompt. [Autopilot](./docs/autopilot.md) puts them in a
`constitution.toml` that the engine checks under every send, whoever asked: a daily
budget, who a first email may go to, phrases that hold an email, and reply words that
hand a conversation back to you. Autonomy is earned: first emails from schedules,
workflows and sequences wait for your approval until 200 clean sends (by default), and
one complaint puts them back. Each agent gets only the tools its scope allows
(`openleads mcp --as researcher`). Every send, hold and agent action goes in a
hash-chained ledger, so nothing in it can be edited or removed without
`openleads ledger verify` saying where.

```sh
openleads constitution init     # a starter file to edit
openleads ledger verify         # "Ledger intact: 1,204 entries."
```

## Every email says how you found them

Every cold email ends with where the address came from and why the person is getting
it, with "stop" and "erase" one reply away:

```text
--
Why you're getting this: you're VP of Finance at Acme, and your
address is published on acme.com/team. Reply "stop" and I won't
write again, or "erase" and I'll delete everything I have about you.
```

"Erase" removes them from every table and keeps only a hash, so no search adds them
back. "Where did you get my email?" gets their receipt as a ready answer
(`openleads receipt jane@acme.com --reply`). Teams can share one opt-out list that's
checked by hash prefix, so it never learns who you were about to email
(`openleads optout publish`). [How Glass Box works](./docs/glass-box.md).

## What you can search

One sentence fans out across the sources that fit it. You never have to pick one,
but `-s name` pins a source.

| Ask for | Searched | Example |
|---|---|---|
| Local businesses, any city | OpenStreetMap (Overpass and Nominatim) | `"accountants in Toronto"` |
| Startup founders, companies hiring | Y Combinator, Hacker News | `"AI startup founders"` |
| Companies by industry | Wikidata, SEC EDGAR | `"fintech companies"` |
| Developers | GitHub | `"rust developers in Berlin"` |
| ML builders | Hugging Face | `"ML engineers"` |
| Researchers | OpenAlex | `"machine learning researchers"` |
| Everyone at one company | the company's own site | `"emails at stripe.com"` |
| US healthcare providers | NPI Registry | `"pediatricians"` |

Companies are turned into named people from their team and about pages. When a
search comes back short, OpenLeads says which source failed or ran out of time and
what to try next. Need a source we don't have? A source is
[one Python file](./docs/sources.md).

## Work your leads

Everything you find lands in a local workspace: the same data in the dashboard, the
terminal and your AI assistant.

<table>
<tr>
<td width="50%"><img src="https://raw.githubusercontent.com/Samyrrrrrr990/openleads/main/site/assets/app-today.webp" alt="Today in the OpenLeads app: replies waiting on you, emails to approve with a quality score and an Approve button, tasks due, and an ask box at the bottom." /></td>
<td width="50%"><img src="https://raw.githubusercontent.com/Samyrrrrrr990/openleads/main/site/assets/app-analytics.webp" alt="Pipeline analytics: people, emails sent in 30 days, reply rate and bounce rate, each flagged when the sample is too small to judge, a chart of emails and replies per day, and reply rates by seniority." /></td>
</tr>
<tr>
<td><b>Today.</b> Replies waiting on you, emails to approve, tasks due. Type what you want at the bottom and read the plan before it runs.</td>
<td><b>Analytics.</b> Sends, replies and bounces over time, and who replies by seniority, department, industry and source. Small samples are flagged, not dressed up.</td>
</tr>
<tr>
<td><img src="https://raw.githubusercontent.com/Samyrrrrrr990/openleads/main/site/assets/app-connections.webp" alt="Settings, Connections: built-in rules in use, Claude found on this computer with a Use Claude button, ChatGPT, Anthropic, OpenAI, Gemini, OpenRouter and Ollama, and mailboxes for Gmail, Outlook, Zoho or any provider." /></td>
<td><img src="https://raw.githubusercontent.com/Samyrrrrrr990/openleads/main/docs/assets/dashboard-deals.png" alt="A deal pipeline board with Qualify, Meeting, Proposal, Negotiation, Won and Lost columns, each with its value, under open pipeline, weighted forecast, won and win rate." /></td>
</tr>
<tr>
<td><b>Connections.</b> Pick a model (your Claude or ChatGPT subscription, an API key, or a free one) and a mailbox. Each is tested before it's saved.</td>
<td><b>Deals.</b> A drag-and-drop pipeline with a weighted forecast. People and companies get Apollo-style filters, lists, ICP fit from A to D, tasks, templates and CSV import.</td>
</tr>
</table>

```bash
openleads people --fit A --never-contacted                 # best untouched leads
openleads lists add "Q4 dentists" --where dental
openleads seq enroll "Q4 outbound" --list "Q4 dentists"
openleads tasks --bucket today
openleads import apollo-export.csv --list "Imported"
```

[Workspace guide](./docs/workspace.md) &nbsp;|&nbsp; [Sequences guide](./docs/sequences.md) &nbsp;|&nbsp; [Moving from Apollo](./docs/from-apollo.md)

## Use it from Python

```python
import openleads

leads = openleads.find("gyms in Sydney", count=20)
for lead in leads:
    print(lead.email, lead.evidence, lead.tier)
leads.write("gyms.csv")            # .csv, .json or .jsonl
print(leads.report.summary())      # which sources ran, what failed, why it stopped
```

[Python API](./docs/python-api.md)

## Use it from Claude, Cursor or Claude Code

OpenLeads is an [MCP server](./docs/mcp.md). Your assistant can find and verify leads
mid-conversation, and work your lists, tasks and sequences:

```bash
claude mcp add openleads -- openleads mcp
```

```json
{ "mcpServers": { "openleads": { "command": "openleads", "args": ["mcp"] } } }
```

> *"Find 10 law firms in London with emails we can actually send to, save them to a list called London law, and give me a call task for each partner."*

The assistant can search and edit your workspace and run your morning from
[Today](./docs/today.md). The one tool that sends, `approve_draft`, only sends a draft
already waiting for your approval.

[![OpenLeads MCP server](https://glama.ai/mcp/servers/Samyrrrrrr990/openleads/badges/score.svg)](https://glama.ai/mcp/servers/Samyrrrrrr990/openleads)

On [Glama](https://glama.ai/mcp/servers/Samyrrrrrr990/openleads) you can browse the
server's tools, see its quality score, and try it in the
[MCP Inspector](https://glama.ai/mcp/inspector) before installing anything.

## Use the model you already pay for

Everything works with no model. Connect one and it reads your requests, writes the
drafts and sorts your replies:

```bash
openleads setup ai
```

It finds what this computer has: your Claude or ChatGPT subscription (through the
`claude` or `codex` CLI), an Anthropic, OpenAI or Gemini key, a free OpenRouter
model, or Ollama. Nothing is spent until you pick one, and the model never decides
on its own that something goes out. [Your model](./docs/ai.md)

## Automate it

Describe a workflow in a sentence and read it back as steps, or wire it on a
canvas: triggers (schedule, new leads, a reply), find, verify, filter and split by
tier, write email, wait, send, add to a list or sequence, create tasks, and export.
Test runs never send; every run shows what each step did. Sends stay inside your
daily cap, warm-up ramp and business hours, and stop for anyone who replies.
Warm-up sends to seed inboxes, checks inbox placement and holds the ramp when
health slips. [Sending and warm-up](./docs/sending.md)

Running a web agency? Pick a lead in **Sites** and it builds them a better
website: the right template, their name, phone and city, and the words written
for them by your Claude subscription. Ask for changes in plain words, preview
it, and send the owner the link. [Sites](./docs/sites.md)

```bash
openleads workflow templates                       # 7 ready-made workflows
openleads workflow new dentists --from local-business-outreach   # arrives paused
openleads workflow run dentists      # a test run: finds and writes, never sends
```

```bash
openleads recipe add miami "marketing agencies in Miami" --every "weekdays 9am" --send
openleads watch add new-dentists "dentists in Austin"     # tell me only about new matches
openleads schedule on      # one agent: launchd, cron or Windows Task Scheduler
openleads runs             # what ran, what it found, what failed
```

[Workflows](./docs/workflows.md) &nbsp;|&nbsp; [Writing emails](./docs/writing.md) &nbsp;|&nbsp; [Timed runs](./docs/timed-runs.md). Exports go to CSV, Google
Sheets, Notion, Airtable, HubSpot or any webhook. There is also a GitHub Action:

```yaml
- uses: Samyrrrrrr990/openleads@v5.23.0
  with: { query: "marketing agencies in Miami", count: 50 }
```

## Where it's going

Five things no open-source tool does yet, in the order we plan to build them. The
[roadmap](./ROADMAP.md) has the design for each, and every one has an
[RFC issue](https://github.com/Samyrrrrrr990/openleads/issues?q=label%3Arfc) open for argument.

1. **`outreach.txt`** (shipped in 5.7.0). A file at `/.well-known/outreach.txt` where a
   company says how it wants to be contacted and what it's shopping for. OpenLeads
   honors it by default.
2. **Glass Box** (shipped in 5.8.0). Every email says how the address was found,
   "erase" means erase, and a shared opt-out list that never learns who you checked.
3. **The Commons** (first half shipped in 5.9.0). An open dataset of company email
   formats with no names or addresses, checked in CI and refreshed weekly. Next:
   anonymous contributions, and real cold-email outcomes with differential privacy.
4. **Signals** (stack changes and new places in 5.10.0, hiring in 5.12.0, workflow
   triggers in 5.13.0, Hacker News hiring posts in 5.16.0, one-click drafts in 5.17.0,
   new sites from certificate logs in 5.18.0, new GitHub repos in 5.19.0, Hacker News
   launches in 5.22.0). The public
   internet's changelog as free intent data; filings next.
5. **Autopilot with a constitution** (shipped in 5.11.0, earned autonomy in 5.14.0, agent scopes in 5.15.0). A sales department an AI agent can run, inside
   limits the engine enforces and a tamper-evident ledger proves.

If you want to see these land, star or watch the repo. That's also how other people
find it.

## Install

```bash
pipx install "openleads[all]"     # recommended
pip install openleads             # minimal: the standard-library engine and CLI
npx openleads                     # Node: sets up a private Python environment on first run
```

```bash
openleads doctor    # checks your setup: DNS, port 25, mailbox
openleads demo      # the dashboard on an invented workspace
openleads           # chat: type what you want
```

Python 3.8 or newer on macOS, Linux or Windows. Full walkthrough:
[quickstart](./docs/quickstart.md).

## Commands

```bash
# start
openleads "find 30 rust devs in Berlin and email them"   # see the plan, run it on a yes
openleads today                                        # what needs you
openleads web                                          # the dashboard (--demo: invented data)

# find
openleads find "50 fintech founders, verified only" -o leads.csv
openleads find "accountants in Toronto" --explain     # the plan, each source's status, hints
openleads company stripe.com                           # tech stack, socials, phones, people
openleads enrich my-list.csv                           # your names and companies, emails labeled
openleads verify ada@acme.io

# reach out (a dry run unless you add --live)
openleads write "rust developers in Berlin" --variants 2 --explain   # drafts, scored, with the brief
openleads run "rust developers in Berlin"

# the workspace
openleads people | companies | lists | seq | tasks | deals
openleads import | export | dedupe | stats | backup

# set up and automate
openleads setup                  # mailbox and identity (also: setup doctor, setup config)
openleads workflow | mcp
```

`openleads --help` shows the ten everyday commands; `openleads help all` lists every
command. Older ones (recipe, watch, drip, crm, campaign...) all still work.

## How it works

```mermaid
flowchart LR
    Q["'dentists in Austin'"] --> P[Query parser]
    P --> F[Planner<br/>picks the sources]
    F --> S1[OpenStreetMap]
    F --> S2[YC, HN, GitHub, Hugging Face,<br/>OpenAlex, EDGAR, Wikidata, NPI]
    S1 & S2 --> D[People from team pages<br/>+ real-name check]
    D --> E[Email checks<br/>harvest, pattern, MX, SMTP, Gravatar]
    E --> L[Leads with evidence and tier]
    L --> W[Workspace, sequences, exports]
    E <--> DB[(Local SQLite<br/>learned patterns, workspace)]
```

The engine is Python standard library only. Requests that fail transiently are
retried, a search returns within its time budget with whatever finished, and every
run produces a report of which sources answered, which fell back and why. Your
leads, drafts, mailbox credentials, learned patterns and the whole workspace live in
`~/.openleads`. There is no hosted backend, no account and no telemetry.
[Architecture](./docs/architecture.md).

## Responsible use

OpenLeads is for legitimate prospecting, recruiting and research. You are
responsible for anti-spam law (CAN-SPAM, GDPR, CASL) and each source's terms. It
ships the guardrails: dry runs by default, a suppression list, one-click
unsubscribe, warmup caps and no tracking pixels.
[Responsible use](./docs/responsible-use.md).

## License

Open source under [AGPL-3.0](./LICENSE).

### Using OpenLeads at a company?

Go ahead. It's free for non-profits, solo founders and small teams, and for any
company that runs it internally to find leads and send its own email. You don't
need to ask.

Email samyar.shafiee2009@gmail.com if your company wants to keep its changes to
OpenLeads private, build it into a closed-source product, or offer it to other
people as a hosted service. The AGPL asks you to publish your source in those
cases. A commercial license is the other way, and we work out the terms by email.
There's no price list. If you host it for others and do publish your source,
I'd still like a short note. [Details](./COMMERCIAL-LICENSE.md).

## Contributing

The most useful contribution is a new source ([guide](./docs/sources.md)); the next
is a query that `openleads bench` scores badly, with the fix. See
[CONTRIBUTING.md](./CONTRIBUTING.md). Thanks to everyone who has sent a pull
request, including @xmejl, @harrisonoconnorhover and @Shalinipks, and to
@gabrielaoimevbore-beep, whose PR started the pre-send hook.

## Thanks

[OpenStreetMap](https://www.openstreetmap.org/copyright) contributors,
[OpenAlex](https://openalex.org), [`yc-oss/api`](https://github.com/yc-oss/api),
[Hugging Face](https://huggingface.co), the [NPI Registry](https://npiregistry.cms.hhs.gov/),
SEC EDGAR, Wikidata, Gravatar, and the US Social Security Administration for its
given-name data. The dashboard and website use
[Atkinson Hyperlegible](https://www.brailleinstitute.org/freefont/) by the Braille
Institute.

<!-- mcp-name: io.github.Samyrrrrrr990/openleads -->
