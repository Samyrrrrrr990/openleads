---
name: company-brief
description: Use when someone wants to research a company before a call, an email, an interview or a purchase ("what software does Ramp use", "when did Notion change its pricing", "brief me on linear.app", "how has their positioning changed"). Reads its public DNS, archived copies of its website and the customers it names, each with a source.
---

# Brief someone on a company

Use the OpenLeads MCP tools. Each answer comes with the public record behind it.

1. `company_software` with the site: the products its DNS names. About a second.
2. `company_history` with the site: when its pricing, headline, tools and customers changed. Up
   to a minute the first time, so say you're reading the archive. Pass `only: "pricing"` when
   that's all they asked.
3. `named_customers` with the site: who it says its customers are.
4. `who_do_i_know` with the site, when they plan to contact the company.

Run only what the question needs. "What do they use?" is step 1 alone.

Say what the evidence supports, and no more:

- DNS: "has set up Zendesk", never "pays for" or "is moving to". A record can outlive the
  contract, and a missing one proves nothing.
- History: "by 12 Nov 2025" means the first archived copy that shows it. The change may be earlier.
- Link the archived copy or quote the record for anything they might repeat to someone else.

If a tool returns an error or nothing, say that. Don't fill the gap from memory.
