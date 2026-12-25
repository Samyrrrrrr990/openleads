"""
A sales pipeline as files in a Git repository.

``openleads.toml`` says who to look for and which companies to watch. ``openleads plan``
shows what would change, and writes nothing; ``openleads apply`` writes it: one CSV per
search, one JSON file per company, and ``CHANGES.md``, newest first. Run it from a
GitHub Action each morning and the repository is the CRM, with history, review and diffs
for free, and no server.

    [find.dentists]
    query = "dentists in Austin"
    count = 25

    [watch]
    companies = ["linear.app", "notion.so"]
    changes = ["pricing", "headline", "customers", "software"]

Rules it keeps:

* A search never deletes. Sources are live, so a lead missing today isn't gone.
* A page that didn't load says nothing. A tool or customer counts as removed only when it
  is missing two runs in a row.
* **Leads are people's addresses, so they are never written in a public repository.** In
  GitHub Actions the repository has to be confirmed private; watching companies is fine
  anywhere.
"""
from __future__ import annotations

import csv
import json
import os
import re
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path

CONFIG = "openleads.toml"
WATCHABLE = ("pricing", "headline", "customers", "software")
MAX_COUNT = 500
SLUG = re.compile(r"^[a-z0-9][a-z0-9_-]{0,39}$")
SITE = re.compile(r"^[a-z0-9-]+(\.[a-z0-9-]+)+$")
FOLDER = re.compile(r"^[A-Za-z0-9_][A-Za-z0-9_./-]*$")

STARTER = '''# What OpenLeads looks for and watches. `openleads plan` shows what would change,
# `openleads apply` writes it. Docs: https://samyrrrrrr990.github.io/openleads/docs/pipeline.html

[watch]
companies = ["linear.app", "notion.so"]
changes = ["pricing", "headline", "customers", "software"]

# Searches write people's email addresses, so they only run in a private repository.
# [find.dentists]
# query = "dentists in Austin"
# count = 25
# verified_only = true
'''
WORKFLOW = '''name: OpenLeads
on:
  schedule:
    - cron: "0 12 * * 1-5"      # weekdays, noon UTC
  workflow_dispatch:
permissions:
  contents: write
  issues: write
jobs:
  pipeline:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v7
      - uses: Samyrrrrrr990/openleads/pipeline@v{version}
'''


class ConfigError(ValueError):
    """``openleads.toml`` can't be used; the message says where."""


@dataclass
class Config:
    finds: dict = field(default_factory=dict)      # {"dentists": {"query", "count", "verified_only"}}
    companies: list = field(default_factory=list)
    changes: tuple = WATCHABLE
    folder: str = "pipeline"


@dataclass
class Step:
    sign: str                # "+" new, "~" changed, "=" the same, "!" couldn't be read
    what: str                # "dentists" | "linear.app"
    text: str
    path: str = ""
    content: str = ""        # the file as it would be written


@dataclass
class Plan:
    steps: list = field(default_factory=list)

    @property
    def news(self) -> list:
        return [s for s in self.steps if s.sign in "+~"]

    def to_dict(self) -> dict:
        return {"changes": [{"sign": s.sign, "what": s.what, "text": s.text} for s in self.steps]}


def parse(text: str) -> Config:
    from openleads.autopilot.toml_lite import TOMLError
    from openleads.autopilot.toml_lite import parse as toml
    from openleads.customers import clean_domain
    try:
        data = toml(text)
    except TOMLError as e:
        raise ConfigError(str(e)) from None
    for key in data:
        if key not in ("find", "watch", "output"):
            raise ConfigError(f"[{key}] isn't a section; use [find.NAME], [watch] and [output]")
    cfg = Config()
    for name, f in (data.get("find") or {}).items():
        if not isinstance(f, dict) or not str(f.get("query") or "").strip():
            raise ConfigError(f'[find.{name}] needs a query, like query = "dentists in Austin"')
        if not SLUG.match(name):
            raise ConfigError(f"[find.{name}]: use a short lower-case name, it becomes a file name")
        extra = set(f) - {"query", "count", "verified_only"}
        if extra:
            raise ConfigError(f"[find.{name}] has no setting called {sorted(extra)[0]}")
        count = f.get("count", 25)
        if isinstance(count, bool) or not isinstance(count, int) or not 1 <= count <= MAX_COUNT:
            raise ConfigError(f"[find.{name}] count should be a number from 1 to {MAX_COUNT}")
        cfg.finds[name] = {"query": str(f["query"]).strip(), "count": count,
                           "verified_only": bool(f.get("verified_only", True))}
    watch = data.get("watch") or {}
    listed = watch.get("companies") or []
    if not isinstance(listed, list) or not all(
            isinstance(c, str) and SITE.match(clean_domain(c)) for c in listed):
        raise ConfigError('[watch] companies should be a list of websites, like ["linear.app"]')
    cfg.companies = list(dict.fromkeys(clean_domain(c) for c in listed))
    kinds = watch.get("changes", list(WATCHABLE))
    if not isinstance(kinds, list) or not kinds or set(kinds) - set(WATCHABLE):
        raise ConfigError(f"[watch] changes can be {', '.join(WATCHABLE)}")
    cfg.changes = tuple(k for k in WATCHABLE if k in kinds)
    folder = str((data.get("output") or {}).get("folder") or "pipeline")
    if not FOLDER.match(folder) or ".." in Path(folder).parts:
        raise ConfigError("[output] folder should be inside the repository, like \"pipeline\"")
    cfg.folder = folder
    if not cfg.finds and not cfg.companies:
        raise ConfigError("nothing to do: add a [find.NAME] or a [watch] section")
    return cfg


