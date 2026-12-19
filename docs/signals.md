# Signals

A list tells you who exists. A signal tells you who just changed: a company that
switched tools, started hiring, set up a new site, published a repo or launched on
Hacker News, or a business that just opened. Vendors sell that as "intent data"
and don't show how it's made. OpenLeads builds it from public records, and every
signal carries the page or record it came from, so you can check it before you act.

```sh
openleads signals                              # recent signals, newest first
openleads signals stack                        # re-check your companies' websites
openleads signals hiring                       # new postings on their job boards
openleads signals new-sites                    # new names on their own domains
openleads signals repos                        # new public repos on their GitHub
openleads signals news                         # their launches and front-page stories on HN
openleads signals customers                    # customers newly named by sites you watch
openleads signals digest --send                # post what's new to Slack or Discord
openleads signals openings "gyms in Austin"    # places new on the map this week
```

## Stack changes

`openleads signals stack` fetches the homepage of every company in your workspace
and detects the tools on it (chat widgets, analytics, payments, CRMs, site builders
and so on). It compares them with what the workspace held last time:

```text
Checked 42 websites: 2 changed.
  Acme                         Added Crisp, removed Intercom
  Beta Dental                  Added Stripe
```

- The first check of a company only records what's there.
- A homepage that doesn't answer, or shows no tools at all (a bot wall, a maintenance
  page), is never read as "removed everything".
- A tool loaded only on some pages, or through a tag manager, can come and go. The
  evidence link is the page that was checked, so look before you act.

Each change also lands on the company's timeline. If you use scheduled runs
(`openleads schedule`), the check happens once a week on its own; turn that off with
`openleads config set signals_stack false`.

## Hiring

A company that starts hiring, and especially one hiring salespeople, is the classic
buying signal. `openleads signals hiring` looks at the public job board of every
company in your workspace and compares its postings with last time:

```text
Checked 42 companies: 18 have a public job board, 1 posted in Hacker News' Who is hiring, 3 new signals.
  Acme                         Hiring for sales: Account Executive, SDR and 1 more
    https://jobs.ashbyhq.com/acme/0c7c2e26-...
  Beta                         Started hiring: Founding Engineer
```

- The board is found from links on the company's own site: the homepage, then its
  careers page. Greenhouse, Lever, Ashby and Workable are read through the same public
  postings API the careers page uses. A board is never guessed from the company's
  name, since a guess can land on a different company with the same name. A company
  that runs its own jobs pages, or loads its board with JavaScript only, shows as
  having no public board.
- The first look only records what's there. After that, postings that weren't there
  last time become one signal per company, sales roles first, linked to the posting.
  A company with no open roles that posts one shows as "Started hiring".
- It also reads this month's Hacker News "Who is hiring?" thread, once per check. A
  post whose own link (or apply address) is a workspace company's site, or a
  subdomain of it, becomes a signal linked to the post: "Hiring: Technical CSMs, SRE
  and 4 more (Hacker News)". That catches companies that don't link a board, like
  PostHog. A post that only shares a company's name never counts, and neither does
  an apply address at Gmail or another free mail service.
- What was found is remembered for a month, so a weekly check costs one request per
  company with a board. With scheduled runs on, it happens once a week; turn that off
  with `openleads config set signals_hiring false`.

## New sites

Every HTTPS certificate goes into public Certificate Transparency logs, so when a
company sets up `careers.acme.com`, `shop.acme.com` or `eu.acme.com`, it shows there
within hours, often before anything links to it. `openleads signals new-sites` looks
up each workspace company's domain through SSLMate's Cert Spotter (free, no key):

```text
Checked 6 companies: 1 set up new site.
  Acme                         Set up careers.acme.com, a careers site
    https://crt.sh/?q=careers.acme.com
```

- Only names under the company's own domain count, from certificates under a month
  old. Infrastructure is left out: www, mail, staging, internal, CDN and random
  preview names like `pr-1234`.
- The first look at a company only records the names it already has. After that, each
  look fetches only the certificates issued since the last one, so a renewal is never
  news and a look costs one request.
- A name with a usual meaning gets it in words: careers and jobs read "a careers site",
  shop "a shop", eu "an EU site", status "a status page". Others are shown as they are.
- Cert Spotter allows about ten free lookups an hour. With scheduled runs on, a run
  looks at a few companies an hour, least recently checked first, so each comes up
  about once a week; a first look that didn't finish carries on in the next run. Turn
  it off with `openleads config set signals_launch false`. Looking a domain up tells
  SSLMate which domain you asked about, and nothing else.
