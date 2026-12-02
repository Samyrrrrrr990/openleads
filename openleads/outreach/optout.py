"""
One Unsubscribe: a shared opt-out list that every sender can check, without telling it
who they're checking.

A registry is a folder of static files, so it costs nothing to host and anyone can
mirror it (GitHub Pages, any web server, a shared drive)::

    manifest.json     {"format": "one-unsubscribe/1", "prefix": 2, "count": 1834}
    00.txt ... ff.txt one line per opted-out address: its SHA-256 (hex) minus the prefix

A sender hashes the address, asks for the one bucket named by the first ``prefix``
characters, and compares the rest locally, the way Have I Been Pwned checks
passwords. The registry learns a prefix shared by many addresses, never the address.

Only people who asked are published: unsubscribes and erase requests. Not bounces,
not your own do-not-contact list. A registry that can't be reached is skipped for this
send and asked again next time, like a site with no outreach.txt.

    openleads optout publish ./optout        build (or update) a registry from yours
    openleads optout check jane@acme.com     is this address on any list you use?

Point ``optout_lists`` (Settings) at one or more registries: https URLs or folders.
"""
from __future__ import annotations

import hashlib
import json
import os
import time
import urllib.error
import urllib.parse
import urllib.request

from openleads import settings

FORMAT = "one-unsubscribe/1"
SETTING = "optout_lists"
CACHE_NS = "optout"
TIMEOUT = 4
MAX_BYTES = 4 * 1024 * 1024
# Suppression reasons that mean the person asked. Nothing else is published.
ASKED = {"asked to unsubscribe", "unsubscribed", "asked to be erased", "erased at their request"}


class NotThere(Exception):
    """The registry answered and has no such file (an empty bucket)."""


def digest(email: str) -> str:
    return hashlib.sha256((email or "").strip().lower().encode()).hexdigest()


def registries() -> list:
    """The registries in ``optout_lists``: https URLs and local folders, each ending in /.
    Plain http is refused: a bucket that can be tampered with in transit isn't a list."""
    raw = str(settings.get(SETTING) or "")
    out: list = []
    for part in raw.replace("\n", ",").split(","):
        p = part.strip()
        if not p or p.startswith("http://"):
            continue
        p = p if p.endswith("/") else p + "/"
        if p not in out:
            out.append(p)
    return out


def _is_url(base: str) -> bool:
    return base.startswith("https://")


def _label(base: str) -> str:
    if _is_url(base):
        return urllib.parse.urlsplit(base).hostname or base
    return os.path.basename(base.rstrip("/\\")) or base


def _open(url: str, timeout: float) -> str:
    """One GET of a registry file. Raises :class:`NotThere` for a missing file and lets
    network errors through."""
    from openleads._http import USER_AGENT
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            data = r.read(MAX_BYTES + 1)
    except urllib.error.HTTPError as e:
        if e.code in (404, 410):
            raise NotThere(f"HTTP {e.code}") from None
        raise
    if len(data) > MAX_BYTES:
        raise OSError("bucket is too big")
    return data.decode("utf-8", "replace")


def _read(base: str, name: str, timeout: float) -> str:
    if _is_url(base):
        return _open(base + name, timeout)
    path = os.path.join(os.path.expanduser(base), name)
    try:
        with open(path, encoding="utf-8") as f:
            return f.read(MAX_BYTES)
    except FileNotFoundError:
        raise NotThere(path) from None


def _cached(cache, key: str, fetch):
    """``fetch()``'s answer, cached for a day. A missing file is cached as ""; a failure
    isn't cached at all, so the next send asks again."""
    if cache is not None:
        hit = cache.get(CACHE_NS, key)
        if hit is not None:
            return hit.get("v")
    try:
        value = fetch()
    except NotThere:
        value = ""
    if cache is not None:
        cache.set(CACHE_NS, key, {"v": value})
    return value


