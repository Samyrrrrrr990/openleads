# X-ray a company

`openleads xray` lists the software a company has set up, read from its public DNS. It takes
about a second and needs no account.

```text
$ openleads xray linear.app

  ◆ linear.app  19 products named in its public DNS

  AI                    Anthropic, MCP registry, OpenAI
  Dev tools             Cursor, LaunchDarkly, MongoDB
  Work and docs         DocuSign, Notion, Slack, Zoom
  Sales and marketing   HubSpot
  ...
```

Or use it [in your browser](https://samyrrrrrr990.github.io/openleads/xray/), with nothing to
install.

## Why this works

To turn on single sign-on, claim a domain or send email through a product, a company has to
publish a DNS record that names it. Anyone can read those records. OpenLeads looks in four
places:

| Place | Example | What it says |
|---|---|---|
| Verification records | `linear-domain-verification=...` | someone claimed the domain in Linear |
| Mail settings (SPF, MX) | `include:mail.zendesk.com` | Zendesk may send email as the company |
| DMARC reports | `rua=mailto:...@ag.dmarcian.com` | dmarcian reads its email reports |
| Subdomains | `status.acme.com` points at `stspg-customer.com` | its status page is on Statuspage |

`--evidence` prints the record behind every product.

## What it can't tell you

- A record means someone there **set the product up**. It can outlive the contract. Say "has set
  up", not "pays for".
- A product that never asks for a DNS record doesn't show up. An empty line isn't a no.
- Names OpenLeads doesn't know are shown as the record spells them. Records that don't say whose
  they are get counted, not guessed.

## Compare companies

```bash
openleads xray stripe.com ramp.com
```

shows what they share and what only one of them has.

## Who uses a product

`openleads uses` runs the check over a list of companies and keeps the ones whose DNS names a
product:

```bash
openleads uses linear                               # active Y Combinator companies
openleads uses hubspot --in workspace               # companies you've saved
openleads uses zendesk --in accounts.csv -o out.csv # your own list (a website or domain column)
openleads uses --top                                # the most common products on the list
```

The first run over Y Combinator's 4,400 or so companies takes about a minute. Answers are kept for a
week. Read the result as a floor: only companies that verified their domain with a product show
up, and products ask for that at different points.

## Add a product

The names are data, in
[`openleads/saas.json`](https://github.com/Samyrrrrrr990/openleads/blob/main/openleads/saas.json).
If `openleads xray` shows a name with odd capitals, or misses one you know, add a line to
`tokens` (verification records) or `hosts` (mail and subdomains), copy the file to
`site/data/saas.json`, and open a pull request.

## From an assistant

The [MCP server](./mcp.md) has it as `company_software`. In the app and the chat, ask "what
software does linear.app use?"
