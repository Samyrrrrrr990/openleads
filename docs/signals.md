# Signals

A list tells you who exists. A signal tells you who just changed: a company that
switched tools, or a business that just opened. Vendors sell that as "intent data"
and don't show how it's made. OpenLeads builds it from public records, and every
signal carries the page or record it came from, so you can check it before you act.

```sh
openleads signals                              # recent signals, newest first
openleads signals stack                        # re-check your companies' websites
openleads signals hiring                       # new postings on their job boards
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
Checked 42 companies: 18 have a public job board, 2 posted new roles.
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
- What was found is remembered for a month, so a weekly check costs one request per
  company with a board. With scheduled runs on, it happens once a week; turn that off
  with `openleads config set signals_hiring false`.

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

## Where signals show up

- **Today**, in a Signals panel with a Source link on each one.
- `openleads signals` in the terminal (`--json` for scripts).
- The `list_signals` tool for Claude, Cursor and other MCP clients.
- `GET /api/signals` on the local web server.
- A company's timeline, for stack changes and hiring.

## Coming next

The [roadmap](../ROADMAP.md#4-signals-the-public-internets-changelog) has the rest:
Hacker News "Who is hiring" for companies without a board, filings (SEC EDGAR, Companies
House) and new domains from Certificate Transparency logs, and signals as workflow
triggers ("when a company in my list adds a competitor's tool, draft an email").
Discussion: [RFC #37](https://github.com/Samyrrrrrr990/openleads/issues/37).
