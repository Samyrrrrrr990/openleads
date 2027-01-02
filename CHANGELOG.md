# Changelog

All notable changes to OpenLeads are documented here. Format loosely follows
[Keep a Changelog](https://keepachangelog.com/), and the project aims for
[Semantic Versioning](https://semver.org/).

## [Unreleased]

- **`openleads signals changelog`: changelog and release-notes signals.** Finds each workspace
  company's changelog or release-notes page from a link on its own homepage, reads its RSS/Atom
  feed or dated headings, baselines on the first look, and turns new entries into one signal
  per company linked to the entry (`shipping` kind, `signals_shipping` setting, workflow trigger,
  and email brief/templates).

## [6.0.1] - 2026-12-25

- `openleads log` and `openleads plan` no longer say a plan's price went up when its old price is
  still on the page. GitHub's pricing page read as "Copilot $10 to $100", which mixed up two plans.

## [6.0.0] - 2026-12-25

New commands for looking things up. Each answers from public records and shows the record.

- **`openleads xray stripe.com`: the software a company has set up**, from its public DNS, in
  about a second. To turn on single sign-on or send email, a company publishes a record that
  names the product. `--evidence` prints each one, and two domains get compared.
  [Docs](docs/xray.md) · [in your browser](https://samyrrrrrr990.github.io/openleads/xray/)
- **`openleads uses linear`: who has it.** The same check over 4,400 or so active Y Combinator
  companies, your workspace, or your own list. `--top` ranks every product.
- **`openleads log linear.app`: git log for a company.** When its pricing, headline, tools and
  named customers changed, from the Internet Archive, with an archived copy behind every line.
  `--html` writes a page you can share. [Docs](docs/log.md)
- **`openleads unmask message.eml`: which tool sent that cold email**, whether it tracks opens
  and clicks, what gives it away, and how to get off the list. It never opens a link in the
  email. [Docs](docs/unmask.md) · [in your browser](https://samyrrrrrr990.github.io/openleads/unmask/)
- **`openleads exposed`: where your own address is public**, and the setting that closes each
  place. [Docs](docs/exposed.md)
- **`openleads plan` and `openleads apply`: a pipeline as files in Git.** `openleads.toml` says
  who to find and which companies to watch. A new GitHub Action runs it each morning, commits
  what changed and opens an issue with the news. It never writes leads in a public repository.
  [Docs](docs/pipeline.md)
- Ask in words: "what software does linear.app use?" and "when did notion.so change its
  pricing?" work in the terminal, the chat and the app.
- New MCP tools: `company_software`, `company_history` and `unmask_email`.
- Reading a homepage's tech stack is about ten times faster, with the same results.

## [5.29.0] - 2026-12-21

- **Who you already know.** `openleads know acme.com` checks for a warm introduction before
  you email a stranger. It reads the From, To, Cc and Date lines of your own mailbox
  (read-only, never subjects or messages), your LinkedIn `Connections.csv`, or your
  contacts, and keeps the result on your computer. Someone counts only when mail went both
  ways. `openleads know` lists every saved company where you know someone, `--intro` writes
  a note asking who to talk to (never sent), and `--forget` deletes it all. It also shows
  after a search, next to emails waiting for approval, on a person's page, under
  **People, Who you know** in the app, and to agents as the MCP tool `who_do_i_know`.
  [Docs](docs/known.md)
- **The first run asks one question.** An empty workspace used to open on a page of zeros
  and a request for your mailbox. Now the app and the terminal both ask "What's your
  website?" and go straight to a plan.
- **A shorter sidebar.** Sites, Workflows and Pipeline moved under More, which stays open
  once you open it.
- `openleads signals digest` can go out weekly: `openleads config set signals_digest_every
  weekly` (Mondays, or the first run after). Thanks to @devsoniclk (#46).
- Typing a website, "who uses linear.app" or "more like acme.com" in the `openleads` chat
  now does what it does everywhere else. It used to be treated as a search.
- Fixed: `openleads customers` looked for a software company's customers around its head
  office (gyms in Missoula, for Mindbody). For software it now asks where to look.
- After the first search that finds five or more people, the terminal asks once for a star
  on GitHub. It never asks again, and never in scripts or CI.

## [5.28.0] - 2026-12-04

- **Know when a competitor lands a customer.** `openleads customers-of linear.app
  --watch` remembers what the site names, and from then on a new logo, case study or
  testimonial there becomes a `customer` signal ("linear.app now shows a case study
  about Globex") with the page as evidence. Scheduled runs look about once a day
  (setting `signals_customers`); `openleads signals customers` looks now. A redesign
  that shows many names at once becomes the new starting point, not a flood. In the
  app: **Watch for new ones** under a "who uses ..." answer, and a New customers tab
  on People > Signals. MCP: `named_customers` with `watch: true`.

## [5.27.1] - 2026-12-04

- 5.27.0's release build stopped on a lockfile typo (the version bump also renamed a
  dependency), so nothing was published under that number: 5.27.1 is the first 5.27
  on PyPI and has everything listed under 5.27.0. Versions are now bumped with
  `scripts/bump_version.py`, which changes only OpenLeads' own version.

- `openleads lookalike` and `openleads customers-of` no longer print "tip: ... now lives
  under `openleads customers`" the first time: they never moved.

## [5.27.0] - 2026-12-04

- **`openleads customers-of competitor.com`: the customers a company names on its own
  site.** It reads the homepage and its customers page for the logo wall ("Trusted
  by ..."), case studies and testimonials, and lists each company with the page it was
  found on. A company gets a website only when the case study or logo links to it, the
  name is a domain (Crypto.com), or `<name>.com`'s own title says the name, and that
  last check runs only for names that can't be anyone else's (not "Oscar" or "Boom").
  Investor, press and integration logos are left out. `--save` puts the ones with a
  website on the company list "Named by <site>", each with a note saying where it was
  named. On linear.app it finds 23 customers, 22 with a website.
- Say it: `openleads "who uses linear.app"`, or in the app's Ask, which lists them with
  a Save button. The live demo has a recorded one. MCP tool `named_customers` (scope
  `find`), and the find-customers skill uses it for "who uses <competitor>".

- The Claude Code plugin gains `/openleads:lookalike bestcustomer.com`.

- **MCP prompts.** `openleads mcp` now offers four ready-made requests
  (`find_customers`, `more_like`, `prospect`, `morning`) that Claude Desktop, Cursor
  and other clients show as slash commands. Each asks the model to quote its
  sources, label every email and wait for your yes. See [docs/mcp.md](docs/mcp.md#prompts).

## [5.26.1] - 2026-12-04

- **Find more like this** on a company in the app opens Ask with "find more like
  <their site>". Ask's starters gain "Start from a website", and `#/ask?q=...` opens
  Ask with a request already planned (nothing runs until you say yes).

- An OpenStreetMap mirror that is down answers with an HTML page; the search report
  now says "its database is unavailable" or "rate limited" instead of a JSON error.
- `lookalike` asks each search for one extra result, so leaving out the customer
  itself doesn't cost a slot.

## [5.26.0] - 2026-12-04

- **`openleads lookalike bestcustomer.com`: more like your best customer.** It reads a
  customer's website, says what kind of business it is (its own words or its
  schema.org type, quoted) and where, then finds more of the same and saves them to
  the list "Like <their site>". A site that talks about dentists as who it serves is
  a vendor to dentists, not a dentist, so it isn't counted as one; software companies
  get an honest "can't tell" instead of a guess. Also: `openleads "find more like
  acme.com in Dallas"`, Ask in the app, and the `find_lookalikes` MCP tool, which the
  Claude Code plugin's find-customers skill now uses.
- **A city from the page.** When a site has no structured address, "Yoga classes in
  Austin, TX" or "based in Denver, CO" is now read as its city, for `customers` and
  `lookalike` both.
- `customers --write` with no pitch of yours and none on the site now says to set one
  (`openleads setup`) instead of writing an email about nothing in particular.
- **One trade means that trade.** `openleads find "HVAC companies in Austin"` searched
  every trade at once and came back with cabinet makers and fence builders. Plumbers,
  electricians, HVAC companies, roofers and landscapers now each search their own
  OpenStreetMap tag; "contractors" still searches them all.
- **`customers` names the trade.** A site with "Electrical Contractor Software" and
  "HVAC Business Software" pages now plans electricians and HVAC companies, each with
  its quote, instead of one generic "contractors".

## [5.25.1] - 2026-12-04

- **A live demo of the app** at https://samyrrrrrr990.github.io/openleads/demo/: the real
  app, running in your browser on the invented demo workspace. Every screen reads from
  a recording of `openleads web --demo`; two requests replay real runs and say so;
  anything that would change data or reach the internet points you to the install.
  Rebuild it with `npm run build:demo` in `app/` (`app/demo/record.mjs` re-records).
- **`customers` quotes the sentence, not the paragraph.** A buyer's quote now ends at
  the sentence that names them, so "Book a free demo today." no longer rides along.
  The product line under your site's name keeps whole sentences instead of stopping
  mid-word.
- **A short name for your site.** A page title like "Housecall Pro - The #1 all-in-one
  solution for your home services business" now shows as "Housecall Pro".
- Fixed: a cut-off line in a box printed a stray color code when output wasn't a
  terminal.
- **A new README GIF** of `openleads customers` (`launch/customers.tape`).

## [5.25.0] - 2026-12-04

**OpenLeads in your agent, and your website in the app.**

- **A Claude Code plugin.** `/plugin marketplace add Samyrrrrrr990/openleads`, then
  `/plugin install openleads@openleads`. It adds the MCP server and four skills Claude
  uses on its own: `find-customers` (who should I sell to? from your website, with
  quotes), `prospect` (leads with every email labeled), `morning-signals` (Today plus
  hiring, launches, new sites and repos, each with its source) and
  `cold-email-review` (checks drafts against what's known, sends only what you
  approve). Plus `/openleads:customers yoursite.com` and `/openleads:today`. The
  server starts with what your machine has: an installed `openleads`, else `uvx`,
  else `pipx run`.
- **One-click installs** for Cursor and VS Code, and `codex mcp add` for Codex, in
  [the MCP guide](docs/mcp.md). They run `uvx openleads mcp`, so the newest version
  is used without a separate install.
- **Customers in the app.** Type "find customers for acme.com in Austin" (or just your
  site) in Ask or Today: the plan shows who buys from you with the words on your site
  that say so, and Find them saves everyone to "Customers for acme.com". A site that
  can't be read gets an answer saying so, not an empty plan.
- `AGENTS.md` for coding agents working on OpenLeads, and `llms.txt` on the website
  for AI search.

## [5.24.0] - 2026-12-04

**Start from your website.**

- `openleads customers acme.com` reads your homepage and up to two pages it links to
  about who it's for (industries, customers, solutions, pricing), names up to three
  kinds of buyer, and turns each into a search: "dentists in Austin", "AI startup
  founders", "python developers". Say yes and it finds them, labels every email, and
  saves everyone to the list "Customers for acme.com".
- Every buyer is shown with the words on your site that point to it, copied exactly.
  With a model connected, the model reads the site, and any buyer whose quote isn't
  really on the page is dropped (the plan says how many). Without one, built-in rules
  read who your site says it's for ("built for dental practices", "the real estate
  CRM", "everything your studio or gym needs") and ignore you describing yourself.
- Local buyers search near `--in PLACE`, else the address on your site, else it asks.
- `--write` also queues a first email to each person, about what your site says you
  offer (your own pitch from `openleads setup` wins), for your approval. Nothing sends
  from here; opt-outs, people already talking to you and anyone emailed in the last
  two weeks are skipped.
- Or just say it: `openleads "find customers for acme.com in Austin"`, or `openleads
  acme.com`.
- MCP: a `customers_for_site` tool (scope `find`), so Claude, Cursor or Claude Code can
  answer "who should I sell to?" with the plan and its quotes, and find them with
  `run=true`.
- New guide: [Start from your website](docs/customers.md).

## [5.23.1] - 2026-12-02

**Fixed**

- `openleads signals` no longer prints a tip saying it "now lives under `openleads
  workflow`". It's an everyday command again, listed under Find in `openleads --help`
  with a description that covers hiring, launches, new sites and repos.
- A Hacker News signal's headline is cut to fit one line, so long Show HN titles don't
  wrap in the terminal or Today.

**Docs**

- A new README, with a demo GIF recorded from real output (`launch/demo.tape`).

## [5.23.0] - 2026-12-02

**Signals in Slack or Discord, every morning.**

- Set `notify_webhook` and scheduled runs post the day's new signals there once a
  morning: "OpenLeads: 3 new signals (Hiring 2, On Hacker News 1)", one line per
  company with what changed and its source link. Nothing is posted on a day with
  nothing new, and a post that fails keeps the signals for the next one.
- `openleads signals digest` shows what the next one will say; `--send` posts it now,
  `--to URL` posts it somewhere else once.
- Slack, Discord, Microsoft Teams, ntfy, Zapier, Make and n8n each get a body they
  accept. A generic webhook also gets the signals as JSON under `signals`.
- It goes out at 8am this computer's time or the first scheduled run after it
  (`signals_digest_hour`); off with `openleads config set signals_digest false`.
- People > Signals in the app has a webhook box, then a Send now button.
- `GET /api/signals/digest` previews it and `POST /api/signals/digest` sends it.

**Fixed**

- Alerts for failed scheduled runs, and the workflow Notify step, now reach Discord.
  Discord refuses a message without `content`, which is all they used to send it.

## [5.22.0] - 2026-12-02

**Signals: your companies on Hacker News.**

- `openleads signals news` asks Hacker News' public search (free, no key) for stories
  from the last two weeks that link to each workspace company's own site, and adds a
  signal for its launches and front-page stories: "On Hacker News: Show HN: Vercel
  Board (10 points)", linked to the discussion.
- A story counts only when its link is on the company's domain or a subdomain of it.
  The search is fuzzy (`stripe.com` also finds `stripes.com`), so the link is checked,
  and a story that only names a company never counts. On sites that host their users'
  work (Hugging Face, GitHub, Substack...) only the company's own pages count, so a
  user's model on huggingface.co isn't Hugging Face news.
- Launch HN posts always count, Show HN at 5 points, other stories at 40 (about the
  front page). A story that catches on later counts the day it crosses the line, once.
- Scheduled runs ask about a few dozen companies an hour, each about daily. Off with
  `openleads config set signals_news false`.
- Works everywhere signals do: Today and People > Signals (an On Hacker News tab with
  Check now), Draft emails ("Saw Vercel's Show HN for Vercel Board, so I'll keep this
  short."), the Signal trigger ("when a company is on Hacker News, write an email"),
  `list_signals` for agents, and `POST /api/signals/news`.
- Tested live on 8 companies in 5 seconds: Vercel's Show HN matched, and 60 Hugging
  Face hits for users' models were left out.
- A company's page (People > Companies, or the company link on any signal) lists its
  signals with when they happened and a Source link each.
- People > Companies gains a Latest signal column: each company's newest signal, its
  kind and how long ago, so the companies worth a look stand out without opening each.

## [5.21.0] - 2026-12-02

**Signal starters for workflows.**

- **Write when a company starts hiring for sales** (`hiring-for-sales`): one email to
  the best-fit person saved at the company, nobody emailed in the last 30 days, opening
  with the posting. It always waits for your approval in Today.
- **Look at every new site and repo** (`new-site-or-repo`): a task for today with the
  signal's headline and link, so you decide whether it's a reason to write.
- Templates gain `{{signal_title}}` (the signal's headline) and `{{signal_link}}` (its
  source).

## [5.20.0] - 2026-12-02

**A Signals page in the app.**

- **People > Signals** lists every signal, not just Today's five newest, with tabs for
  each kind (Hiring, New sites, New repos, Stack changes, New on the map) and how many
  of each there are. Every row has its Source link and Draft emails button.
- **Check now** looks again without waiting for a scheduled run: all four company
  checks from All, or just the one for the tab you're on. It says how many new signals
  it found, and when a free lookup limit stopped it early.
- Today's Signals panel gains a See all link.
- `GET /api/signals` now also returns how many signals there are of each kind.

## [5.19.0] - 2026-12-02

**Signals: new public repos.**

- `openleads signals repos` finds the GitHub organization each workspace company's
  homepage links to and adds a signal when it publishes a new public repo: "PostHog:
  Published 2 repos on GitHub: setup-hog and hoglog-viewer", linked to the repo.
- The organization comes only from the company's own homepage, never from its name;
  a link to a person's account is skipped. The first look records the current repos;
  later, repos created in the last month that weren't there become one signal. Forks
  and archived repos don't count.
- Scheduled runs look at a few companies an hour inside GitHub's free limit, each
  about weekly (a `github_token` raises it). Off with
  `openleads config set signals_building false`.
- New repos work everywhere signals do: Today with Draft emails ("Saw PostHog just
  published setup-hog on GitHub"), the Signal trigger ("when a company publishes a
  new repo"), `list_signals` for agents, and `POST /api/signals/repos`.
- Tested live: all 7 companies in a test workspace (Hugging Face, Linear, PostHog,
  Resend, Stripe, Supabase, Vercel) link their real GitHub organization from their
  homepage, and all 7 were read in 11 seconds.

## [5.18.0] - 2026-12-02

**Signals: new sites, from the public certificate logs.**

- `openleads signals new-sites` looks up each workspace company's domain in the
  Certificate Transparency logs (through SSLMate's Cert Spotter, free, no key) and adds
  a signal when it sets up a new name: "Set up careers.acme.com, a careers site",
  linked to the name's crt.sh page.
- Only names under the company's own domain count, from certificates under a month
  old; www, mail, staging, internal, CDN and preview names are left out. The first
  look records what's there; later looks fetch only certificates issued since, so a
  renewal is never news.
- Scheduled runs look at a few companies an hour, inside Cert Spotter's free limit,
  so each comes up about weekly. Off with `openleads config set signals_launch false`.
- New sites work everywhere signals do: Today (with Draft emails, whose first line
  becomes "Noticed Acme just set up careers.acme.com"), the Signal trigger ("when a
  company sets up a new site for careers"), `list_signals` for agents, and
  `POST /api/signals/new-sites`.
- Tested live: Hugging Face's first look recorded 17 meaningful names (autotrain,
  datasets-server, discuss, endpoints...) and the run stopped cleanly at the free limit.

## [5.17.0] - 2026-12-02

**Signals: draft emails from a signal in one click.**

- Each company signal in Today has a **Draft emails** button. It writes to the people
  you've saved at that company (best ICP fit first, three at most), each email
  opening with what changed ("Saw Acme is hiring for an Account Executive"), and puts
  them in *Emails to approve*. Nothing is sent. The signal then shows "3 waiting",
  and clicking again does nothing while they wait.
- People who opted out, bounced, are already talking to you, were emailed in the last
  two weeks or already have an email waiting are left out. With no one saved there,
  it says so and gives the command to find people.
- The same from the terminal: `openleads signals` now numbers each signal, and
  `openleads signals draft 12 --max 3` drafts from one.
- And for AI agents: a `draft_from_signal` MCP tool, scoped as `draft` in
  `[agents]`, since the emails still wait for approval.
- A hiring signal that lists its sales roles but no individual postings now still
  names the role in the email.

## [5.16.0] - 2026-12-02

**Signals: hiring posts on Hacker News.**

- `openleads signals hiring` (and the weekly scheduled check) also reads this month's
  Hacker News "Who is hiring?" thread. A post whose own link or apply address is a
  workspace company's site, or a subdomain of it, becomes a hiring signal linked to
  the post: "Hiring: Technical CSMs, SRE and 4 more (Hacker News)". It catches
  companies that don't link a job board from their site.
- Only the current month's thread counts ("Who wants to be hired?" and freelancer
  threads don't), a post that only shares a company's name never matches, and an
  apply address at a free mail service matches nobody.
- Roles are read from the post's own `Company | Role | Place` line, sales roles
  first. Tested live: the December thread's 75 posts parsed in about a second, and
  PostHog, which links no board from its site, matched its own post.

## [5.15.1] - 2026-12-02

**Fixed**

- A reply that calls your email spam or unsolicited now suppresses the address, so
  that person is never emailed again, and it no longer waits under *Replies to
  answer* unless it also mentions an escalation word.
- "Found you in my spam folder" and "not spam" no longer count as complaints (in
  5.14.0 they restarted the autonomy record), and neither does a bounce that says
  "rejected as spam": only a person's reply can be a complaint.

## [5.15.0] - 2026-12-02

**Autopilot: each agent gets only the tools its scope allows.**

- A new `[agents]` section in `constitution.toml` lists what an AI agent over MCP may
  do: `read`, `find`, `draft`, `workspace` and `send`. Tools outside the list aren't
  shown to the agent, and a call to one anyway is refused with a message saying which
  capability it needs, and ledgered as refused.
- `openleads mcp --as NAME` gives an agent its own scope (`researcher = ["read",
  "find"]`), and the ledger records its actions as `agent (NAME)`. An agent with no
  name uses `default`; a name the file doesn't list, or a file with a mistake, may
  only read. Without the section, every tool is allowed as before.
- `get_constitution` tells the agent what it may use; Settings → Autopilot shows each
  scope, and refused calls and complaints stand out in the ledger.
- Fixed: a complaint while autonomy was still proposing kept counting forever, so it
  could never be earned. It now restarts the record, and the ledger says so.

## [5.14.0] - 2026-12-02

**Autopilot: autonomy is earned, and a complaint takes it back.**

- A new `[autonomy]` section in `constitution.toml`. First emails from schedules,
  workflows and sequences wait in Today for your approval until every real send since
  then adds up to `earn_after` (200 sends, under 2% bounced, no complaints by
  default); then they go out on their own, inside the budget and every other rule.
  `lose_on` complaints (one by default) put them back in your approval queue, and the
  record starts again. `start = "send"` trusts it from the first day instead.
- A complaint is a reply whose new text calls the email spam, unsolicited or
  harassment, or says the person never signed up. It's written to the ledger, so
  erasing the person blanks who complained but keeps that someone did.
- Each change of level is a ledger entry, Today says when it happens, Settings →
  Autopilot shows how far the record is from earning it, `openleads constitution`
  prints it, and `get_constitution` (MCP) returns it for agents.
- `approve_first_emails = on` still holds every first email: the constitution can
  tighten what you set, never loosen it. A constitution with a mistake proposes.
- `openleads constitution init` now writes the `[autonomy]` section too.

## [5.13.0] - 2026-12-02

**Act on a signal the hour it lands.**

- A **Signal** trigger for workflows. It fires for each new signal since the last run
  (hiring, a stack change, a place new on the map, or any), optionally only when it
  mentions a word such as "sales" or "Intercom". Company signals pass on the contacts
  you've saved at that company, and the run says when there's no one there yet;
  places pass on the business. A test run doesn't use the signals up.
- Describe it in plain words: "when a company starts hiring for sales, write an email
  and create a task", "when a company drops Intercom, notify me", "when a new
  business opens, add them to list New openings".
- Write email opens with the signal itself: "Saw Acme is hiring for an Account
  Executive, so I'll keep this short.", "Noticed Beta just moved off Intercom",
  "Congrats on the opening." Templates get `{{signal}}` ("you're hiring for Account
  Executive"), with a fallback for runs without one: `{{signal|your news}}`.
- Fixed: the hiring opener said "for a Account Executive"; roles that start with a
  vowel sound now get "an".

## [5.12.0] - 2026-12-02

**Signals: who's hiring.**

- `openleads signals hiring` looks at the public job board of every company in your
  workspace (Greenhouse, Lever, Ashby or Workable, found from links on the company's
  own site, never guessed from its name) and compares the postings with last time.
  New ones become one signal per company, sales roles first ("Hiring for sales:
  Account Executive, SDR and 1 more"), linked to the posting. A company that had no
  open roles shows as "Started hiring". The first look is a baseline.
- Boards are remembered for a month. With scheduled runs on, the check happens once a
  week (`signals_hiring` turns it off). Hiring signals show on Today with a briefcase
  and the number of new roles, on the company's timeline, in `list_signals` (MCP) and
  at `POST /api/signals/hiring`.
- Tested live on seven companies: four boards found from their own sites in two
  seconds; the three without one (a self-hosted jobs page, two JavaScript-only boards)
  are reported as having none.

## [5.11.0] - 2026-12-02

**Autopilot: limits an AI agent can't talk its way around, and a record it can't rewrite.**

### The constitution
- `~/.openleads/constitution.toml` holds limits the engine checks in the send path,
  before every email, whoever asked: you, a schedule, a workflow or an AI agent over
  MCP. `[budget] emails_per_day` counts every real send together (on top of warm-up),
  `[who] fit_grade_at_least` and `countries` limit who a first email may go to,
  `[what] never_say` holds any email with one of its phrases, and
  `[escalate] replies_mentioning` hands a conversation to a person: the reply shows on
  Today as needing you and nothing more goes to that contact until it's handled.
- A file with a mistake in it holds every email, previews included, and Today says so.
  A typo can't quietly remove a limit.
- `openleads constitution` shows what's in force and today's budget;
  `openleads constitution init` writes a starter file. Agents read the same with the
  new `get_constitution` MCP tool.

### The ledger
- Every real send, hold and failure, every MCP tool call that changes something, every
  Glass Box erase and every change to the constitution is appended to a hash-chained
  ledger with who asked (`you`, `agent`, `schedule`, `workflow`).
  `openleads ledger verify` names the first entry that was edited, removed or
  reordered, and prints the head to note elsewhere.
- Erasing a person blanks their details in the ledger and keeps the entries, so the
  chain still checks. Email bodies are kept only as a SHA-256.

### In the app
- **Settings → Autopilot**: the rules in plain words with today's budget, and the
  ledger with who asked, what happened and whether the chain is intact. A broken entry
  is marked.

[Autopilot](docs/autopilot.md).

## [5.10.0] - 2026-12-02

**Signals: who just changed, with the evidence.**

### Signals
- **Stack changes.** `openleads signals stack` fetches the homepage of every company in
  your workspace and compares the tools on it with last time: "Added Crisp, removed
  Intercom". The first look only records a baseline, and a page that doesn't answer
  or shows no tools at all (a bot wall) is never read as "removed everything". Each
  change lands on the company's timeline. During scheduled runs the check happens
  once a week (`signals_stack` turns it off).
- **New on the map.** `openleads signals openings "dentists in Austin" --days 7` lists
  places of that kind added to OpenStreetMap in that window (version 1 since the
  date), with the address and a link to the place's record and history. New on the
  map often means just opened; the history shows when it doesn't.
- Every signal is recorded once and carries its evidence link. They show up in a
  Signals panel on Today, in `openleads signals` (`--json`), as the `list_signals` MCP
  tool and at `GET /api/signals`. [Signals](docs/signals.md).

## [5.9.0] - 2026-12-02

**The Commons: an open dataset of company email formats. And two older accuracy bugs
it turned up, fixed.**

### The Commons
- `commons/formats.csv` in this repository: a domain, a format such as `{first}.{last}`,
  and how many different people it was seen for. No names, no addresses, no free-mail
  domains, and never a format seen for fewer than three people. A CI test rejects any
  row that breaks the rules.
- `openleads commons pull` downloads it, `status` shows what you have, and searches
  refresh it once a week (turn that off with `commons_auto`). It downloads the whole
  file, so nobody learns which companies you look up. **Settings → Health** shows it
  with a button.
- When OpenLeads has seen nobody at a company, it builds the address from the Commons
  format and labels it **pattern**, not guessed. What your own install saw comes first.
- `openleads commons export` shows what your workspace could add, and sends nothing.
  `--into commons/formats.csv` merges it into a fork for a pull request.
- Only published addresses count toward it: an address a mail server merely accepted
  doesn't, since `alex@acme.com` existing doesn't say which Alex. Erasing someone
  removes them from the count.
- The nightly benchmark adds what it sees. It starts small, and the docs say so:
  [The Commons](docs/commons.md).

### Fixed
- A team page's investor, advisor and customer lists were read as the company's
  people. On one startup's /about page, 16 investors (founders of other companies)
  came back as its staff, and the mail server accepting first-name addresses such as
  `alex@` made those leads look verified. People under those headings are now skipped,
  and an investor's title ("Infinitus Founder") is no longer mistaken for a "Founders"
  heading.
- `security@`, `privacy@`, `dpo@`, `founders@`, `bookings@` and 25 more shared mailboxes
  were treated as people (`security@` became a person named "Security") and could
  teach a domain a bogus `{first}` format. They're role addresses now, and a role
  address never teaches a format.
- The docs site linked files at the repository root (`../BENCHMARK.md`,
  `../THIRD-PARTY-NOTICES.md`, anything under `.github/`) to addresses that didn't
  exist.

## [5.8.0] - 2026-12-02

**Glass Box: every email says how you found the address, and "erase" means erase.**

### How you found them, in every cold email
- A cold email ends with a short paragraph: why the person is getting it (their role),
  where the address came from, and that "stop" or "erase" is all it takes. "Published
  on acme.com/team", "in your public GitHub commits", "built from the format other
  people at acme.com use", or "I guessed it, so sorry if it reached the wrong person".
  It's what GDPR Article 14 asks a sender to say. Turn it off with `glass_box`.
- The resolver now records the page an address was published on, so the notice can
  name it.
- You see the paragraph on the person's panel and under every draft in Today before
  you approve it. Today's draft editor used to say "Approve sends what you see here"
  while the footer was added unseen.

### Replies that act
- "stop" unsubscribes. "erase", "delete my data" or "forget me" stops all email to
  them at once and adds a task. Erasing is one click on their panel, so a misread reply
  can't delete anyone by itself.
- "Where did you get my email?" gets their receipt as the suggested answer.

### Receipt and erase
- **Receipt** (person panel, `openleads receipt`, the `contact_receipt` MCP tool):
  how they were found, why they fit, and every field, email, note and label you keep,
  written to them and ready to send.
- **Erase** (person panel, `openleads erase`): deletes the person from the contact,
  tags, lists, notes, timeline, tasks, drafts, sequences and send log. Only a SHA-256
  of the address stays, so no search, import or hand-add brings them back.

### One Unsubscribe
- A shared opt-out list as static files: `openleads optout publish ./optout` writes
  everyone who asked you to stop or erase them (never bounces or your own
  do-not-contact list). Host it anywhere and add its URL to `optout_lists`.
- Every email is checked against each list by a two-character hash prefix, like Have I
  Been Pwned checks passwords. The list never learns who you were about to email.
  Lists that can't be reached are skipped and asked again next time.
- The format is open: [docs/one-unsubscribe.md](docs/one-unsubscribe.md).

## [5.7.0] - 2026-12-02

**Companies can say how they want to be reached, and OpenLeads listens.**

### outreach.txt
- A company can publish a plain text file at `/.well-known/outreach.txt` that says
  whether it takes cold email (`open`, `ask-first` or `no-cold-email`), where cold
  email should go, what it's shopping for, what nobody should pitch, and how often
  one sender may write. The spec is in [docs/outreach-txt.md](docs/outreach-txt.md).
- OpenLeads reads the file for every company it finds and follows it for every cold
  email it sends, previews included. There's no setting to turn that off.
  - `no-cold-email` holds every cold email to that domain.
  - A `Contact:` address gets the cold email. Mail to anyone else there is held, and
    the person's panel offers to add that address in one click.
  - `Unwanted:` topics hold a pitch that mentions them.
  - `ask-first` allows one short email per person and no follow-ups until they reply.
  - `Frequency:` counts across the whole company, the current batch included. A
    sequence waits for the limit instead of giving up.
  - Once someone replies, their file no longer applies to the conversation.
- `Wanted:` is the strongest intent signal there is. A company whose Wanted list
  matches your pitch gets up to 15 more fit points, the writer may say so in the
  opener, and People can filter for them ("Wants what you sell").
- The person panel shows the file and what it means for that person, with a
  **Check again** button. Held emails say why on the timeline and in Today.
- `openleads outreach-txt check acme.com` reads and validates a live file (or
  `--file` for one on disk). `openleads outreach-txt new` writes one for your own
  company, interactively or from options.
- The MCP server has a read-only `check_outreach_txt` tool, so an agent can ask "may
  I email this person, about this?" before it writes anything.
- A page to write and check a file in the browser:
  [samyrrrrrr990.github.io/openleads/outreach-txt](https://samyrrrrrr990.github.io/openleads/outreach-txt/).
  Nothing typed there leaves the page.
- Lookups fail open: a site that can't be reached is treated as having no file and
  tried again later. Missing files are remembered for three days. Redirects must stay
  on the same site.

## [5.6.2] - 2026-12-01

**The GitHub Action works again, and the roadmap is public.**

### Fixed
- The GitHub Action (`uses: Samyrrrrrr990/openleads@...`) failed to load on every
  tag since 4.5.0: one unquoted input description made `action.yml` invalid YAML, so
  GitHub's runner refused it ("Mapping values are not allowed in this context").
  Pin `@v5.6.2` or later. The same line broke Dependabot's weekly Actions updates.
- CI now runs the action from the checkout on every pull request, so this can't
  come back unnoticed.

### Docs
- `ROADMAP.md`: the next five features (`outreach.txt`, Glass Box receipts and One
  Unsubscribe, the Commons, Signals, and Autopilot with a constitution), each with an
  RFC issue.
- The README shows the current app, what OpenLeads does in place of five paid tools,
  and where it's going.

## [5.6.1] - 2026-11-18

**Sites builds the whole thing for you, and warm-up starts with your mailbox.**

### Sites, in one screen
- Pick a lead (on Sites, or **Build site** on anyone in People) and OpenLeads
  picks the template that fits their trade, puts their name, phone, email and
  city on it, and has your model write the words for that business. Then you see
  the site, live, next to a log of what was done. No trip to Studio.
- The words come from your Claude subscription (or whatever model you picked).
  It never invents awards, prices, years or reviews: those become short
  placeholders in square brackets. **Use Claude** turns it on in one click.
- Ask for changes in plain words ("make the headline shorter", "warmer colours").
  The model writes Studio's editing commands and every one is checked against
  the site before it's applied. **Undo** steps back through each change,
  template switches and Claude's copy pass included.
- **Send** drafts a short email offering the site to the lead, publishes it if
  it isn't live, and sends it through your mailbox with the usual warm-up and
  unsubscribe rules. A second send goes as a follow-up.
- Desktop and phone previews, a template switcher, and **Studio** one click away
  for hand layout.

### Warm-up, part of connecting a mailbox
- Connecting a mailbox starts the warm-up and says so. The row under your mailbox
  shows today's allowance, switches the plan (Gentle, Standard, Fast, Off) and
  adds seed inboxes in place.

### Studio looks like OpenLeads
- The OpenLeads logo, typeface, colours and blue buttons, in light and dark.
- It follows the theme you chose in OpenLeads. Before, the server's security
  policy blocked the script that read it, so Studio only followed the system.
- No more "Zory" anywhere you can see, and save messages that say your sites
  live in your workspace, not in this browser.

### Under the hood
- `/studio/auto.js`: Studio's engines (templates, the validator, the renderer)
  as one module the app imports.
- New endpoints: `GET /api/sites/email`, `POST /api/sites/send`, `/api/sites/log`,
  `/api/sites/ai`. Site emails go through the approval queue as source `site`.
- CI runs Studio's tests.

## [5.6.0] - 2026-11-17

**Workflows you can describe, warm-up that warms, and Sites.**

### Workflows, redone in T3 Code's style
- Your workflows are a list on the left, like T3's threads: a dot for on, off or
  waiting on approval, and when each last ran.
- Describe one in a sentence in the composer at the bottom. A new workflow fills in
  at once; on one with steps you get T3's proposed-plan card first, and **Use this**
  swaps them in.
- **Steps** reads the workflow top to bottom the way a run walks it, branches
  indented under the step that splits. Test runs stream into it: a running count on
  each step, then items in and out, and the run's log underneath. **Canvas** is
  still there for wiring branches by hand.
- Undo and redo everywhere (`⌘Z`, `⌘⇧Z`), built on Studio's command history: a
  burst of typing, one drag or one described workflow is a single step, and the
  button says what it will undo.
- The sentence reader now maps stage names ("meeting booked" becomes Meeting) and
  reads a list source followed by a colon.

### Warm-up
- Plans that ramp cold volume along a curve: gentle (about a month), standard
  (about three weeks), fast (about twelve days), the old linear ramp, or off.
  Quieter weekends by default.
- Seed inboxes: OpenLeads sends short notes to your other mailboxes inside a send
  window. Give a seed an app password and it checks inbox or spam placement, moves
  notes out of spam and answers some.
- Health from bounces, spam placement, unsubscribes, replies and your DNS grade:
  healthy days move the ramp forward, a warning holds it, a bad bounce rate pauses
  cold sending. The Health tile now says what the ramp is doing, not just the score.
- New page: **Outreach, Warm-up**. New settings: `warmup_plan`, `warmup_window`,
  `warmup_weekends`, `warmup_volume`.

### Sites and Studio
- **Studio**, the drag-and-drop site builder (formerly Zory), now ships inside
  OpenLeads at `/studio/` with every template and feature included.
- **Sites** lists the demo sites you've built. **Build for a lead** opens Studio
  with a template filled in from that person's business.
- `{{site_url}}` in templates and sequences is the link to the site you built for
  that lead. Sites preview at `/s/<slug>/`; **Publish** writes a static folder and,
  with `netlify_token`, deploys to Netlify. New settings: `site_base_url`,
  `netlify_token`.

### Under the hood
- Schema migration 6: `warmup_log` and `sites` tables.
- New endpoints: `/api/warmup/*`, `/api/sites/*`, `POST /api/workflows/draft`.
- The release builds Studio into the wheel next to the app.

## [5.5.0] - 2026-11-12

**The app.** A new dashboard, forked from T3 Code's web app, with Today as home.

- Today is a dashboard: the queue of replies, emails to approve and tasks on the
  left; the month at a glance, pipeline by stage and connections on the right.
- Ask has its own tab. The plan card's button says what it will do, and nothing
  sends until you approve each email.
- Analytics is native, with small samples flagged instead of dressed up.
- Settings, Connections: connect a model or a mailbox with each service's own
  mark. A mailbox login is tested before anything is saved, and a key that the
  provider turns down is not kept.
- Settings, Health replaces Doctor, in plain words.
- On phones: a bottom tab bar, a More sheet, and stacked rows instead of tables.
- The theme shortcut is now Shift+T.

- `openleads web` opens on Today: replies, emails to approve, tasks, new people,
  and an ask box. Type a request, read the plan, press Run, watch it stream.
  Emails it writes wait for approval; a schedule is saved as a workflow.
- Six sections instead of fifteen pages: Today, People, Outreach, Workflows,
  Pipeline, Settings. `⌘K` jumps anywhere, finds a person, or sends a sentence to
  the ask box; `g` then a letter moves between sections.
- New screens for people (table, filters, a side panel per person), companies,
  lists, approvals, sequences, templates, workflows, deals, tasks, activity, the
  AI model and doctor. The workflow editor, compose, find people, import, data
  health, analytics and the full settings form are the classic ones, shown inside
  the app.
- The classic dashboard stays at `/classic/`; `openleads web --classic` makes it
  home. From a git checkout without a build you get it automatically.
- New endpoints: `POST /api/ask/plan`, `POST /api/ask/run` (stream) and
  `GET /api/drafts/waiting`.
- The classic dashboard under `/classic/` can now be framed by its own origin
  (and only that), so the app can show its screens. Nothing else changed in the
  security headers.
- The app's shell and interface pieces come from T3 Code (MIT); see
  `THIRD-PARTY-NOTICES.md`. The source is in `app/`; releases build it into the
  wheel, so installing from PyPI still needs no Node.

**Bring your own model.** OpenLeads can think with a model you already have.

- `openleads setup ai` lists what this computer has and connects one of three
  kinds: a subscription through its CLI (`claude`, `codex`), an API key (Anthropic,
  OpenAI, Gemini), or a free model (OpenRouter, Ollama, any OpenAI-compatible
  endpoint). Each choice is tested with one tiny call before it's saved.
  `--use <provider>` does it without a terminal.
- Nothing spends a subscription or paid key until you pick it. `auto` keeps using
  only an OpenRouter key or `ai_base_url`, as before, and only for the jobs it had
  before (reading requests, writing drafts).
- New setting `ai_provider_model` for a subscription or key; `ai_model` stays the
  OpenRouter, Ollama or custom endpoint model. Switching provider clears the first.
- The CLIs run in an empty scratch folder with no session and without your API keys
  in their environment. Claude runs with every tool off and none of your own MCP
  servers or settings; Codex runs in its read-only sandbox and is never given
  replies or your workspace.
- `openleads "..."` and chat: the model reads the request and OpenLeads builds and
  checks the plan, which says who read it. The model can't add a schedule, a
  sequence or a bigger count than you wrote, and a plan it reads as bigger than the
  rules did asks for a yes first. Anything odd falls back to the rules.
- Drafts come from the connected model, with the same facts check.
- Replies: the model can flag a reply the rules missed and suggests an answer for
  the ones that need you (Today, dashboard and MCP). It never hides one: a reply
  it thinks is a polite no stays on Today labelled "looks like a no". Rules still
  decide bounces, out-of-office and unsubscribes. At most ten model calls per inbox
  scan.
- Today opens with one or two sentences from your model on what matters most
  (terminal, `--json` as `line`, and the dashboard). Asked once until something
  changes.
- Ask about your workspace: `openleads "who replied and what do they want?"` or the
  same in chat. The model answers from a small summary of your workspace and says
  when it can't tell; a question that's really a search still searches.
- The dashboard follows T3 Code's look: the system font, zinc greys, a near-black
  dark mode with hairline borders and a blue primary. Email addresses in the people
  table and on contact cards keep Atkinson Hyperlegible so `l`, `I` and `1` never
  look alike.
- Today warns when the chosen model isn't working, and mentions an installed Claude
  or Codex CLI you haven't connected.
- Dashboard: Settings, AI model shows what's connected and what this computer has.
  **Use this** tests a provider before switching to it; **Test it** checks the
  current one.

## [5.3.0] - 2026-11-11

**Simple.** Say what you want and see the plan before it runs; one Today screen for
what needs you; ten commands up front instead of forty.

### Say it, see the plan, run it
- `openleads "find 30 rust devs in Berlin and email them about our hiring tool"`
  prints the plan (find, write, then queue or send) and runs it on a yes. Without
  `--live` the emails wait for your approval; with `--live` they send. `--yes` skips
  the question; `--json` prints the plan and the result.
- "Every weekday at 9am email 20 agencies in Miami about..." is saved as an active
  scheduled workflow instead of running now. "Add 20 fintech founders to my Founders
  sequence" finds and enrolls them, after checking the sequence exists. Edits (tag,
  move a deal, add a task) point you at their command.
- A one-word typo of a command gets "Did you mean `openleads find`?".
- Chat uses the same plans and confirms before anything runs.

### Today
- `openleads today`: replies waiting on you, emails to approve, tasks due or overdue,
  new leads since you last looked, and heads-ups (mailbox not connected, sending
  limit reached, bounces above 5%, a failed workflow, emails your pre-send hook held).
  On a terminal, act on each with one key: approve, edit, skip, done, snooze.
- The dashboard's home page opens with the same Today section; approving asks for
  confirmation in the row. The nav shows a count of what's waiting.
- MCP tools `today`, `approve_draft`, `skip_draft`, `snooze` and `mark_reply_done`.
- An approval queue: in new workspaces, unattended first emails (a sequence's first
  step, a scheduled workflow's Send, a campaign without `--live`) wait for a yes.
  Workspaces that were already sending keep sending (`approve_first_emails`).
- Replies keep their text: each one is stored on the contact's timeline, sorted
  (needs you, not interested, unsubscribe, out of office, bounce), and stops waiting
  once you've answered it (OpenLeads reads your Sent folder), marked it done or
  snoozed it. An unsubscribe request suppresses the address.
- An opt-in pre-send hook (a command or a URL) can hold any email before it goes, for
  your own checks or a service like Precleared (thanks to the PR #31 discussion).

### Fewer commands
- `openleads --help` shows ten commands, each naming the older commands that now live
  under it. `openleads help all` lists everything; every old command still works and,
  the first time you use one on a terminal, says where it lives now.
- New `openleads setup` (first-run setup, or `setup config|doctor|cache`) and
  `openleads web --demo`.

### Writing
- The quality gate charges for long dashes, first emails over 125 words and stock
  lines ("came across your profile", "hope this finds you well"). Drafts never
  contain long dashes.

### Added
- `pypi` source: maintainers of Python packages for a topic (a curated package
  list per topic, or an exact package name), with their published email when the
  package lists one (#29, thanks @Shalinipks).
- Daily ship notes to X and Bluesky and a weekly dev.to draft from CI, through
  their official APIs only.

### Fixed
- A duplicate "job title" key in the CSV enricher's column map.

## [5.2.0] - 2026-11-04

**Faster searches, real workflows, better emails.** Searches start every source at
once and stop waiting on slow servers; workflows become n8n-style node graphs you draw
and run; and every email is written from what OpenLeads actually knows about the lead,
scored, and easy to rewrite.

### Performance
- All planned sources start their first fetch at once, and Overpass mirrors are
  hedged: a second mirror is asked if the first hasn't answered within a second
  (never more than two at a time).
- Team-page discovery stops as soon as it has the people it keeps, and a company
  site that keeps timing out is skipped for the rest of the search.
- MX, SPF and DMARC lookups run concurrently; the lookup cache uses SQLite WAL
  (cache writes about 5x faster).
- `openleads find` exits as soon as it prints: leftover work stops when a search
  returns instead of crawling until the budget runs out.
- On the new offline latency benchmark (`bench/latency.py`), median search time fell
  from 25s to 12s and searches with a hanging site went from 1-4 leads to 10.
- Fixed a crash when `openleads.find()` closed SQLite while lookups were still running.

### Workflows (n8n-style)
- Workflows are node graphs with 22 node types: triggers (manual, schedule, new
  leads, reply received), find, load contacts, enrich a CSV or list, company lookup,
  verify, filter (if), split by tier, skip contacted, limit, write email, wait, send,
  add to list, enroll in sequence, set stage, create task, tag, export and notify.
- A new dashboard editor: pan and zoom canvas, searchable node palette, drag to
  connect, typed settings for every node, undo and redo, keyboard shortcuts, live run
  view with item counts on each node, run history with sample items, and a read-only
  step list on phones.
- The executor: safe test runs that never send, export or change the workspace;
  per-node results; stop or continue on errors; Wait steps that park leads in the
  database and resume on the next cycle (anyone who replies meanwhile is dropped);
  every run in `openleads runs`.
- `openleads workflow list|show|run [--live]|export|import|templates|new --from|
  activate|pause|runs|rm`, with 7 templates. New workflows and imports arrive paused.
- Existing recipes appear as equivalent graphs and keep running unchanged.
- MCP tools `list_workflows` and `run_workflow` (a test run by default), and
  `/api/workflows/*` endpoints.

### Writing emails
- Every draft is written from a research brief of what OpenLeads already knows:
  company, tech stack, hiring, YC and GitHub signals, the person's role, and your
  pitch, offer and proof. No invented facts; copy is stable per lead and varied
  across leads.
- Five angles (mutual signal, compliment, curiosity, pain, short ask), four tones,
  A/B variants, and casual or plain subject lines. Shared inboxes get a "who should I
  talk to" email; follow-ups stay in the thread without repeating the first one.
- Optional LLM through OpenRouter or any OpenAI-compatible endpoint (Ollama works):
  drafts are facts-checked against the brief and fall back to the built-in writer on
  a timeout, an error or an invented fact.
- A 0-100 quality score with reasons on every draft and preview: spam words, length,
  reading level, personalization, links, unfilled variables, fake familiarity. On the
  demo workspace the built-in writer's average went from 81 to 97.
- Compose shows the brief beside each draft with one-click rewrites (shorter, warmer,
  more direct, more casual); Templates and the sequence editor get Generate and
  Improve.
- `openleads write` gains `--angle`, `--variants`, `--tone`, `--step`, `--llm/--no-llm`
  and `--explain`; new MCP tool `draft_email`; new settings for your offer, proof,
  tone, example emails and the AI endpoint.
- Fixed: sequence and assistant pitches were ignored by drafts, AI-written follow-ups
  re-sent the intro, and templates greeted companies by their first word.

### Website
- The landing page plays out a search (sources lighting up, addresses resolving to
  their evidence), shows a live workflow graph, and fills in the benchmark as you
  scroll. Everything is readable without JavaScript and still under reduced motion.

## [5.1.1] - 2026-10-30

### Fixed
- Restore the `mcp-name` line in the README that the MCP Registry uses to verify
  the PyPI package, so 5.1 can be listed there. A test now keeps it in place.

## [5.1.0] - 2026-10-29

**Consistent results, a calmer workspace.** The nightly benchmark showed the same
local search returning 10 leads one night and 4 or 0 the next. 5.1 finds out why
and fixes it: requests that fail transiently are retried, the time budget is a real
deadline that keeps finished work, common cities never depend on a geocoder being
up, and a failed DNS lookup no longer reads as "this domain has no mail server".
Every search now explains itself. The dashboard and the website are redesigned to
be quieter and easier to read.

### Engine: consistency
- **Retries.** HTTP 429/502/503/504, timeouts and dropped connections are retried
  with a short, deterministic backoff that honors `Retry-After`
  (`OPENLEADS_HTTP_RETRIES`, default 2). Other errors fail fast. POSTs are never
  replayed.
- **The time budget is a deadline.** Every network call is clamped to the time
  left, sources are pulled lazily, and when the budget runs out the search keeps
  what already finished (in order) and returns, about a second later at most.
  Before, the first batch could run far past the budget and then be thrown away.
  Near the end of the budget, people discovery steps aside so companies still come
  back with their published addresses.
- **Geocoding without a single point of failure.** About 200 metros ship with the
  package (`Austin, TX`, `NYC`, `London, UK`, …), so common places resolve
  offline; others go to Nominatim with retries and a 90-day cache. Huge metro
  areas are clamped so OpenStreetMap queries don't time out.
- **OpenStreetMap.** Leaner Overpass queries, three public mirrors
  (`OPENLEADS_OVERPASS_URLS`), a circuit breaker that skips a host after it fails
  twice, and a different hint for "busy" than for "can't reach it". Overpass gets
  at most part of the time budget (one slow mirror at most half of that), so on a
  night when every mirror is down the Nominatim fallback still runs.
- **Nothing bad gets cached.** Error responses, Overpass timeouts and bot-challenge
  pages are never stored. If the network fails, recent cached data (up to 7 days)
  is used and the report says so.
- **A DNS error is not "no MX".** A failed lookup used to mark every address at that
  domain as undeliverable for a week. It is now *risky* ("couldn't check the mail
  server") and isn't cached; only a real NXDOMAIN or missing MX is.
- **Same input, same output.** People at the same company resolve in order, so the
  email pattern learned from one is used for the next; with `--no-cache` each URL is
  still fetched once per run; Y Combinator results are shuffled with a seed instead
  of at random.
- One source failing no longer stops the others. Lead fields are consistent
  across sources (city, vertical, team size), people found on team pages no longer
  inherit the company's label as a title, and a second contact address at the same
  company is no longer dropped as a duplicate.
- One identifying User-Agent with the version for public APIs (`OPENLEADS_CONTACT`
  adds an email, as Nominatim's policy asks).

### Engine: easier to use
- **Every search explains itself.** A per-source report says which sources ran, how
  many records each found, what failed or fell back, why the search stopped, and
  what to try next. `openleads find --explain` prints the plan and the report,
  `--report FILE` saves it as JSON, and a short result always prints it.
- **Python API.** `openleads.find("dentists in Austin")` returns a list of leads
  that carries `.report` and `.write("leads.csv")`, plus `openleads.find_email()`
  and `openleads.verify()`. See [docs/python-api.md](./docs/python-api.md).
- **One query builder** for the CLI, dashboard, MCP, chat, watchers and the
  benchmark, with clear errors ("unknown source 'locl', did you mean 'local'?").
  Chat no longer loses the words of your search.
- **CLI.** `openleads --help` groups commands by what they're for. With
  `--format json|jsonl|csv` only the results go to stdout, so pipes stay clean;
  `-q/--quiet` silences progress. Also `company --format json`, `verify --json`,
  `bench --repeat N` and `doctor --sources` (checks each source is reachable).
- **MCP.** `find_leads` keeps to a 45-second budget by default, takes `location`,
  `source`, `seniority` and `department`, and returns the report and a hint when it
  comes back short.
- Exports gain a "Contact Type" column (person or company) at the end.

### Dashboard
- **Redesigned to be quieter.** Ink on paper with one accent for focus and
  selection, color only where it means something (deliverable, risky, bounced,
  overdue), no card shadows, no colored avatars, no all-caps labels, shorter page
  copy, and a Home page that leads with what's due today.
- **The evidence mark.** Every email carries one small mark: its shape says how we
  know the address (found, pattern, guessed) and its color says whether it will
  deliver.
- Ships its own typeface, Atkinson Hyperlegible, drawn so characters like `l`, `I`
  and `1` can't be confused (it matters when you read email addresses). Still no
  external requests from the page.
- Find people shows what each source did when a search comes back short.
- Duplicate a workflow into an unsaved copy from the canvas toolbar (#23, thanks
  @harrisonoconnorhover).

### Sources and exports
- `huggingface` source: authors of public Hugging Face models and datasets, with
  their personal site's domain for the email search. Searches for ML builders
  ("ML engineers", "hugging face model authors") include it automatically (#24,
  thanks @xmejl).
- Optional `hubspot` export sink: create or update contacts by email with a
  private app token (`hubspot_token` / `HUBSPOT_TOKEN`), from the CLI, recipes,
  watchers and workflows (#22, thanks @harrisonoconnorhover).
- New benchmark case: plumbers in Denver (#28, thanks @Shalinipks).

### Website and docs
- A new landing page and docs site in the same design, with no third-party fonts,
  icons or scripts. The benchmark section shows every search's results, empty
  nights included.
- Windows PowerShell quickstart (#27, thanks @xmejl), a Python API guide, and
  updated finding, MCP and dashboard guides.

### Fixed
- Windows `schedule on`, `schedule off` and `schedule status` replace undecodable
  Task Scheduler output instead of failing with a UnicodeDecodeError (#26, thanks
  @xmejl).

### Release
- npm publishes with Trusted Publishing (OIDC) when configured, and re-running a
  release skips versions that are already published.
- The live benchmark can run on demand without committing its scoreboard.

## [5.0.0] - 2026-10-15

**From a lead finder to a lead workspace.** 4.x found people and their emails and
could send to them. 5.0 adds the rest of what a sales team does in Apollo — a
people and company database with filters, lists, ICP scoring, multi-step
sequences, a task queue and a deal pipeline — on the same local SQLite file, in a
redesigned dashboard, the terminal and your AI assistant. Still $0, no API keys,
nothing leaves your machine. Existing databases upgrade themselves on first open.

### Added: the workspace
- **People and companies.** Structured contact fields (seniority, department,
  phone, LinkedIn, location, owner, stage, fit score), accounts for every company
  domain, Apollo-style search with facet counts, bulk actions on a selection or
  every matching row, saved searches, tags, notes, and a timeline per record.
- **Stages** for contacts, accounts and deals that move on their own (sent →
  Approaching, reply → Replied, bounce → Bad data, unsubscribe → Do not contact)
  and never drag a contact backwards.
- **Lists** of people or companies, **CSV import** that maps Apollo, HubSpot,
  Salesforce and LinkedIn exports automatically (updating without blanking), and
  **duplicate** detection and merge.
- **ICP fit scoring**: a 0–100 score and A–D grade from points you set, with the
  reasons per contact and a what-if preview before saving.
- **Sequences**: multi-step, multi-channel cadences (automatic email, manual
  email, call, LinkedIn, action item) with delays, A/B variants, same-thread
  follow-ups, AI-written steps, per-sequence settings and a 5-step starter.
  Manual steps become tasks and hold the contact until done; replies, bounces and
  unsubscribes take people out. Runs on the existing scheduler heartbeat, inside
  the warmup cap, business hours and suppression list; dry runs work while paused.
  Sequences can be cloned.
- **Templates** with `{{variables}}`, `{{var|fallback}}` and `{Hi|Hey}` spintax,
  blank-variable warnings and seven starters.
- **Tasks** (calls, emails, LinkedIn, to-dos) with natural due dates, and a
  **reply task** created automatically when someone replies.
- **Deals**: a pipeline with stage probabilities, weighted forecast and win rate;
  winning a deal makes the contact and company customers.
- **Activity** feed, **data health** checks, home **KPIs**, "best leads to
  contact" recommendations, and reply rates by persona.
- **Company intelligence**: seniority and department from titles, headcount
  bands, phone normalization, social profiles, 100+ technology signatures, and
  company profiles read from a homepage (`openleads company acme.com`).
- **Exports** in Apollo and HubSpot import formats (`-f apollo`, `-f hubspot`).
- **Backups**: `openleads backup` and Settings → Data & backup take a consistent
  snapshot while everything keeps running.

### Added: the dashboard, redesigned
- A new shell and design system (light and dark, phone-width layouts) with
  pages for Home, Find people, People, Companies, Lists, Sequences, Tasks,
  Templates, Deals, Analytics, Activity, Import & enrich, Data health, and
  Settings tabs for ICP scoring and Data & backup. Plain ES modules, no build.
- Record drawers with deep links (`#/people/jane@acme.com`, `#/deals/7`, …),
  filters in the URL, a drag-and-drop deal board, a one-at-a-time task queue,
  a sequence step editor with live preview, a CSV import wizard, a ⌘K command
  palette, and keyboard shortcuts (G-then-letter navigation, J/K/X in People).
- `openleads demo` opens the dashboard on an invented `.example` workspace.

### Added: terminal and AI
- Workspace commands: `people`, `companies`, `lists` (incl. `export`), `seq`,
  `tasks`, `deals`, `import`, `dedupe`, `stats`, `backup`, `demo`. Listings take
  `--json`. `find` gains `--seniority`, `--department` and `--no-company`.
- Chat: `/save` results into a list, plus `/people`, `/tasks`, `/deals`, `/stats`.
- MCP: 18 workspace tools to read contacts, companies, tasks, the pipeline and
  sequences, and to save contacts, set stages, tag, note, create tasks and deals
  and enroll people — none of them send email. `find_leads` can save to a list.
  Every tool carries read-only / open-world annotations.

### Security
- The dashboard refuses requests whose `Host` isn't loopback (DNS rebinding),
  cross-site requests and foreign `Origin`s (including `null`), non-JSON writes
  (415) and oversized bodies (413), and can't be framed.
  `OPENLEADS_ALLOWED_HOSTS` allows a reverse proxy's name.

### Changed
- The database runs in WAL mode with a busy timeout and versioned migrations
  (`PRAGMA user_version`), so the dashboard, scheduler and CLI share it safely.
- Hand edits in the dashboard survive later searches that find the same person.
- Docs: new guides for the workspace, sequences and moving from Apollo; rewritten
  dashboard, MCP, quickstart and architecture pages; a new README.
- CI syntax-checks every dashboard module and smoke-tests the workspace.

### Fixed
- IMAP connections crashed on Python 3.8.
- The LLM query parser dropped the original query text.

## [4.6.1] - 2026-10-13

### Added
- `server.json` for the official MCP Registry, plus the `mcp-name` ownership
  marker in the README, so OpenLeads can be listed as
  `io.github.Samyrrrrrr990/openleads`. `glama.json` names the maintainer for Glama.

## [4.6.0] - 2026-10-13

### Added
- **Workflows in the dashboard.** Recipes now open as an n8n-style node canvas:
  Trigger, Find leads, Verify (branching into safe and risky), Write, Send,
  Review, and Export. Click a node to edit it, then **Test run** to watch the
  nodes light up from the live event stream. Test runs never send. A workflow is
  saved as an ordinary recipe, so the CLI and the scheduler run it unchanged.
- `/api/recipes` now returns a readable `when` for each recipe, and saving a
  recipe with a schedule the parser can't read is refused with a clear error.

### Changed: site and docs
- New landing page sections: an animated workflow canvas driven by the nightly
  benchmark, the workspace (dashboard, CRM, sequences, analytics, MCP), pricing,
  and an FAQ. Fixed sections that stayed blank until a late scroll trigger fired.
- One GitHub star button with a live count on every page, including the docs.
- Redesigned docs: sidebar with icons, Cmd+K search across every section, copy
  buttons on code blocks, callouts, reading time, and a new docs home. Wrapped
  list items no longer split into separate paragraphs.
- A real PNG social preview (`site/og.png`).

## [4.5.0] - 2026-10-07

**Make it work, prove it works, and make it clear who can use it.** Running real
searches against v4.0 showed page headings coming back as people ("Refund
Policy", "HSBC North America"), "dentists in Austin" returning chiropractors and
transport companies, researcher searches returning nothing, and some searches
running for minutes without output. All 302 unit tests passed the whole time,
because they mock the network. v4.5 fixes those failures, adds a live benchmark
so they can't come back unnoticed, adds real timed runs and an MCP server, and
relicenses the project as open source.

### Changed: license
- **OpenLeads is now AGPL-3.0-or-later**, an OSI-approved open-source license,
  with a commercial license for closed-source embedding. Running it, including at
  a company, is free. See [COMMERCIAL-LICENSE.md](./COMMERCIAL-LICENSE.md). The
  sole copyright holder is Samyar Shafiee; old entity names are gone. Releases up
  to 4.0.1 stay PolyForm Noncommercial.

### Fixed: lead quality
- **No more headings as people.** Names scraped from page text must start with
  a known given name (public-domain SSA list plus an international supplement).
  Org names with acronyms and heading words are rejected. Role words in titles
  match whole words only, and sentences, bylines and dates aren't titles.
- **Names in any script.** "Jan Jakubův" and "Łukasz Kowalski" pass the name
  check, and addresses transliterate (`jan.jakubuv@`, not `jan.jakubv@`).
- **Honorifics and post-nominals are stripped** before building addresses, so
  you get `paulo.mazini@`, not `dr.mazini@` or `david.kc@`.
- **Local categories route correctly.** The intent parser stripped "dentists"
  from the query, so the local search fell back to "any business". The original
  text is now used to pick OSM tags. Health searches with a place go to local
  clinics (which have websites); NPI is used only without a place.
- **Overpass outages.** The main Overpass server often returns 504. Local search
  now tries a mirror, then falls back to Nominatim's POI search.
- **Researcher search works.** OpenAlex author search matched names, not topics,
  and institution lookups hit the website (HTTP 403). Topics now search recent,
  well-cited papers and take their authors, with institution domains from one
  batched API call.
- **`emails at <domain>`** also returns named people from the team pages, with
  addresses built from the pattern the published ones reveal.
- Shared hosts (fosstodon.org, *.vercel.app, …) are no longer treated as a
  person's own domain.

### Added
- **Honest evidence on every lead:** `found` (published or server-confirmed),
  `pattern` (built from a pattern seen at that domain), `guessed`, or `none`.
  It's shown in the CLI, the summary line, the new `Email Evidence` CSV column
  and JSON `evidence` field.
- **Time budget:** `--budget SECONDS` (default 90). A search stops and returns
  what it has instead of running silently. Companies are expanded into people in
  parallel, so local searches run about 3x faster.
- **`openleads bench`:** runs a fixed set of real queries against live sources and
  scores fill rate, evidence rate, junk names and speed. A nightly workflow
  publishes the scoreboard to [BENCHMARK.md](./BENCHMARK.md).
- **Timed runs** ([docs](./docs/timed-runs.md)):
  - recipes and watchers take `--every "weekdays 9am"`, `"every 2h"`,
    `"mon,thu 14:00"` or cron
  - `openleads schedule on` installs one heartbeat agent that runs whatever is due
    (launchd, cron, and now **Windows Task Scheduler**)
  - `openleads runs` shows run history
  - a failed run triggers a desktop notification and an optional `notify_webhook` POST
- **MCP server:** `openleads mcp` exposes `find_leads`, `find_email`,
  `verify_email` and `list_sources` to Claude Desktop, Claude Code, Cursor and
  other MCP clients. Stdlib only. ([docs](./docs/mcp.md))
- **GitHub Action:** `uses: Samyrrrrrr990/openleads@v4.5.0` finds leads on a
  schedule in CI and outputs the file. ([example](./examples/github-action/weekly-leads.yml))

### Fixed: automation and packaging
- **Scheduled runs failed when Python lived under a path with spaces.** The
  launchd agent split its command on spaces. Commands are now argument lists,
  quoted for cron and Task Scheduler.
- **Sends now respect the business-hours window** (weekdays, 08–11 and 13–16).
  The docs always said so, but nothing enforced it. Sending recipes and
  follow-ups wait for the window; find/export-only recipes run on time. The chat
  assistant's "send … at 9am" installs the heartbeat agent rather than replacing
  it with a single daily one.
- One failing recipe no longer aborts the rest of the scheduled cycle, and
  dry-run cycles no longer mark recipes as already run.
- **npm:** the wrapper installs the matching OpenLeads version into a private
  virtualenv. `pip install --user` failed on Homebrew and Debian/Ubuntu Pythons
  (PEP 668). The package now includes LICENSE and is published with provenance.
- **Windows:** the CLI crashed with `UnicodeEncodeError` when its output was piped
  (cp1252). Output is now UTF-8.
- The release workflow fails if the tag, pyproject, package and npm versions
  disagree.
- CI adds an MCP handshake check, plus macOS and Windows smoke tests.

## [4.0.1] - 2026-06-12

### Fixed
- **Python 3.8 compatibility.** `recipes.get()` used the dict-union operator (`|`),
  which is 3.9+, raising `TypeError` on Python 3.8 (the project's minimum). Replaced
  with a 3.8-safe merge. No behavior change on 3.9+.

## [4.0.0] - 2026-06-12

**The lead generation is finally great — one box, every source, real people.** Through
v3.5 only one source (YC) reliably produced contactable people; you had to guess which
source to use, and most were narrow or domain-less. v4 rebuilds discovery around a
**federated waterfall engine** that works the way Apollo/Clay actually work — fan out
across the public sources that fit your query, find the people behind each company,
verify their email, dedupe, and rank — except free, keyless, and entirely on your
machine. It also turns the existing automation primitives into a cohesive, set-and-forget
workflow.

> Type `marketing agencies in Miami` and get real businesses, their decision-makers, and
> verified emails. No source picking. No keys. $0.

### Added — make lead-gen actually work
- **Federated search (the new default).** Leave the source on `auto` and one query fans
  out across the sources that fit its shape (a place + a category → local businesses;
  founders → YC + HN; an industry → companies; developers → GitHub), then merges and
  de-duplicates by `(domain, person)`. You stop guessing sources; you just describe who
  you want. (`openleads/federation.py`)
- **Local-business source (`local`) via OpenStreetMap/Overpass.** The capability paid
  tools charge the most for — agencies, clinics, law/accounting firms, gyms, salons,
  restaurants, shops — by **category + city**, globally, keyless. Businesses with a
  website or `contact:email` flow straight into the waterfall.
- **Team-page people discovery.** A bare company domain is expanded into real
  decision-makers by reading its `/team`, `/about`, `/leadership` pages (JSON-LD +
  name/title heuristics), so "companies in X" becomes "the people to email at companies
  in X". (`openleads/discover/people.py`)
- **Companies source (`companies`) via Wikidata.** Companies by industry + country with
  real official-website domains, via SPARQL. Keyless.
- **Public-companies source (`edgar`) via SEC EDGAR.** US public companies by keyword;
  the domain is confirmed by the waterfall.
- **List enrichment (`enrich`) — bring your own list.** Paste or pass a CSV of
  names/companies/domains/emails and get verified, tiered emails back (Clay-style),
  reusing the whole engine. `openleads enrich list.csv`.

### Added — seamless automation
- **Recipes.** Save an ICP + message + schedule + export as a named recipe that runs
  itself (find → write → send → export). `openleads recipe add growth "agencies in
  Miami" --at 09:00 --send`.
- **Watchers.** Standing alerts that deliver only *newly*-matching leads on each run.
- **Export sinks.** `csv` · `json` · `ndjson` · `sheets` · `webhook` · `notion` ·
  `airtable` (the last two light up when their token is set; everything else is keyless).
  `openleads export webhook --target https://…`.
- **Reply-aware daily drip.** The on-device scheduler now syncs your inbox first
  (replies/bounces self-stop sequences), runs due recipes, fires watchers, then sends
  follow-ups — in that order.

### Added — interfaces
- **Dashboard v4.** New tabs: **Enrich** (paste a list), **Automations** (recipes +
  watchers), and **Analytics** (funnel + by-source/tier breakdowns). The Find tab is now
  federated and local-first, with example chips.
- **CLI.** New verbs `enrich`, `export`, `recipe`, `watch`, and an `init` onboarding
  wizard; `--no-people` to skip team-page expansion. All prior verbs unchanged.

### Changed
- **Intent no longer hard-pins a single vertical source** — the federation planner routes
  across sources from the query's shape (a typed domain still pins `domains`; an explicit
  `-s` still overrides). The chat's "only verified" refinement now filters the deliverable
  `safe` tier (it previously filtered a rarely-set confidence label).
- Outbound requests to OpenStreetMap/Overpass/Nominatim/Wikidata send an identifying
  User-Agent (Overpass rejects browser-like UAs).

### Notes
- Still **zero hard dependencies**, **keyless by default**, **local-first**. No API key
  is required for any source; tokens only raise limits or enable optional export sinks.
- Backward compatible: the CSV schema is unchanged, every prior CLI verb still works, and
  the 247 prior tests stay green (340+ total with the new suites).

## [3.5.0] - 2026-06-12

**The leads actually work now — and the machine sends them for you.** v3.1 made the
engine honest; v3.5 makes it *good*. On a normal network (outbound port 25 blocked,
as it is almost everywhere) a `verified_only` YC search used to take ~26 s to yield a
single lead and otherwise returned a wall of identical score-40 guesses. It now
returns a batch of real, clearly-rated leads in a fraction of the time, plus
end-to-end automation to send them at the right time and have them show up in your
Sent folder.

### Added
- **Ground-truth email harvesting is on by default.** The single biggest accuracy
  lever — scraping a company's own published addresses (homepage, `/contact`,
  `/about`, `/team`, `security.txt`) — used to be gated behind `--deep`. It now runs
  for every corporate-domain lead, in parallel with a short timeout. This is the free
  analogue of Hunter's domain search: one real on-domain address teaches the
  company's email pattern, promoting every other person there to an evidence-backed
  `safe`.
- **New source: `domains` — Hunter-style company search.** `openleads find "emails at
  stripe.com"` (or `-s domains "acme.com, foo.com"`) returns the real, published
  addresses for any domain you name. Bare domains in chat are auto-detected and
  routed here.
- **Calibrated confidence (Hunter/Apollo-style %).** Every lead now carries a
  `Confidence %` (a 0–100 deliverability likelihood), surfaced in the CLI, chat table,
  and CSV/JSON. A common pattern on a professionally-hosted, authenticated domain
  shows as ~62% instead of being buried at score 40.
- **Emails show up in your Sent folder.** After a real SMTP send, OpenLeads APPENDs
  the message to your mailbox's IMAP Sent folder (discovered via the `\Sent`
  special-use flag with fallbacks). New `save_to_sent` setting (`auto`/`always`/
  `never`); `auto` skips Gmail/Workspace, which already journal SMTP sends.
- **On-device send-time automation.** New `openleads schedule --at 09:00` installs a
  real launchd agent (macOS) or crontab line (Linux) that runs a daily drip. A pure
  send-time planner places each message in the recipient's local business-hour window
  (weekdays, per-day cap, human gaps + jitter) with offline timezone inference, so
  mail lands in *their* morning. `openleads drip` runs one cycle on demand.
- **Free natural-language campaign assistant.** `openleads assistant "send 50 emails
  to fintech founders for my SaaS at 9am"` — or just type it in chat — parses the
  audience, count, pitch, and send time, finds + drafts the emails, and schedules the
  send, previewing everything first. Works at $0 with a rule-based interpreter; a free
  OpenRouter model handles messier phrasing when a key is set.

### Changed
- **Port 25 is probed once, not per lead.** A blocked outbound port 25 (the norm) used
  to cost a full connect-timeout on two dead hosts for *every* lead — the reason
  verified searches crawled. The engine now checks once per process and skips live
  SMTP entirely when it's blocked, leaning on the free, port-25-independent signals.
- **Claude-Code-inspired CLI.** A branded rounded welcome/header box, a status strip
  (brain · mailbox · port 25), a two-column slash-command palette, and a confidence-%
  column — all in the existing red-accent palette, with the stdlib fallback intact.
- **YC founder pages are fetched concurrently** in bounded chunks (was sequential with
  a 30 s timeout each), and **HN company names are cleaned** so a hiring post's
  sentence no longer ends up as the organization name.
- **Campaigns reach further, honestly.** A campaign drafts `safe` leads plus
  high-confidence (≥55%) `risky` ones, so port-25-blocked networks still produce a
  sendable batch; catch-all guesses are capped below that threshold.

## [3.1.0] - 2026-06-11

**Better leads, and they actually show up.** v3.0 shipped the engine; v3.1 fixes
the thing that matters most — lead *quality and speed*. Previously only the YC
source reliably produced emailable leads, the others quietly returned nothing, and
a search could grind for minutes before coming up empty.

### Added
- **New source: `hn` — Hacker News "Who is hiring?"** The monthly thread is a
  goldmine of companies hiring *right now*, posted as `Company | Role | …` with a
  link and, very often, a **direct apply email**. Those emails are ground truth →
  promoted to `safe` for free; the links give a real company domain. Keyless via
  the Algolia API, one batch call, sub-second. This is the new flagship for
  current, contactable B2B/tech leads.

### Changed
- **GitHub source rebuilt for quality.** It now filters hard for *real, contactable
  developers* — a person-looking name plus a usable domain (public profile email →
  ground truth, or a real personal/company site; social and blog-platform hosts are
  rejected). Profiles are fetched concurrently (no more one-by-one + sleeps). Far
  fewer junk/topic/org accounts, far higher hit rate.
- **Engine is concurrent, fast-failing, and honest.** Email resolution runs in
  parallel windows (a batch of MX/SMTP probes overlaps instead of blocking one at a
  time), the scan **bails early** when a source can't satisfy the query (with a
  clear message instead of a multi-minute silent wait), and underlying HTTP
  failures are **surfaced** (e.g. "github returned HTTP 403 — set GITHUB_TOKEN")
  instead of vanishing. Default HTTP timeout dropped 60s → 15s.
- **Ground-truth resolution works for company-only leads.** A source-provided real
  address (HN apply email, GitHub public email) now short-circuits to `safe` even
  when there's no person name to permute — and a *published* role address
  (`jobs@`, `careers@`) stays `safe` (it's the intended contact mailbox).
- **OpenAlex** filters out concept/topic "authors" and only emits researchers with
  an institution domain. **NPI/ProductHunt** no longer cause hangs (the engine
  fast-marks domain-less records).
- **Cache/DB are thread-safe** (shared safely across the new resolver threads).

### CLI redesign
- A proper **ASCII-art `OpenLeads` banner**, ANSI color, tier-colored results with
  score meters, a proportional summary bar, and a clean `sources` listing. Color
  auto-disables off-TTY / under `NO_COLOR`; force it with `FORCE_COLOR=1`.

## [3.0.0] - 2026-06-11

**The ultimate update.** v2 found and verified leads. v3 becomes the complete,
free, local cold-outreach machine: **find → verify → write → send**, in four
clicks, with a deliverability engine that beats Hunter & Apollo's free tier — for
**$0**, with a **zero-dependency core**, and **nothing leaving your machine**.

### Added
- **Multi-signal deliverability engine** (`openleads/emails/`). Seven independent,
  mostly port-25-free signals — MX consensus (two DoH resolvers), SPF/DMARC +
  provider class, disposable/role/free filtering, **Gravatar existence**,
  **ground-truth harvesting** (real emails from GitHub commits, `mailto:` and
  `security.txt`), **learned per-domain patterns**, and a greylist-aware SMTP
  `RCPT` probe with **catch-all double-probe**. Pure-function scoring maps signals
  to a 0–100 score and an honest **tier** — `safe` / `risky` / `bad` — with a
  human-readable `reasons[]` list. This fixes v2's silent-bounce failure when
  port 25 is blocked.
- **Sending engine** (`openleads/outreach/`): personalized, spam-linted,
  plain-text-first drafts (free LLM or template); SMTP **provider presets**
  (Gmail/Workspace, Outlook/M365, Zoho, custom) with app passwords; a **sender
  preflight** that grades your SPF/DKIM/DMARC; throttled, **warmup-capped**,
  **suppression-aware** sending with `List-Unsubscribe` headers and **no tracking
  pixels**; multi-step **follow-up sequences** that stop on reply/bounce; optional
  IMAP read-back.
- **The pipeline** (`openleads run "<query>"`): find → verify → write → send in one
  command (dry-run by default; `--live` to send). The CLI form of the four clicks.
- **Local CRM + state** (`openleads/db.py`): every lead, touch, and status in a
  local SQLite file; cross-run **dedupe** and **do-not-contact**; learned patterns
  that compound across runs. `openleads crm` to view/export.
- **In-app configuration** (`openleads config`, `openleads/settings.py`): set keys,
  mailbox, sender identity, and sending policy without editing dotfiles. Secrets
  stored `chmod 600`; env > store > default precedence. **`openleads doctor`** is a
  one-command health check for finding *and* sending (incl. port-25 reachability and
  your sending domain's SPF/DKIM/DMARC).
- **Local-first web dashboard** (`openleads web`): a stdlib `ThreadingHTTPServer`
  bound to localhost serving a hand-built single-page app — **no Node, no build, no
  cloud**. Find/Leads/Compose/Send/CRM/Settings/Doctor, with the four-click path
  front and centre and **live-streaming** results. Black-and-white, hints of red;
  reduced-motion aware; nothing leaves your machine.
- **Marketing site** (`site/`) + GitHub Pages deploy, and a release workflow that
  publishes to **PyPI** and **npm** on tag.
- New in-depth guides: [`docs/deliverability.md`](./docs/deliverability.md),
  [`docs/sending.md`](./docs/sending.md), [`docs/web.md`](./docs/web.md),
  [`docs/quickstart.md`](./docs/quickstart.md).

### Changed
- CLI gains `run`, `write`, `send`, `inbox`, `crm`, `config`, `doctor`, and `web`
  verbs; the chat REPL can now write and send too. Bumped to **3.0.0**.
- CSV schema gains an `Email Tier` column (appended — v1/v2 consumers keep working).

### Backward compatibility
- All v2 import paths and the CSV schema are preserved. The full v2 test suite stays
  green; new modules add coverage (network mocked / pure functions).

## [2.0.0] - 2026-06-09

A ground-up reshape: OpenLeads goes from a single YC script to a pip-installable,
extensible **"Apollo for everyone"** with an interactive chat CLI.

### Added
- **Installable package + `openleads` CLI** with subcommands: `find`, `sources`,
  `verify`, `cache`, `chat`, `campaign`. Available via `pip install openleads` and
  `npx openleads` (thin Node wrapper in `npm/`).
- **Interactive chat REPL** (`openleads chat`, or just `openleads`) — a
  Claude-Code-style front door. Plain-English requests, conversational refinement
  ("only verified", "export to x.ndjson"), slash commands, and live result tables.
  Pretty TUI via the `[chat]` extra (`rich` + `prompt_toolkit`), with a graceful
  stdlib fallback.
- **Natural-language intent parser** (`intent.py`) — rule-based and **keyless** by
  default; optionally upgraded by a free LLM when `OPENROUTER_API_KEY` is set.
- **Pluggable source registry.** Sources auto-discover from the package **and** from
  `~/.openleads/sources/*.py` — add a whole vertical by dropping in one file.
- **New keyless sources:** `github` (developers/orgs), `npi` (U.S. doctors &
  healthcare providers), `openalex` (researchers/academics), `producthunt`
  (trending products). `yc` (founders) ported from v1.
- **Confidence scoring (0–100)** with explainable `signals`, built on
  **multi-resolver MX cross-checks** (Google + Cloudflare) plus role-account and
  disposable-domain penalties.
- **SQLite caching layer** (`~/.openleads/cache.db`) for MX (7d), SMTP results
  (14d), and source datasets (1d). `--no-cache`, `openleads cache info|clear`.
- **`--format csv|json|ndjson`** output (`--out -` for stdout). JSON/NDJSON include
  the score and signals.
- New docs: [`docs/sources.md`](./docs/sources.md) (write a source plugin); updated
  architecture, how-it-works, and responsible-use (sensitive-vertical ethics).

### Changed
- Engine, email logic, and people/company discovery moved into the `openleads`
  package (`emails/`, `sources/`, `engine.py`, …).
- Cold-email companion generalized and moved to `openleads.campaign` (configurable
  via env; no longer hardcoded to one campaign). Behind the `[campaign]` extra.
- CSV schema extended with `Email Score`, `Source`, `Vertical` (appended, so it
  stays backward-compatible with v1 consumers).

### Backward compatibility
- `lead_engine.py` and `automation.py` remain as thin shims that forward to the
  new package and re-export the v1 public helpers, so existing scripts keep working
  (with a one-line deprecation note).

## [0.1.0] - 2026-06-08

### Added
- **Lead engine** (`lead_engine.py`): a free, keyless, four-stage pipeline.
  - Company discovery via the `yc-oss` public API (~6,000 YC startups).
  - People discovery by extracting founders from public YC company pages.
  - Email engine: DNS-over-HTTPS MX lookup, name permutations, and live SMTP
    `RCPT` verification with catch-all detection.
  - CSV output with a per-lead confidence label (`verified` / `catch_all_guess` /
    `pattern_guess`).
  - CLI flags: `--count`, `--industry`, `--max-companies`, `--verified-only`,
    `--no-write`, `--out`.
- **Cold-email companion** (`automation.py`): LLM-drafted, personalized outreach with
  clean formatting, placeholder guards, Unicode normalization, SMTP sending, and
  IMAP "save to Sent".
- Full project scaffolding: docs, tests, CI, issue/PR templates, license.

[3.1.0]: https://github.com/Samyrrrrrr990/openleads/releases/tag/v3.1.0
[3.0.0]: https://github.com/Samyrrrrrr990/openleads/releases/tag/v3.0.0
[2.0.0]: https://github.com/Samyrrrrrr990/openleads/releases/tag/v2.0.0
[0.1.0]: https://github.com/Samyrrrrrr990/openleads/releases/tag/v0.1.0