# --- who can read this repository ------------------------------------------------------------ #

def may_hold_people(env=None, visibility=None) -> tuple:
    """``(ok, why_not)``: whether leads may be written here. Outside GitHub Actions the
    files are on your own disk, so yes; inside, only once the repository is known private."""
    env = os.environ if env is None else env
    if env.get("GITHUB_ACTIONS") != "true":
        return True, ""
    seen = (visibility or _visibility)(env)
    if seen in ("private", "internal"):
        return True, ""
    if seen == "public":
        return False, "this repository is public, and leads are people's email addresses"
    return False, "OpenLeads couldn't confirm that this repository is private"


def _visibility(env) -> str:
    from openleads._http import get_json
    from openleads.config import api_headers
    token = env.get("GITHUB_TOKEN") or env.get("GH_TOKEN") or ""
    head = api_headers(Accept="application/vnd.github+json")
    if token:
        head["Authorization"] = f"Bearer {token}"
    repo = get_json(f"{env.get('GITHUB_API_URL') or 'https://api.github.com'}/repos/{env.get('GITHUB_REPOSITORY', '')}",
                    headers=head, retries=1)
    if not isinstance(repo, dict):
        return ""
    return repo.get("visibility") or {True: "private", False: "public"}.get(repo.get("private"), "")


# --- companies ---------------------------------------------------------------------------------- #

def look(domain: str, kinds) -> dict:
    """What a company's live site and DNS say now. A part that didn't load is left out."""
    from openleads import timeline, xray
    from openleads._concurrency import gather
    from openleads._http import get_text

    def page(url):
        return get_text(url, timeout=15, retries=1)
    home, price, dns = gather([
        (lambda: page(f"https://{domain}/")) if {"headline", "customers"} & set(kinds) else (lambda: None),
        (lambda: page(f"https://{domain}/pricing")) if "pricing" in kinds else (lambda: None),
        (lambda: xray.scan(domain)) if "software" in kinds else (lambda: None)])
    now: dict = {}
    if home:
        got = timeline.facts(home, "home", domain)
        if got["ok"]:
            if "headline" in kinds and got["headline"]:
                now["headline"] = got["headline"]
            if "customers" in kinds and got["customers"]:
                now["customers"] = sorted(got["customers"], key=str.lower)
    if price:
        got = timeline.facts(price, "pricing", domain)
        if got["ok"] and got["prices"]:
            sign = next(iter(got["prices"]))
            now["pricing"] = {"shown": timeline.money(sign, got["prices"][sign]), "plans": got["plans"]}
    if dns and not dns.error:
        now["software"] = sorted(dns.names, key=str.lower)
    return now


def differences(was: dict, now: dict) -> tuple:
    """``([text], new_state)`` between two looks at one company (pure)."""
    from openleads.timeline import _norm, listed, plan_moves
    said, state = [], {k: v for k, v in was.items() if k != "missing"}
    missing: dict = {}
    if now.get("headline"):
        if was.get("headline") and _norm(was["headline"]) != _norm(now["headline"]):
            said.append(f'headline: "{was["headline"]}" to "{now["headline"]}"')
        state["headline"] = now["headline"]
    if now.get("pricing"):
        old = was.get("pricing") or {}
        if old and old.get("shown", "")[:1] == now["pricing"]["shown"][:1] and old["shown"] != now["pricing"]["shown"]:
            moves = plan_moves(old.get("plans") or {}, now["pricing"]["plans"], now["pricing"]["shown"])
            said.append("pricing: " + ("; ".join(moves) or f"{old['shown']} to {now['pricing']['shown']}"))
        state["pricing"] = now["pricing"]
    for kind in ("customers", "software"):
        if kind not in now:
            if kind in (was.get("missing") or {}):
                missing[kind] = was["missing"][kind]
            continue
        old, new = was.get(kind), now[kind]
        if old is None:
            state[kind] = new
            continue
        gone = [x for x in old if x not in new]
        twice = [x for x in gone if x in (was.get("missing") or {}).get(kind, [])]
        once = [x for x in gone if x not in twice]
        added = [x for x in new if x not in old]
        if added:
            said.append(f"{kind}: added {listed(added)}")
        if twice:
            said.append(f"{kind}: removed {listed(twice)}")
        state[kind] = sorted([*new, *once], key=str.lower)
        if once:
            missing[kind] = once
    if missing:
        state["missing"] = missing
    return said, state