- Each signal links to the name's crt.sh page, where you can see the certificate.

## New repos

For companies that build in public, a new repository is often the first sign of a new
product, SDK or integration. `openleads signals repos` finds the GitHub organization
each workspace company's homepage links to (posthog.com links `github.com/PostHog`),
and lists the public repos it published since last time:

```text
Checked 1 company; 1 published new repos.
  PostHog                      Published 2 repos on GitHub: setup-hog and hoglog-viewer
    https://github.com/PostHog/setup-hog
```

- The organization comes only from a link on the company's own homepage, never from
  its name. A link to a person's account isn't an organization and is skipped.
- The first look records the organization's current repos; after that, repos that
  weren't there, created in the last month, become one signal per company. Forks and
  archived repos don't count.
- The GitHub API allows 60 lookups an hour without a token, so a scheduled run looks
  at a few companies an hour, each about once a week. A GitHub token raises the limit
  (`openleads config set github_token ...`, or `GITHUB_TOKEN` in the environment).
  Turn it off with `openleads config set signals_building false`.
- Draft emails on a new-repo signal opens with it: "Saw PostHog just published
  setup-hog on GitHub, so I'll keep this short."

## On Hacker News

A launch, a well-read engineering post or an incident write-up is the warmest reason
to write: the team is watching the response that week. `openleads signals news` asks
Hacker News' public search (Algolia, free, no key) for stories from the last two weeks
that link to each workspace company's own site:

```text
Checked 8 companies on Hacker News; 1 was on it in the last two weeks.
  Vercel                       On Hacker News: Show HN: Vercel Board, a shared message board for agents (10 points)
    https://news.ycombinator.com/item?id=50555456
```

- A story counts only when its link is on the company's domain or a subdomain of it
  (`posthog.com/blog/...`, `newsletter.posthog.com`). The search is fuzzy, so
  `stripe.com` also finds `stripes.com`; the link check throws those out, and a story
  that only mentions a company's name never counts. On sites that host their users'
  work (Hugging Face, GitHub, Substack...), only the company's own pages count
  (`huggingface.co/blog`), not a user's model or repo.
- Launch HN posts always count, Show HN posts once they have 5 points, and other
  stories at 40 points, about what reaches the front page. A story that catches on
  later still counts the day it crosses the line, and a story is news once.
- Scheduled runs ask about a few dozen companies an hour, each about once a day. Turn
  it off with `openleads config set signals_news false`.
- Draft emails on a Hacker News signal opens with the story: "Saw Vercel's Show HN for
  Vercel Board, so I'll keep this short." or "Saw PostHog's "Moving our warehouse off
  DuckDB" on Hacker News".

## New customers at a competitor

Watch a competitor (or a partner, or any company) and hear when it names a new
customer on its own site: a new logo on the wall, a new case study, a new testimonial.

```sh
openleads customers-of linear.app --watch      # what it names now is the starting point
openleads signals customers                    # look again now (scheduled runs do it daily)
```

> **New customer** · linear.app now shows a case study about Globex
> https://linear.app/customers/globex

