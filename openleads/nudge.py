"""One request for a star, once ever, right after a search that worked.

Only on a real terminal, never in CI, pipes or JSON, and never again after it's shown.
Nothing is unlocked by it and nothing checks whether you did.
"""
from __future__ import annotations

import json
import os
import sys

REPO = "https://github.com/Samyrrrrrr990/openleads"
ENOUGH = 5            # people found, so it only follows a search that was worth something


def _seen_path():
    from openleads.config import home
    return home() / "tips.json"


def star_once(found: int, out=None) -> bool:
    out = out or sys.stdout
    try:
        if found < ENOUGH or os.environ.get("CI") or not out.isatty():
            return False
        path = _seen_path()
        seen = json.loads(path.read_text()) if path.exists() else []
        if "star" in seen:
            return False
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(sorted({*seen, "star"})))
    except (OSError, ValueError, TypeError, AttributeError):
        return False
    from openleads import ui
    print(ui.c("\n  OpenLeads is free, with no account and no tracking. If this was useful, a star\n"
               f"  helps other people find it: {REPO}\n"
               "  (You won't be asked again.)", ui.FAINT), file=out)
    return True
