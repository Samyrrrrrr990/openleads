"""
Where your own email address is public, and how to close each place.

Lead finders (OpenLeads too) don't hack anything: they read commits, package registries,
key servers and contact pages. ``openleads exposed you@acme.com`` looks in the same
places for one address, yours, links each spot, and says how to take it down.

The address is sent to the services it asks about (GitHub, npm, Gravatar, two key
servers, Hacker News search); :data:`ASKS` is the list, and the command prints it. The
result stays on your computer.
"""
from __future__ import annotations

import hashlib
import re
import urllib.parse
from dataclasses import asdict, dataclass, field

ASKS = ("GitHub", "Gravatar", "keys.openpgp.org", "keyserver.ubuntu.com", "Hacker News search")


@dataclass
class Spot:
    place: str
    found: bool
    what: str = ""
    link: str = ""
    fix: str = ""
    error: str = ""          # the place didn't answer: neither found nor clear


@dataclass
class Exposure:
    email: str
    login: str = ""
    spots: list = field(default_factory=list)

    @property
    def found(self) -> list:
        return [s for s in self.spots if s.found]

    @property
    def unknown(self) -> list:
        return [s for s in self.spots if s.error]

    def to_dict(self) -> dict:
        return {"email": self.email, "login": self.login, "spots": [asdict(s) for s in self.spots]}


def _q(text: str) -> str:
    return urllib.parse.quote(text, safe="")


def _fetch(url: str, headers: dict | None = None) -> tuple:
    """``(status, body)``; 0 when there was no answer."""
    import urllib.error

    from openleads import _http
    from openleads.config import api_headers
    try:
        return 200, _http.request(url, headers={**api_headers(), **(headers or {})}, timeout=12, retries=1)
    except urllib.error.HTTPError as e:
        return e.code, ""
    except _http.FETCH_ERRORS:
        return 0, ""


def _json(got: tuple):
    import json
    try:
        return json.loads(got[1]) if got[0] == 200 else None
    except ValueError:
        return None


def _github(fetch, path: str) -> tuple:
    from openleads.config import github_token
    head = {"Accept": "application/vnd.github+json"}
    if github_token():
        head["Authorization"] = f"Bearer {github_token()}"
    return fetch(f"https://api.github.com/{path}", head)


_PRIVATE = ("GitHub, Settings, Emails: turn on \"Keep my email addresses private\" and \"Block command line "
            "pushes that expose my email\". Then set your git email to the noreply address shown there")


def commits(email: str, fetch) -> tuple:
    """``(Spot, login)``: public commits written with the address, and whose account they're on."""
    got = _github(fetch, f"search/commits?q=author-email:{_q(email)}&per_page=1")
    data = _json(got)
    spot = Spot("Public commits on GitHub", False)
    if data is None:
        spot.error = "GitHub's search limit was reached; try again in a minute" if got[0] in (403, 429) else "no answer"
        return spot, ""
    n = int(data.get("total_count") or 0)
    login = (((data.get("items") or [{}])[0] or {}).get("author") or {}).get("login") or "" if n else ""
    if n:
        spot.found = True
        spot.what = f"{n:,} public commit{'' if n == 1 else 's'} carr{'ies' if n == 1 else 'y'} it"
        spot.link = f"https://github.com/search?type=commits&q=author-email%3A{_q(email)}"
        spot.fix = (_PRIVATE + ". That covers new commits; old ones keep the address unless you rewrite "
                    "their history (git filter-repo --mailmap)")
    return spot, login


def profile(email: str, login: str, fetch) -> Spot:
    spot = Spot("GitHub profile", False)
    got = _github(fetch, f"users/{_q(login)}")
    data = _json(got)
    if data is None:
        spot.error = f"no GitHub user called {login}" if got[0] == 404 else "no answer"
    elif (data.get("email") or "").lower() == email:
        spot.found, spot.what = True, "shown on your profile"
        spot.link = f"https://github.com/{login}"
        spot.fix = "GitHub, Settings, Public profile: set Public email to \"Select a verified email to display\""
    return spot


def signing_key(email: str, login: str, fetch) -> Spot:
    spot = Spot("GitHub signing key", False)
    data = _json(_github(fetch, f"users/{_q(login)}/gpg_keys"))
    if data is None:
        spot.error = "no answer"
    elif any((e.get("email") or "").lower() == email for k in data for e in k.get("emails") or []):
        spot.found, spot.what = True, "in the public key GitHub serves for you"
        spot.link = f"https://github.com/{login}.gpg"
        spot.fix = "Add a key made for your noreply address, then remove this one in Settings, SSH and GPG keys"
    return spot


