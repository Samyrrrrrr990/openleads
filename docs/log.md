# Company history

`openleads log` is `git log` for a company: when its pricing, headline, tools and named customers
changed, read from archived copies of its website.

```text
$ openleads log linear.app --only pricing

  2025-11-12  pricing    Basic $8 to $10; Business $14 to $16
                         $0, $8, $14  ->  $0, $10, $16
                         https://web.archive.org/web/20251112.../https://linear.app/pricing
  2024-12-06  pricing    Business $12 to $14
  ...
```

Every line links to the archived copy that shows the change, so you can check it. Some histories
are already [on the website](https://samyrrrrrr990.github.io/openleads/log/).

## Options

```bash
openleads log acme.com --only pricing     # or headline, customers, stack
openleads log acme.com --since 2024       # a year, or a month like 2024-06
openleads log acme.com --deep             # read more copies
openleads log acme.com --html acme.html   # a page you can send someone
openleads log acme.com --json
```

In words: `openleads "when did linear.app change its pricing?"`

## How to read it

- **Dates are "seen by".** The date is the first archived copy that shows the change. The change
  itself happened some time between that copy and the one before.
- **It samples.** A site can have hundreds of copies. OpenLeads reads some, then reads more around
  each price and headline change to narrow the date. The first line says how many were read. A
  change that was undone between two copies can be missed; `--deep` reads more, and every run adds
  to the last.
- **A tool or customer counts as gone only when it's missing from two copies in a row.** One copy
  without a logo may just not have loaded it.
- **It reads text, not pictures.** A price drawn as an image is missed, and an animated headline can
  come out scrambled. That's what the link on every line is for.
- **An old copy may belong to someone else.** Domains change hands: figma.com was a games site in
  2011. `--since 2016` skips what came before.
- **Prices in different currencies are never compared.** Some copies were made from Europe.

The first run takes up to a minute, because the Internet Archive is slow and OpenLeads asks it
gently. What was read is kept, so the next run is quick. If you use this a lot,
[donate to the Archive](https://archive.org/donate).

## From an assistant

The [MCP server](./mcp.md) has it as `company_history`.

To be told about changes from now on, use a [pipeline](./pipeline.md).
