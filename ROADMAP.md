# Where OpenLeads is going

Sales software is a walled database with a send button. Apollo, ZoomInfo and Hunter
own the data, so they own the market. Senders have every incentive to send more,
and the people on the other end have no say at all.

OpenLeads already does the basics in the open: it finds people from public sources,
labels every email by how we know it, and runs the workspace on your machine. The
next five features push that into the parts of go-to-market that nobody has opened
up yet. None of them exist as open source today. Most of them can only be built by a
project that has no database to protect and nothing to gain from more email.

| | Feature | In one line | Builds on |
|---|---|---|---|
| 1 | [`outreach.txt`](#1-outreachtxt-robotstxt-for-cold-email) **(shipped in 5.7.0)** | Companies say how they want to be contacted, and what they're looking for. Senders listen. | `emails/groundtruth.py` (already reads `security.txt`), suppression, the pre-send hook |
| 2 | [Glass Box](#2-glass-box-receipts-and-one-unsubscribe) **(shipped in 5.8.0)** | Every email says how you were found, "erase" means erase, and a shared opt-out list never learns who you checked. | evidence labels, `workspace/scoring.explain`, `sites.py` publishing, List-Unsubscribe |
| 3 | [The Commons](#3-the-commons-an-open-data-layer-for-sales) (formats shipped in 5.9.0) | An open, community-owned dataset of company email formats and real cold-email outcomes. | `emails/patterns.py`, the `patterns` table, the nightly benchmark |
| 4 | [Signals](#4-signals-the-public-internets-changelog) (stack, map and hiring shipped) | The public internet's changelog as free intent data: new sites, stack changes, hires, filings. | sources, `watch`, workflow triggers, `insights/techstack.py` |
| 5 | [Autopilot with a constitution](#5-autopilot-with-a-constitution) (constitution, ledger and earned autonomy shipped) | A sales department an AI agent can run, inside limits the engine enforces and a ledger proves. | the approval queue, warm-up health gates, the facts check, MCP |

Each one ships on its own, and each one makes the others stronger. They're numbered in
the order we plan to build them. Discussion for each lives in its
[RFC issue](https://github.com/Samyrrrrrr990/openleads/issues?q=label%3Arfc); the
design will change as people push on it.

---

## 1. `outreach.txt`: robots.txt for cold email

**The problem.** A website can tell crawlers what to skip (`robots.txt`) and tell
security researchers where to report (`security.txt`). It has no way to tell a
salesperson "not by email", "talk to this address instead", or "we are actually
shopping for payroll software this quarter". So everyone guesses, and the inbox
fills with guesses.

**The idea.** A small open spec for a file at `/.well-known/outreach.txt`:

```text
# https://example.com/.well-known/outreach.txt
Contact: mailto:vendors@example.com
Policy: ask-first               # open | ask-first | no-cold-email
Wanted: payroll software, SOC 2 auditors
Unwanted: SEO, lead generation, offshore development
Frequency: 1/quarter
Agent: https://example.com/mcp  # where a seller's agent can ask a buyer's agent
Expires: 2027-12-31
```

OpenLeads honors it by default, in the engine and not behind a setting:

- `no-cold-email` puts the domain on the suppression list before anything is written.
- `Contact:` replaces the guessed address, and the lead is labeled **found** because
  the company published it.
- `Wanted:` is the strongest intent signal there is: the company said so. It becomes a
  filter, a fit-score reason and a fact the writer may quote.
- `Unwanted:` and `Frequency:` are enforced by the pre-send hook machinery that
  already holds emails today.

**Why it hasn't happened.** Every sending tool makes money when you send more. A
standard that lets recipients say no has to come from someone who doesn't. An
open-source project with no send quota to sell is the natural place for it.

**Why it can work now.** OpenLeads already fetches `security.txt` for ground-truth
addresses (`emails/groundtruth.py`), already has a suppression list and a pre-send
hook, and already explains every lead. The client side is small. The real work is
adoption, so the plan includes the other side too: a generator page on the site, an
`openleads outreach-txt check <domain>` validator, a GitHub Action that lints the
file, a weekly adoption count published next to the benchmark, and a registration
request for the well-known URI with IANA (RFC 8615).

**What it changes.** Companies get a way to receive less junk and better vendors.
Senders get higher reply rates and a written record that they respected a stated
preference. When buyers have agents, the `Agent:` line lets two agents settle "is
this relevant?" before a person reads anything.

**Status: shipped in 5.7.0.** The [spec](./docs/outreach-txt.md) (draft 1), the
parser, enforcement on every cold email (`Policy`, `Contact`, `Unwanted`,
`Frequency`, ask-first), `Wanted` in the fit score, the writer and a People filter,
`openleads outreach-txt check` and `new`, the `check_outreach_txt` MCP tool, and a
[generator and checker](https://samyrrrrrr990.github.io/openleads/outreach-txt/) on the
site. Still to do: the `Agent:` handshake, a GitHub Action that lints the file, the
weekly adoption count, and the IANA registration.

---

## 2. Glass Box: receipts and One Unsubscribe

**The problem.** The person receiving a cold email can't see how they were found.
Under GDPR Article 14, a sender who got your data from somewhere else has to tell you
where, and almost no tool helps them do it. And unsubscribing from one sender does
nothing about the next fifty.

**Receipts.** Every email can carry a short link to a receipt for that message:

- where the address came from, with the evidence label OpenLeads already records
  ("published on acme.com/team, seen 30 Nov", or "built from the format used at
  acme.com")
- why you, in the sender's own fit-score reasons (`workspace/scoring.explain`)
- what the sender keeps about you, and a one-click erase that deletes it from their
  workspace

Receipts are static pages signed with the sender's key, published the same way
**Sites** publishes a website today. There's no OpenLeads server in the middle.

**One Unsubscribe.** A shared opt-out list that every OpenLeads install checks before
it sends. The person adds themselves, from any receipt or unsubscribe page, and
confirms by email so no one can add someone else. Senders check it the way Have I
Been Pwned checks passwords: they send the first five characters of a SHA-256 hash
and get back a bucket of hashes to compare locally. The list never learns which
address a sender was checking, and the buckets are static files, so the list costs
almost nothing to host and anyone can mirror it.

**Honest limits.** A hashed address is still personal data; regulators say so. The
list holds only people who asked to be on it, for the one purpose they asked, and
the only thing it reveals is that an address opted out of cold email. That trade is
written into the spec, not hidden.

**What it changes.** Recipients finally have a reason to like a sending tool. Mailbox
providers reward exactly this (fewer complaints, fewer bounces), so the senders who
use it land in the inbox more often. The strongest criticism of cold-email software
becomes this project's best argument.

**Status: shipped in 5.8.0.** We started where no server is needed. The receipt travels
in the email itself: every cold email ends with how the address was found and why.
The full receipt goes in a reply ("where did you get my email?" gets it as the
suggested answer). "Erase" deletes the person everywhere and keeps only a hash. One
Unsubscribe ships as an open static-file [format](./docs/one-unsubscribe.md) with
hash-prefix lookups, `openleads optout publish`, and checks before every send, so
teams and communities can share lists today. Still to do: signed, hosted receipt pages,
and a public list where people add themselves, confirmed from their own mailbox,
without a central server learning who they are.

---

## 3. The Commons: an open data layer for sales

**The problem.** The paid tools' real moat is observation. Hunter knows `acme.com`
uses `first.last@` because it has seen it. Every OpenLeads install learns the same
thing (`emails/patterns.py` records a domain's format the first time it sees a real
address) and then keeps it on one laptop.

**The idea.** An open dataset of company email formats, and nothing else: a domain,
a format such as `{first}.{last}`, how many independent installs saw it, and what kind
of evidence they saw (published, server-confirmed). No names. No addresses. It lives
as plain files in a public Git repository, so it's diffable, forkable and mirrored,
and the code that builds it is open.

- **Pull** is free and needs no account: `openleads commons pull`.
- **Push** is opt-in, and `openleads commons export` shows exactly what would be
  shared before anything is.
- **Poisoning** is handled with quorum (a format is published only after at least
  three independent installs agree and nothing contradicts it), with spot checks
  against the ground truth the nightly benchmark harvests on its own, and with
  contributor weight that grows when past contributions are later confirmed.
- **Privacy:** free-mail domains are never included (the engine already skips them),
  and neither is any domain with fewer than three observed people, so a format can
  never single out one person.

The second half is the **Open Cold Email Index**: opt-in, aggregated outcomes with
differential-privacy noise (reply, bounce and unsubscribe rates by industry, evidence
tier, email length and send hour), published every night like `BENCHMARK.md`. Vendor
"benchmarks" are marketing built on private data. This would be the first public
dataset of what actually works, and anyone can check the method.

**What it changes.** It's a network effect in open source: every install makes every
other install's results better, and the free data gets better as more people use
it. That's how an open project beats a closed database: by having more
contributors, not more money.

**First step:** a read-only Commons seeded from the benchmark's own ground truth, and
`commons export` so people can see what they would share.

**Status: the formats half shipped in 5.9.0.** `commons/formats.csv` lives in this
repository with a CI test that enforces the rules; `openleads commons pull`, `status`
and `export` work, and searches refresh it weekly ([docs](docs/commons.md)). Only
published addresses count, never ones a mail server merely accepted. The file starts
small: the nightly benchmark rarely sees three people at one company, so for now it
grows by pull request. Automatic uploads are deliberately not built yet, because a
list of domains where you've seen three people says which companies you prospect; it
needs a design that hides that first. Building it turned up two older accuracy bugs,
now fixed: team pages' investor lists were read as staff, and `security@` was read
as a person. The Open Cold Email Index is next.

---

## 4. Signals: the public internet's changelog

**The problem.** A list tells you who exists. The money is in who just changed: a
company that opened, switched tools, started hiring or raised money. That "intent
data" is sold by a few vendors for five or six figures a year, and you can't see how
it's made.

**The idea.** Signals are public, checkable change events, each delivered with its
evidence, the same way every email carries its label:

| Signal | Comes from | Example |
|---|---|---|
| New business online | Certificate Transparency logs, filtered by a working mail server and a real homepage | a dental practice's site goes live this morning |
| Stack change | a diff of `insights/techstack.py` on the homepage | removed Intercom, added Crisp |
| Hiring | careers pages, Hacker News "Who is hiring" (already a source) | first Head of Sales |
| Building | public GitHub repositories and dependencies | a company adopts a competitor's SDK |
| Filing | SEC EDGAR, Companies House | a new registration or a material event |
| Opening | new OpenStreetMap entries | a new gym in your city |

A signal is one Python file with `poll(since)`, the same shape as a source, so the
community can add them the way it adds sources. Signals become workflow triggers:
"when a company in my ICP posts its first sales role, draft an email that mentions
the post". The post goes into the research brief as a fact, so the facts check
(`writing/quality.py`) still holds: nothing in the email is invented.

**Honest limits.** Certificate logs are noisy (test sites, hobby projects), so the
filter matters more than the feed. Each feed's terms apply, and the signals that
read websites stay as polite as the sources do today.

**What it changes.** Free, explainable intent data, which no vendor will ever give
away, because it's their product.

**First step:** stack-change and new-business signals, wired to the existing `watch`
command and the workflow "new leads" trigger.

**Status: the first two shipped in 5.10.0.** Stack changes (your companies' homepages,
re-checked weekly during scheduled runs) and new places on the map (OpenStreetMap
places at version 1 since a date, in place of the noisier certificate logs for now),
each with its evidence link, on Today, in `openleads signals`, and as the
`list_signals` MCP tool ([docs](docs/signals.md)). Hiring followed in 5.12.0: new
postings on each company's public job board (Greenhouse, Lever, Ashby, Workable, found
from links on its own site), sales roles first. 5.13.0 made signals workflow triggers:
"when a company starts hiring for sales, write an email" builds a workflow whose drafts
open with the signal itself. 5.16.0 added Hacker News "Who is hiring" posts that link
a workspace company's own site. 5.17.0 put a Draft emails button on each signal, and
5.18.0 read the Certificate Transparency logs for new sites on a workspace company's
own domain (careers.acme.com), rather than every new domain on the internet, which is
the noisy version. 5.19.0 added new public repos at the GitHub organization a
company's homepage links to, and 5.22.0 added launches and front-page stories on
Hacker News that link to a company's own site; 5.23.0 posts a morning digest of
new signals to Slack or Discord. Filings are next.

---

## 5. Autopilot with a constitution

**The problem.** AI agents can already find leads, write emails and read replies.
Almost nobody lets them send, because the limits live in a prompt, and a prompt can
be talked out of anything. The one-person company everyone is talking about needs a
sales department it can actually hand work to.

**The idea.** A `constitution.toml` that the engine enforces underneath the model,
whatever the agent says:

```toml
[budget]
emails_per_day = 40
model_spend_per_week_usd = 5

[who]
fit_grade_at_least = "B"
regions = ["US", "CA", "GB"]
respect = ["outreach.txt", "one-unsubscribe"]

[what]
facts_only = true                 # every sentence about the lead traces to a fact
claims_forbidden = ["pricing", "guarantees"]

[escalate]
replies_mentioning = ["price", "contract", "legal", "complaint"]

[autonomy]
start = "propose"                 # propose -> send within budget
earn_after = { sends = 200, bounce_rate_below = 0.02, complaints = 0 }
lose_on = { complaints = 1 }
```

- **Capabilities, not trust.** An agent connects over MCP with a scoped token. It can
  propose anything; it can only do what the constitution allows. Today
  `approve_draft` can only send a draft that is already waiting for approval; the
  constitution makes that idea general.
- **Earned autonomy.** An agent starts by proposing. After a track record (sends,
  bounce rate, zero complaints) it may send a small daily budget on its own. One
  complaint takes that back. Warm-up already works this way for volume: healthy days
  move the ramp forward and a warning holds it.
- **A ledger that proves it.** Every action the agent takes is appended to a
  hash-chained log, each entry carrying the hash of the one before. The owner can
  check that nothing was skipped, edited or hidden, the same way you'd check a git
  history.

**What it changes.** This is the first open-source safety layer for an agent acting
in the real world with real recipients, and the pattern doesn't stop at sales.
Agents that pay invoices, post publicly or hire people need the same three things:
hard limits below the model, autonomy earned from a track record, and a record no one
can quietly rewrite.

**First step:** the constitution file with budgets, `who` and `escalate`, enforced in
the send path, plus the hash-chained ledger.

**Status: the first step shipped in 5.11.0.** `constitution.toml` with `[budget]
emails_per_day`, `[who] fit_grade_at_least` and `countries`, `[what] never_say` (exact
phrases, in place of claim categories for now) and `[escalate] replies_mentioning`,
checked in the send path under every caller; a file with a mistake holds everything.
The ledger chains every real send, hold, agent tool call, erase and constitution
change, and `openleads ledger verify` names the first entry that was changed. Agents
read their limits with the `get_constitution` MCP tool; people see them in Settings →
Autopilot ([docs](docs/autopilot.md)). Earned autonomy followed in 5.14.0: `[autonomy]`
holds first emails from schedules, workflows and sequences for approval until the
ledger shows enough clean sends, and one complaint (a reply calling it spam or
unsolicited) takes that back; complaints live in the ledger, so an erase can't wipe
them. Agent scopes followed in 5.15.0: `[agents]` gives each MCP agent a list of
capabilities (read, find, draft, workspace, send), tools outside it are hidden and
refused, and `openleads mcp --as NAME` picks a named scope. A model spend budget, and
scopes proven by a token for agents connecting over the network, are next.

---

## How they fit together

`outreach.txt` and One Unsubscribe feed the constitution's `respect` list. The
Commons and Signals give agents better information to decide with. Receipts make
every send auditable by the person who received it, and the ledger makes it
auditable by the person who owns the agent. Put together, they're an open layer for
go-to-market: open data, open consent, open evidence, and agents bound by rules
anyone can read.

## Help build it

Each feature has an [RFC issue](https://github.com/Samyrrrrrr990/openleads/issues?q=label%3Arfc)
for the design discussion. The fastest ways to help:

- Argue with the design in the RFC issues, especially on privacy and abuse.
- Write a signal or a source. Each one is a single Python file
  ([guide](./docs/sources.md)).
- Publish an `outreach.txt` for your own company
  ([generator](https://samyrrrrrr990.github.io/openleads/outreach-txt/)), and tell us
  what was missing.

If you want to follow along, star or watch the repository. Releases and RFC updates
are posted there first.