def gravatar(email: str, fetch) -> Spot:
    url = f"https://gravatar.com/{hashlib.md5(email.encode()).hexdigest()}.json"  # noqa: S324 (Gravatar's own scheme)
    got = fetch(url)
    spot = Spot("Gravatar", False)
    if got[0] not in (200, 404):
        spot.error = "no answer"
    data = _json(got) or {}
    entry = (data.get("entry") or [{}])[0] if isinstance(data, dict) else {}
    if entry:
        name = entry.get("displayName") or entry.get("preferredUsername") or "a profile"
        spot.found, spot.what = True, f"anyone with the address can look up {name}"
        spot.link = entry.get("profileUrl") or url[:-5]
        spot.fix = "gravatar.com, Profile, Privacy: hide the profile, or delete the account"
    return spot


def key_servers(email: str, fetch) -> list:
    a, b = Spot("keys.openpgp.org", False), Spot("Ubuntu key server", False)
    got = fetch(f"https://keys.openpgp.org/vks/v1/by-email/{_q(email)}")
    if got[0] == 200:
        a.found, a.what = True, "a public key is listed under it"
        a.link = f"https://keys.openpgp.org/search?q={_q(email)}"
        a.fix = "keys.openpgp.org/manage: ask for the link by email and remove the address"
    elif got[0] != 404:
        a.error = "no answer"
    got = fetch(f"https://keyserver.ubuntu.com/pks/lookup?op=index&options=mr&search={_q(email)}")
    if got[0] == 200 and email in urllib.parse.unquote(got[1]).lower():
        b.found, b.what = True, "a public key is listed under it"
        b.link = f"https://keyserver.ubuntu.com/pks/lookup?op=index&search={_q(email)}"
        b.fix = "This server doesn't delete keys. Publish a revocation, and use another address for the next key"
    elif got[0] not in (200, 404):
        b.error = "no answer"
    return [a, b]


def hacker_news(email: str, fetch) -> Spot:
    spot = Spot("Hacker News", False)
    got = fetch(f"https://hn.algolia.com/api/v1/search?hitsPerPage=20&query={_q(chr(34) + email + chr(34))}")
    data = _json(got)
    if data is None:
        spot.error = "no answer"
        return spot
    import html
    hits = [h for h in data.get("hits") or []
            if email in html.unescape((h.get("comment_text") or "") + (h.get("story_text") or "")).lower()]
    if hits:
        spot.found = True
        spot.what = f"written out in {len(hits)} post{'' if len(hits) == 1 else 's'}"
        spot.link = f"https://news.ycombinator.com/item?id={hits[0].get('objectID')}"
        spot.fix = "Posts can be edited for two hours; after that, ask hn@ycombinator.com"
    return spot


def website(email: str) -> Spot | None:
    """The address on its own domain's public pages; None for Gmail and the like."""
    from openleads.emails.groundtruth import site_pages
    from openleads.emails.permute import is_free_provider
    domain = email.split("@", 1)[1]
    if is_free_provider(domain):
        return None
    spot = Spot(f"Your website, {domain}", False)
    pages = site_pages(domain)
    if email in pages:
        spot.found, spot.what = True, f"on {domain}{pages[email]}"
        spot.link = f"https://{domain}{pages[email]}"
        spot.fix = "Use a shared address like hello@ or a contact form there"
    return spot


def look(email: str, login: str = "", fetch=None, site=website) -> Exposure:
    """Every place, found or clear. ``login`` is your GitHub name; without it, the account
    your commits are on is used."""
    from openleads._concurrency import gather
    email = (email or "").strip().lower()
    if not re.match(r"^[^@\s]+@[^@\s]+\.[a-z]{2,}$", email):
        raise ValueError(f"{email or 'that'} isn't an email address")
    fetch = fetch or _fetch
    first, grav, keys, hn, own = gather([
        lambda: commits(email, fetch), lambda: gravatar(email, fetch), lambda: key_servers(email, fetch),
        lambda: hacker_news(email, fetch), lambda: site(email)])
    spot, theirs = first or (Spot("Public commits on GitHub", False, error="no answer"), "")
    login = login or theirs
    out = Exposure(email, login, [spot])
    if login:
        out.spots += [s for s in gather([lambda: profile(email, login, fetch),
                                         lambda: signing_key(email, login, fetch)]) if s]
    out.spots += [s for s in [own, grav, *(keys or []), hn] if s]
    return out