def _prefix(base: str, cache, timeout: float) -> int | None:
    def fetch():
        return _read(base, "manifest.json", timeout)
    try:
        raw = _cached(cache, base + "manifest.json", fetch)
        m = json.loads(raw) if raw else {}
    except (OSError, ValueError, urllib.error.URLError):
        return None
    if not isinstance(m, dict) or m.get("format") != FORMAT:
        return None
    try:
        n = int(m.get("prefix"))
    except (TypeError, ValueError):
        return None
    return n if 1 <= n <= 8 else None


def listed(email: str, bases: list | None = None, cache=None, timeout: float = TIMEOUT):
    """The name of the first registry that lists ``email`` (its host, or folder name),
    or ``None``. Registries that can't be read are skipped (fail open)."""
    email = (email or "").strip().lower()
    if not email or "@" not in email:
        return None
    x = digest(email)
    for base in (registries() if bases is None else bases):
        base = base if base.endswith("/") else base + "/"
        n = _prefix(base, cache, timeout)
        if n is None:
            continue
        name = f"{x[:n]}.txt"
        try:
            bucket = _cached(cache, base + name, lambda b=base, f=name: _read(b, f, timeout))
        except (OSError, urllib.error.URLError):
            continue
        if x[n:] in {line.strip().lower() for line in (bucket or "").splitlines()}:
            return _label(base)
    return None


# --- publishing -------------------------------------------------------------------- #
def _own_hashes(db) -> set:
    out = set()
    for r in db.list_suppressed():
        if str(r.get("reason") or "") not in ASKED:
            continue
        key = str(r["email"])
        out.add(key[len("erased:"):] if key.startswith("erased:") else digest(key))
    return out


def _existing(folder: str) -> tuple:
    """Hashes already in a registry folder, and its prefix (``None`` if it has none)."""
    try:
        with open(os.path.join(folder, "manifest.json"), encoding="utf-8") as f:
            m = json.load(f)
        n = int(m.get("prefix"))
    except (OSError, ValueError, TypeError, AttributeError):
        return set(), None
    out = set()
    for name in os.listdir(folder):
        stem, ext = os.path.splitext(name)
        if ext != ".txt" or len(stem) != n:
            continue
        with open(os.path.join(folder, name), encoding="utf-8") as f:
            out.update(stem + line.strip().lower() for line in f if line.strip())
    return out, n


def pick_prefix(count: int) -> int:
    """Shorter prefixes tell the registry less about who's being checked; longer ones
    keep buckets small. Two hex characters (256 buckets) until buckets get big."""
    if count < 100_000:
        return 2
    if count < 4_000_000:
        return 3
    return 4


def publish(db, folder: str, prefix: int | None = None) -> dict:
    """Write (or merge into) a registry folder from this workspace's opt-outs. Entries
    already there are kept, so teammates can publish to the same folder."""
    folder = os.path.expanduser(folder)
    os.makedirs(folder, exist_ok=True)
    old, old_prefix = _existing(folder)
    hashes = old | _own_hashes(db)
    n = prefix or old_prefix or pick_prefix(len(hashes))
    buckets: dict = {}
    for x in hashes:
        buckets.setdefault(x[:n], []).append(x[n:])
    for name in os.listdir(folder):
        stem, ext = os.path.splitext(name)
        if ext == ".txt" and all(c in "0123456789abcdef" for c in stem):
            os.remove(os.path.join(folder, name))
    keys = [f"{i:0{n}x}" for i in range(16 ** n)] if n <= 2 else sorted(buckets)
    for k in keys:
        with open(os.path.join(folder, f"{k}.txt"), "w", encoding="utf-8") as f:
            f.write("".join(s + "\n" for s in sorted(buckets.get(k, []))))
    manifest = {"format": FORMAT, "prefix": n, "count": len(hashes),
                "updated": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                "spec": "https://github.com/Samyrrrrrr990/openleads/blob/main/docs/one-unsubscribe.md"}
    with open(os.path.join(folder, "manifest.json"), "w", encoding="utf-8") as f:
        json.dump(manifest, f, indent=2)
        f.write("\n")
    return {"folder": folder, "count": len(hashes), "added": len(hashes - old), "prefix": n}
