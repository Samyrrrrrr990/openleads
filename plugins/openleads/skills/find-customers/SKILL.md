---
name: find-customers
description: Use when someone asks who they should sell to, wants customers or leads for their product, startup or website, says "find me customers" or "who buys this", wants more customers like one they already have, or asks who uses a competitor or another company. Reads their website (or a customer's) with OpenLeads, names who to look for with quotes from the site, then finds those people with labeled emails.
---

# Find customers from a website

OpenLeads reads a website, names up to three kinds of buyer, and quotes the words on
the site behind each one. Use its `customers_for_site` MCP tool.

1. **Get the site.** If you don't know their website, ask for it. If you're inside
   their product's repo, look for the homepage URL in the README, package metadata or
   site config before asking.
2. **Plan first.** Call `customers_for_site` with `site` (and `place` if they named a
   city). Show the result as a short list: each buyer, its search, and its quote in
   quotation marks. Mention any notes (for example "searching near San Jose, the
   address on your site").
3. **Fill in a place if needed.** Local buyers (dentists, gyms, law firms...) with
   `needs_place: true` need a city or country. Ask which one; don't pick one yourself.
4. **Run on a yes.** Call it again with `run: true` (and `count`, 5 by default). Report
   how many came back per buyer and that they were saved to the list
   "Customers for <site>".
5. **Show the people honestly.** For each lead give name, title, company, email and
   its evidence: `found` (published or confirmed), `pattern` (built from a format seen
   at that company) or `guessed` (nothing confirms it). Never call a `guessed` email
   verified.
6. **Offer the next step, don't take it.** Offer to draft first emails (the
   `draft_email` tool, or `openleads customers <site> --write` in a terminal). Drafts
   wait for the user's approval; never call `approve_draft` unless they explicitly ask
   you to send a specific draft.

If the site can't be read (some block automated reads), ask the user to describe their
customer in one line and use `find_leads` instead.

## More like a customer they already have

If they name a customer ("find more like northwind-dental.com", "lookalikes of our best
client"), use `find_lookalikes` instead, the same way: plan first, show what kind of
business it is with its quote and where it'll search, then `run: true` on a yes. The
list is "Like <site>". If it can't tell what kind of business the site is (software
companies usually), say so and ask them to describe it.

## Who a competitor names as customers

If they ask who uses another company ("who uses linear.app", "who are intercom.com's
customers", "competitor X's customers"), use `named_customers`. It lists the companies
that site names itself (logo wall, case studies, testimonials) with the page each came
from. Show the table with how each website is known (`domain_from`); a name without a
website stays without one, so don't fill it in from memory. Offer `save: true` to put
the ones with a website on the company list "Named by <site>", and `find_leads` with
"emails at <their domain>" for people at any of them.

