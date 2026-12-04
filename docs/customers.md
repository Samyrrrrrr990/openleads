# Start from your website

Most lead tools start with a filter panel: pick an industry, a title, a company size.
That assumes you already know who buys from you. `openleads customers` starts from
the one thing you definitely have, your website:

```text
$ openleads customers shopmonkey.io --in Austin
Reading shopmonkey.io...
╭─ ✦ shopmonkey.io ───────────────────────────────────────────────────╮
│ Shopmonkey                                                           │
│ Shopmonkey helps independent and multi-location auto repair shops    │
│ streamline operations, manage repairs, and grow their business.      │
╰──────────────────────────────────────────────────────────────────────╯
Who buys it
  1. auto repair shops
     "Shopmonkey helps independent and multi-location auto repair shops
      streamline operations, manage repairs, and grow their business."

Plan
  1. Find      10 auto repair shops in Austin, deliverable emails only
  2. Save      them to the list "Customers for shopmonkey.io"

Find them? [Y/n]
```

It reads your homepage and up to two pages it links to about who it's for (an
industries, customers, solutions or pricing page), names up to three kinds of buyer,
and turns each into a search OpenLeads already runs well. Say yes and it finds them,
labels every email, and saves everyone to a list.

## Every buyer comes with a quote

Each kind of buyer is shown with the words on your site that point to it, copied
exactly. That's the same rule as the rest of OpenLeads: you can see why, and check it.

- **With a model connected** (`openleads setup ai`: your Claude or ChatGPT
  subscription, an API key, or a free model), the model reads the site. Its answer
  has to include a quote for each buyer, and OpenLeads checks that the quote is really
  on your page (case and punctuation aside). A buyer whose quote isn't there is
  dropped, and the plan says how many were. So a model can't invent a market you never
  mentioned.
- **Without a model**, the built-in rules read it. They look for who your site says
  it's for ("built for dental practices", "trusted by 2,000 restaurants", "the real
  estate CRM", "everything your studio or gym needs"), and ignore you describing
  yourself ("we're a marketing agency").

If the site doesn't say who it's for in words either can find, OpenLeads says so and
points you at `openleads find`.

## Places

Local businesses need a place. OpenLeads uses, in order:

1. `--in "Austin"` (any city, region or country);
2. the address on your own site (the plan says when it does this);
3. or it asks you, at a terminal.

Founders, developers and researchers don't need one.

## Write the first emails too

```sh
openleads customers acme.com --in Austin --write
```

`--write` also writes a first email to each person, about what your site says you
offer, and puts them in your approval queue (`openleads today`, or Today in the app).
If you've set your own pitch (`openleads setup`), that's used instead. Nothing is
sent from here, ever. The usual checks still run when you approve: opt-outs, each
company's [outreach.txt](outreach-txt.md), your daily cap and warm-up.

People who opted out, are already talking to you or were emailed in the last two
weeks are skipped, and someone with an email already waiting doesn't get a second.

## Options

| Option | What it does |
|---|---|
| `--in PLACE` | where to look for local businesses |
| `-n 10` | people per kind of buyer (default 10) |
| `--plan` | only show who it would look for |
| `-y`, `--yes` | run without asking |
| `--write` | also queue a first email to each, for your approval |
| `--all-tiers` | keep risky emails too (default: deliverable only) |
| `--no-model` | use the built-in rules even if a model is connected |
| `--budget 60` | seconds per search |
| `-o leads.csv` | also write the leads to a file (.csv, .json or .jsonl) |
| `--json` | print the plan and the results as JSON |

You can also just say it:

```sh
openleads "find customers for acme.com in Austin"
openleads acme.com
```

## More like your best customer

Already have a customer you'd like ten more of? Give OpenLeads their website instead:

```text
$ openleads lookalike wildheartyogaaustin.com
What it is
  1. gyms
     "Wild Heart Yoga is a warm yoga studio in Austin offering yoga classes..."
  · Searching near Austin, the city on its site. Use --in to look somewhere else.

Plan
  1. Find      10 gyms in Austin, deliverable emails only
  2. Save      them to the list "Like wildheartyogaaustin.com"
```

It reads their site for what kind of business it is (its own words, or its schema.org
type) and where (its address, or the city its pages name), finds more of the same and
saves them to "Like <their site>". `--in Dallas` looks somewhere else.

A site that talks about dentists as who it serves ("online booking for dental
practices") sells to dentists rather than being one, so it isn't counted as a dentist.
Software companies rarely say what they are in words the rules know, so for those it
says it can't tell rather than guess. `--write` drafts a first email to each about
what *you* offer (your pitch from `openleads setup`), never about the customer's own
product.

Or just say it: `openleads "find more like northwind-dental.com in Dallas"`.

## Who a competitor names as customers

Most companies show off their customers: a logo wall under "Trusted by", case studies
at `/customers/acme`, testimonials. `customers-of` reads them, and tells you where each
one came from:

```text
$ openleads customers-of linear.app

  ◆ Customers linear.app names on its site
  OpenAI                        openai.com                case study   linear.app/customers/openai
  Vercel                        vercel.com*               logo         linear.app
  Boom                          boomsupersonic.com        case study   linear.app/customers/boom
  Oscar                         -                         case study   linear.app/customers/oscar
  ...

  23 named, 22 with a website: linked from the case study or logo, or (*) that site's own title says the name.
```

It reads the homepage and the customers page it links to (and up to 24 case studies).
A company gets a website only one of four ways, and `--json` says which in
`domain_from`:

- **case study link**: the case study links to that company's own site ("Boom" is
  `boomsupersonic.com` because Linear's story about Boom links there).
- **logo link**: the logo links to it.
- **its name**: the name is a domain, like Crypto.com or Frame.io.
- **its own site's title** (marked `*`): `<name>.com` opens and its title says the
  name. Only for names that can't be anyone else's: two or three words, or one word
  that isn't in the dictionary. "Oscar", "Boom" and "October" are never checked this
  way. `--no-check` turns this off, so no other site is opened.

Otherwise it says "-" rather than guess. Logos after "Backed by", "As seen in",
"Integrates with" or "Partners" are investors, press or integrations, not customers,
and are left out. Logos drawn without a name (an image with no alt text) can't be read.

`--save` saves the ones with a website as companies on the list "Named by <site>",
each with a note saying where it was named. From there,
`openleads find "emails at openai.com"` finds people at any of them.

Or just ask: `openleads "who uses linear.app"`, or "who uses linear.app" in the app's
Ask, which lists them with a button to save them.

`--watch` keeps an eye on the site: whenever it names a customer it didn't before, you
get a [signal](signals.md#new-customers-at-a-competitor) with the page that names it.

## From your AI assistant

The [MCP server](mcp.md) has a `customers_for_site` tool, `find_lookalikes` for
more like one customer, and `named_customers` for who a company names as customers. Ask Claude, Cursor or Claude
Code "who should I sell to? my site is acme.com" and it gets the plan with its
quotes; with `run=true` it also finds the people and saves the list.

## From Python

```python
from openleads import customers

plan = customers.plan("acme.com", place="Austin")
for buyer in plan.audiences:
    print(buyer.who, buyer.search, buyer.quote)

result = customers.find(plan, count=10)        # Leads, labeled; nothing is sent
```