def _md(text: str) -> str:
    """Text from someone's website, safe inside Markdown: it can't add markup, and an
    ``@name`` in a headline doesn't notify that person on GitHub."""
    text = re.sub(r"([\\`*_\[\]#|])", r"\\\1", " ".join(str(text).split()))
    return text.replace("<", "&lt;").replace("@", "@&#8203;")


# --- plan and apply -------------------------------------------------------------------------------- #

def _company(root: Path, cfg: Config, domain: str, looker) -> Step:
    path = f"{cfg.folder}/companies/{domain}.json"
    now = looker(domain, cfg.changes)
    if not now:
        return Step("!", domain, "nothing could be read today; left as it was")
    try:
        was = json.loads((root / path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        was = None
    said, state = differences(was or {}, now)
    content = json.dumps(state, ensure_ascii=False, indent=2, sort_keys=True) + "\n"
    if was is None:
        have = [k if k != "software" else f"{len(now[k])} products" for k in WATCHABLE if k in now]
        return Step("+", domain, f"watching from now on: {', '.join(have)}", path, content)
    if said:
        return Step("~", domain, "; ".join(said), path, content)
    return Step("=", domain, "no change", path if state != was else "", content if state != was else "")


def _leads(root: Path, cfg: Config, name: str, finder) -> Step:
    from openleads.models import CSV_FIELDS
    path = f"{cfg.folder}/leads/{name}.csv"
    rows: dict = {}
    try:
        with (root / path).open(encoding="utf-8", newline="") as f:
            rows = {r["Email"].lower(): r for r in csv.DictReader(f) if r.get("Email")}
        existed = True
    except (OSError, KeyError):
        existed = False
    found = [r for r in finder(**cfg.finds[name]) if (r.get("Email") or "").strip()]
    new = [r for r in found if r["Email"].lower() not in rows]
    if not new:
        return Step("=" if existed or found else "!", name,
                    f"no new leads ({len(rows)} in all)" if existed else "the search found nobody today")
    rows.update({r["Email"].lower(): {k: r.get(k, "") for k in CSV_FIELDS} for r in new})
    import io
    buf = io.StringIO()
    w = csv.DictWriter(buf, CSV_FIELDS, extrasaction="ignore", lineterminator="\n")
    w.writeheader()
    w.writerows(rows[k] for k in sorted(rows))
    return Step("+", name, f"{len(new)} new lead{'' if len(new) == 1 else 's'} ({len(rows)} in all)", path, buf.getvalue())


def _find(query: str, count: int, verified_only: bool) -> list:
    from openleads import api
    return [lead.to_csv_row() for lead in api.find(query, count=count, verified_only=verified_only)]


def plan(root, cfg: Config, looker=None, finder=None, allowed=None, progress=None) -> Plan:
    """What :func:`apply` would write. Reads the sources, writes nothing."""
    from openleads._concurrency import ordered_map
    root, out = Path(root), Plan()
    if cfg.finds:
        ok, why = allowed or may_hold_people()
        for name in cfg.finds:
            if progress:
                progress(name)
            out.steps.append(_leads(root, cfg, name, finder or _find) if ok else
                             Step("!", name, f"skipped: {why}"))
    if cfg.companies and progress:
        progress(f"{len(cfg.companies)} compan{'y' if len(cfg.companies) == 1 else 'ies'}")
    out.steps += list(ordered_map(lambda d: _company(root, cfg, d, looker or look), cfg.companies, 4))
    return out


def apply(root, cfg: Config, p: Plan, today: str = "") -> list:
    """Write a plan's files and add its news to CHANGES.md. Returns the paths written."""
    root, written = Path(root), []
    for s in p.steps:
        if s.path and s.content:
            target = root / s.path
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(s.content, encoding="utf-8")
            written.append(s.path)
    if p.news:
        path = root / cfg.folder / "CHANGES.md"
        head = "# Changes\n\n"
        old = path.read_text(encoding="utf-8") if path.exists() else head
        old = old[len(head):] if old.startswith(head) else old
        title = f"## {today or date.today().isoformat()}\n\n"
        items = markdown(p)
        old = old[len(title):] if old.startswith(title) else "\n" + old if old.strip() else old
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(head + title + items + old, encoding="utf-8")
        written.append(f"{cfg.folder}/CHANGES.md")
    return written


def markdown(p: Plan) -> str:
    """The news as a list, for a GitHub issue or a job summary."""
    return "".join(f"- **{s.what}** {_md(s.text)}\n" for s in p.news)
