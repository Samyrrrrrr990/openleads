# OpenLeads plugin for Claude Code

Adds the OpenLeads MCP server and five skills to Claude Code:

| Skill | When Claude uses it |
|---|---|
| `find-customers` | "who should I sell to?": reads your website, names who buys from you with quotes from the site, then finds them |
| `prospect` | "find 20 dentists in Austin": leads from free public sources, every email labeled found, pattern or guessed |
| `company-brief` | "what does Ramp use?", "when did Notion change its pricing?": public DNS, archived pages and named customers, each with its source |
| `morning-signals` | "what's new with my accounts?": Today, plus hiring, launches, new sites and repos, each with its source |
| `cold-email-review` | "review my drafts": checks each draft against what's known, sends only what you approve |

And three commands: `/openleads:customers yoursite.com`, `/openleads:lookalike bestcustomer.com` and `/openleads:today`.

## Install

```text
/plugin marketplace add Samyrrrrrr990/openleads
/plugin install openleads@openleads
```

The MCP server starts with whatever your machine has: an installed `openleads`
(`pipx install "openleads[all]"`), else `uvx`, else `pipx run`. Everything runs
locally; no account and no API keys.

Your workspace lives in `~/.openleads`, shared with the `openleads` CLI and the web
app (`openleads web`).
