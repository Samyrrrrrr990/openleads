---
name: prospect
description: Use when someone wants leads, prospects, contacts or emails for a kind of business or person ("dentists in Austin", "fintech founders", "rust developers in Berlin", "emails at stripe.com"), or wants to check whether an email address is real. Finds them in free public sources with OpenLeads and labels every email by how it was found.
---

# Prospect with OpenLeads

Use the OpenLeads MCP tools. They search free public sources (OpenStreetMap, Y
Combinator, Hacker News, GitHub, Hugging Face, OpenAlex, SEC EDGAR, Wikidata, the NPI
registry and company websites) from the user's own machine.

- **A kind of business or person:** `find_leads` with a plain-English `query`. Put the
  place in the query or in `location`. Use `verified_only: true` when they want emails
  they can send to. Use `seniority` and `department` for roles ("owners", "heads of
  sales"). Add `save_to_list` when they want to keep the results.
- **One person at one company:** `find_email` with `name` and `domain`.
- **Is this address real?** `verify_email`.
- **Before drafting to a stranger:** `who_do_i_know` with the company. If the user already
  knows someone there, say who and how (use the tool's own words) and offer to ask for an
  introduction instead.
- **Before emailing a company:** `check_outreach_txt`. If the company published an
  outreach.txt saying no cold email, say so and don't draft one.

Report results with their labels:

| Evidence | Say it like this |
|---|---|
| `found` | published on their site, in a commit or security.txt, or confirmed by the mail server |
| `pattern` | built from an address format already seen at that company |
| `guessed` | the most common format for that name; nothing confirms it |

Tier is separate: `safe` is fine to send, `risky` should be reviewed first.

When a search comes back short, the result has a `report` and a `hint`. Tell the user
which source failed and what to try (a nearby city, a broader term, a bigger
`budget_seconds`), instead of inventing results. Never make up a person or an email.
