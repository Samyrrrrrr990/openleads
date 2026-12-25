"""Bump OpenLeads' version everywhere it's written, and nothing else.

    python3 scripts/bump_version.py 5.27.1

A plain search-and-replace of the old version also hits any dependency that happens
to have the same number (5.27.0 once turned enhanced-resolve 5.26.1 into a version
whose checksum didn't match, and the release build failed), so lockfiles and
package.json files only get their own top-level version changed.
"""
from __future__ import annotations

import datetime as dt
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TEXT = ["README.md", "server.json", "docs/pipeline.md", "docs/timed-runs.md", "examples/github-action/weekly-leads.yml"]
PACKAGES = ["npm/package.json", "app/package.json", "studio/package.json",
            "plugins/openleads/.claude-plugin/plugin.json", ".claude-plugin/marketplace.json"]
LOCKS = ["app/package-lock.json", "studio/package-lock.json"]


def current() -> str:
    text = (ROOT / "openleads/__init__.py").read_text()
    return re.search(r'__version__ = "([^"]+)"', text).group(1)


def bump(new: str, today: str | None = None) -> list:
    old = current()
    if old == new:
        raise SystemExit(f"already {new}")
    changed = []

    def write(rel, before, after):
        if before != after:
            (ROOT / rel).write_text(after)
            changed.append(rel)

    rel = "openleads/__init__.py"
    s = (ROOT / rel).read_text()
    write(rel, s, s.replace(f'__version__ = "{old}"', f'__version__ = "{new}"'))
    rel = "pyproject.toml"
    s = (ROOT / rel).read_text()
    write(rel, s, re.sub(rf'^version = "{re.escape(old)}"', f'version = "{new}"', s, count=1, flags=re.M))
    for rel in TEXT:
        s = (ROOT / rel).read_text()
        # Our own version only: not part of a longer number like 15.27.0 or 5.27.01.
        write(rel, s, re.sub(rf"(?<![\d.]){re.escape(old)}(?![\d])", new, s))
    for rel in PACKAGES:
        s = (ROOT / rel).read_text()
        # marketplace.json and server.json name the version per plugin/package; every
        # "version" in these files is ours.
        write(rel, s, s.replace(f'"version": "{old}"', f'"version": "{new}"'))
    for rel in LOCKS:
        s = (ROOT / rel).read_text()
        data = json.loads(s)
        if data.get("version") == old:
            data["version"] = new
        root = data.get("packages", {}).get("")
        if root and root.get("version") == old:
            root["version"] = new
        write(rel, s, json.dumps(data, indent=2, ensure_ascii=False) + "\n")
    rel = "CHANGELOG.md"
    s = (ROOT / rel).read_text()
    day = today or dt.date.today().isoformat()
    write(rel, s, s.replace("## [Unreleased]\n", f"## [Unreleased]\n\n## [{new}] - {day}\n", 1))
    return changed


if __name__ == "__main__":
    if len(sys.argv) != 2 or not re.fullmatch(r"\d+\.\d+\.\d+", sys.argv[1]):
        raise SystemExit("usage: python3 scripts/bump_version.py X.Y.Z")
    print(f"{current()} -> {sys.argv[1]}")
    for f in bump(sys.argv[1]):
        print("  ", f)