The evidence is the page that names it. The signal's company is the new customer, with
its website when the page links to it (the same rules as
[`customers-of`](customers.md#who-a-competitor-names-as-customers)). A name that drops
off and comes back isn't news twice, and a redesign that suddenly shows many names at
once is taken as the new starting point instead of a flood of signals.

- In the app, ask "who uses linear.app" and press **Watch for new ones**.
- From an agent, `named_customers` with `watch: true`.
- Stop with `openleads customers-of linear.app --unwatch`; turn the daily check off
  with `openleads config set signals_customers false`.

## New on the map

`openleads signals openings "dentists in Austin" --days 7` asks OpenStreetMap for places
of that kind in that city that were added to the map in the last week:

```text
1 place new on the map (dentists in Austin, since 2026-11-25).
  Bright Smiles  12 Congress Ave, Austin
    added 2026-11-30 · https://www.openstreetmap.org/node/101
    people: openleads find -s domains brightsmiles.example
```

"Added to the map" often means the business just opened. Sometimes it means a mapper
only now got to a place that has been there for years. The link opens the place on
openstreetmap.org, where its history shows which. The kinds of place are the same
ones `openleads find "dentists in Austin"` understands.

A signal is recorded once, so running the same check again shows only what's new.

## Act on a signal

A signal is most useful the hour it lands. The quickest way to use one is **Draft
emails** on the signal in Today (or `openleads signals draft 12`, with the number
`openleads signals` shows next to each one). It writes to the people you've saved at
that company, best ICP fit first and three at most (`--max` changes it), each email
opening with what changed, and puts them in *Emails to approve*. Nothing is sent.

- People who opted out, bounced, are already talking to you, were emailed in the
  last two weeks, or already have an email waiting are left out.
- Clicking again does nothing while those emails wait; the signal shows "3 waiting".
- No one saved there yet? It says so, with the command to find people at that domain.
- AI agents can do the same with the `draft_from_signal` tool. It counts as `draft`
  in the constitution's `[agents]` scopes, since the emails still wait for you.

To act on every signal without a click, use a workflow. A **Signal** trigger runs
on every scheduled wake-up and hands each new signal to the steps after it. Describe
one in plain words in the workflow editor:

```text
when a company starts hiring for sales, write an email and create a task
when a company drops Intercom, write an email
when a new business opens, add them to list New openings
```

- Company signals (hiring, stack changes) pass on the people you've already saved at
  that company. If you have no one there yet, the run says so ("no saved contacts at
  Acme"), so you know where to look for people.
- A place new on the map passes on the business itself, with its website and phone.
- **Write email** opens with what happened, and only that: "Saw Acme is hiring for an
  Account Executive, so I'll keep this short." or "Noticed Beta just moved off
  Intercom". In your own templates, `{{signal}}` says the same thing ("you're hiring
  for Account Executive"); use a fallback, as in `{{signal|your news}}`, for templates
  that also run without a signal. `{{signal_title}}` is the signal's headline and
  `{{signal_link}}` its source, handy in a task.
- Two starters in the workflow gallery: `hiring-for-sales` writes to one person per
  company when it posts a sales role, and `new-site-or-repo` makes a task for each new
  site or repo (`openleads workflow new --from hiring-for-sales`).
- Emails a workflow writes wait for your approval on Today, as always.

## A morning digest in Slack or Discord

Signals are worth most when you see them the morning they land. Give OpenLeads a
webhook and scheduled runs post the new ones there once a day, each line a company,
what changed, and its source link:

```sh
openleads config set notify_webhook https://hooks.slack.com/services/...
openleads signals digest            # what the next one will say
openleads signals digest --send     # post it now
```

```text
OpenLeads: 3 new signals (Hiring 2, On Hacker News 1)
- PostHog: Hiring: Account Executive, SDR and 2 more   source
- Resend: Hiring: Solutions Engineer                    source
- Vercel: On Hacker News: Show HN: Vercel Board (10 points)   source
Draft emails from any of them in Today, or: openleads signals draft <#>
```

- Slack, Discord, Microsoft Teams, ntfy, Zapier, Make and n8n each get a message in
  the shape they accept (Discord's needs `content`, ntfy's is plain text), and a
  generic webhook also gets the signals as JSON under `signals`.
- It goes out at 8 in the morning, this computer's time, or with the first scheduled
  run after that (`openleads config set signals_digest_hour 7`), and only on a day
  with something new. A post that fails keeps the signals for the next one.
- Prefer one post a week? `openleads config set signals_digest_every weekly` sends it on
  Monday at `signals_digest_hour`, or with the first scheduled run after that.
- In the app, People > Signals has the webhook box and a Send now button.
- Off with `openleads config set signals_digest false`. The same webhook gets an alert
  when a scheduled run fails.

## Where signals show up

- **Today**, in a Signals panel with a Source link and a Draft emails button on each.
- **People > Signals** in the app: every signal, filtered by kind, with Check now to
  look again without waiting for a scheduled run.
- `openleads signals` in the terminal (`--json` for scripts).
- Slack, Discord, Teams or ntfy, as a morning digest (above).
- The `list_signals` tool for Claude, Cursor and other MCP clients.
- Workflows with a Signal trigger (above): "when a company sets up a new site for
  careers, create a task", "when a company publishes a new repo, write an email", or
  "when a company is on Hacker News, write an email".
- `GET /api/signals` on the local web server.
- A company's timeline, for stack changes and hiring.

## Coming next

The [roadmap](../ROADMAP.md#4-signals-the-public-internets-changelog) has the rest:
filings (SEC EDGAR, Companies House).
Discussion: [RFC #37](https://github.com/Samyrrrrrr990/openleads/issues/37).
