# Working on OpenLeads (for coding agents)

OpenLeads is a local-first lead finder and cold email workspace: a Python package
(`openleads/`, standard library only in the engine), a React app (`app/`, built into
`openleads/web/app`), a site builder (`studio/`), and docs (`docs/*.md`, rendered to
`site/docs` by `python3 site/build_docs.py`).

## Run things

```bash
pip install -e ".[all]" pytest ruff
pytest -q                                   # ~2,000 tests, about a minute, no network
pytest -q -n 4                              # the same in ~20 seconds (pip install pytest-xdist)
ruff check --select E9,F63,F7,F82 .         # what CI enforces
python -m openleads --help
```

Tests never touch the network or the user's home: `tests/conftest.py` points
`OPENLEADS_HOME` at a temp dir and refuses real HTTP and model calls. Stub
`openleads._http.get_text` or the engine (`openleads.engine.build_leads`) instead.

Never run a live `openleads find` from the repo root: it writes `leads.csv` into the
current folder. Use a scratch directory and a throwaway `OPENLEADS_HOME`.

## Where things live

| Path | What |
|---|---|
| `openleads/cli.py`, `openleads/cli_*.py` | commands (`cli_customers.py`, `cli_signals.py`, ...) |
| `openleads/engine.py` | the search pipeline: sources → people → emails → leads |
| `openleads/sources/` | one file per public source; see `docs/sources.md` to add one |
| `openleads/emails/` | email finding and verification (found / pattern / guessed) |
| `openleads/customers.py` | start from a website: who buys it, with quotes; lookalikes of a customer |
| `openleads/named.py` | `customers-of`: the customers a company names on its own site, each with its source |
| `openleads/known.py` | `know`: who the user already knows, from mail headers and exports; never read subjects or bodies |
| `openleads/xray.py`, `saas.json` | `xray`, `uses`: software named in public DNS. `site/xray/xray.js` is a port; keep both and `site/data/` in step |
| `openleads/timeline.py` | `log`: a company's history from the Internet Archive; raise `FACTS_V` when extraction changes |
| `openleads/unmask.py`, `senders.json` | `unmask`: the tool behind a cold email; never opens its links. Ported to `site/unmask/unmask.js` |
| `openleads/exposed.py` | `exposed`: where the user's own address is public; not an MCP tool on purpose |
| `openleads/ascode.py`, `pipeline/action.yml` | `plan`, `apply`: a pipeline as files; never writes leads in a public repository |
| `openleads/signals/` | hiring, news, new sites, repos, stack changes |
| `openleads/autopilot/` | constitution.toml limits, agent scopes, the hash-chained ledger |
| `openleads/mcp.py`, `mcp_workspace.py` | the MCP server; scopes in `autopilot/scopes.py` |
| `plugins/openleads/` | the Claude Code plugin (skills, commands, MCP launcher) |

## House rules

- **Never invent.** Every email carries its evidence; every signal links its source;
  a model's output is checked against something real (a quote must be on the page,
  a fact must be in the brief) or thrown away.
- **Nothing sends without a yes.** Dry runs by default; drafts wait for approval;
  the constitution is checked under every send.
- Write user-facing text plainly: short sentences, no em dashes, no hype.
- New behavior gets tests and a CHANGELOG entry under `[Unreleased]`.

## Releasing

`python3 scripts/bump_version.py X.Y.Z` sets the version everywhere it's written (and
turns `## [Unreleased]` into the new section); don't search-and-replace the old
number, it can hit a dependency in a lockfile. Then tag `vX.Y.Z` and push: the
Release workflow builds, publishes to PyPI and makes the GitHub Release from the
CHANGELOG section.

