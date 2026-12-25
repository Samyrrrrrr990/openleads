"""``openleads plan`` and ``openleads apply``: a sales pipeline kept as files in Git."""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

from openleads import ui

COLORS = {"+": ui.GREEN, "~": ui.AMBER, "=": ui.FAINT, "!": ui.RED}


def add_parser(sub) -> None:
    from openleads.ascode import CONFIG
    p = sub.add_parser(
        "plan", help="what openleads.toml would change: new leads, new prices, new customers",
        description=f"Read {CONFIG}, run its searches, look at the companies it watches, and show "
                    "what is new. Nothing is written. `openleads apply` writes it. Start with "
                    "`openleads plan --init`.")
    p.add_argument("--init", action="store_true",
                   help=f"write a starter {CONFIG} and a GitHub Actions workflow, then stop")
    a = sub.add_parser(
        "apply", help="write what `openleads plan` shows into this folder, ready to commit",
        description=f"Do what {CONFIG} says: one CSV per search, one JSON file per watched company, "
                    "and CHANGES.md with what's new. It only writes files. In a public GitHub "
                    "repository it watches companies but never writes leads.")
    a.add_argument("--summary", metavar="FILE", help="also write the news as Markdown, for an issue")
    for q in (p, a):
        q.add_argument("--dir", default=".", metavar="FOLDER", help=f"where {CONFIG} is (default: here)")
        q.add_argument("--json", action="store_true", help="print JSON")
    p.set_defaults(func=cmd_plan)
    a.set_defaults(func=cmd_apply)


def show(plan) -> list:
    """One line per search and company (pure apart from colour)."""
    wide = max([len(s.what) for s in plan.steps] + [8])
    return [f"  {ui.c(s.sign, COLORS[s.sign], ui.BOLD)} {s.what:<{wide}}  "
            + (ui.c(s.text, ui.FAINT) if s.sign == "=" else s.text) for s in plan.steps]


def _init(root: Path) -> int:
    from openleads import __version__
    from openleads.ascode import CONFIG, STARTER, WORKFLOW
    for name, text in ((CONFIG, STARTER), (".github/workflows/openleads.yml", WORKFLOW.format(version=__version__))):
        path = root / name
        if path.exists():
            print(f"  {name} is already there; left as it is")
            continue
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
        print(f"  Wrote {name}")
    print(f"\n  Edit {CONFIG}, then: openleads plan")
    return 0


def _run(args) -> tuple:
    """``(config, plan)``, or ``(None, exit code)`` once the problem has been printed."""
    from openleads import ascode
    path = Path(args.dir) / ascode.CONFIG
    try:
        cfg = ascode.parse(path.read_text(encoding="utf-8"))
    except OSError:
        print(f"[!] no {ascode.CONFIG} here. Write a starter: openleads plan --init", file=sys.stderr)
        return None, 2
    except ascode.ConfigError as e:
        print(f"[!] {path}: {e}", file=sys.stderr)
        return None, 2

    def progress(what):
        if not args.json:
            print(ui.c(f"  Looking at {what}...", ui.FAINT), file=sys.stderr, flush=True)
    return cfg, ascode.plan(args.dir, cfg, progress=progress)


def cmd_plan(args) -> int:
    if args.init:
        return _init(Path(args.dir))
    cfg, plan = _run(args)
    if cfg is None:
        return plan
    if args.json:
        print(json.dumps(plan.to_dict(), ensure_ascii=False))
        return 0
    print("\n" + "\n".join(show(plan)))
    n = len(plan.news)
    print(f"\n  {n} change{'' if n == 1 else 's'}. Nothing was written"
          + ("; `openleads apply` looks again and writes." if n else "."))
    return 0


def cmd_apply(args) -> int:
    from openleads import ascode
    cfg, plan = _run(args)
    if cfg is None:
        return plan
    written = ascode.apply(args.dir, cfg, plan)
    if args.summary:
        Path(args.summary).write_text(ascode.markdown(plan), encoding="utf-8")
    if os.environ.get("GITHUB_OUTPUT"):
        with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as f:
            f.write(f"changes={len(plan.news)}\nfolder={cfg.folder}\n")
    if args.json:
        print(json.dumps({**plan.to_dict(), "written": written}, ensure_ascii=False))
        return 0
    print("\n" + "\n".join(show(plan)))
    print(f"\n  Wrote {len(written)} file{'' if len(written) == 1 else 's'} in {cfg.folder}/"
          if written else "\n  Nothing to write.")
    return 0
