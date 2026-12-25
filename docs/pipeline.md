# A pipeline in Git

Say who to look for and which companies to watch in one file, `openleads.toml`. `openleads plan`
shows what would change. `openleads apply` writes it. Run it from a GitHub Action each morning and
your repository keeps the history, for free, with no server.

```toml
[watch]
companies = ["linear.app", "notion.so"]
changes = ["pricing", "headline", "customers", "software"]

[find.dentists]
query = "dentists in Austin"
count = 25
```

```text
$ openleads plan

  + dentists    25 new leads (25 in all)
  ~ linear.app  pricing: Business $14 to $16; software: added OpenAI
  = notion.so   no change

  2 changes. Nothing was written; `openleads apply` looks again and writes.
```

(An example of the output, not a real run.)

## Start

```bash
openleads plan --init     # writes openleads.toml and .github/workflows/openleads.yml
openleads plan
openleads apply
```

`apply` writes to `pipeline/`:

| File | What |
|---|---|
| `CHANGES.md` | what's new, newest day first |
| `companies/linear.app.json` | what that company's site and DNS say now |
| `leads/dentists.csv` | everyone that search has found |

Commit it and `git log` shows when each thing changed.

## Run it every morning

Push the workflow that `--init` wrote. It runs on weekdays, commits what changed and opens an issue
with the news, so GitHub emails you. It needs no secrets.

```yaml
- uses: actions/checkout@v7
- uses: Samyrrrrrr990/openleads/pipeline@v6.0.0
  with:
    issue: "true"       # "false" to only commit
```

The job needs `contents: write` and `issues: write`.

## Leads need a private repository

Leads are people's email addresses. In a GitHub Action, OpenLeads checks that the repository is
private before it runs a search, and skips the search if it's public or can't tell. Watching
companies works anywhere. If you later make a private repository public, its history goes with it,
so delete the leads and their history first.

## Rules it keeps

- **A search never deletes.** Public sources come and go, so someone missing today isn't gone. Remove
  a row yourself, and note that a later search can add it back.
- **A page that didn't load says nothing.** The company keeps yesterday's facts.
- **A tool or customer counts as removed only when it's missing twice in a row.**
- Nothing here sends email.

## All the settings

| Setting | Default | What |
|---|---|---|
| `[find.NAME] query` | | who to find, as you'd say it |
| `[find.NAME] count` | 25 | how many, up to 500 |
| `[find.NAME] verified_only` | true | only addresses that are safe to send to |
| `[watch] companies` | | websites |
| `[watch] changes` | all four | `pricing`, `headline`, `customers`, `software` |
| `[output] folder` | `pipeline` | where to write, inside the repository |
