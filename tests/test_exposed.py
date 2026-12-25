"""openleads exposed: where your own address is public (no network)."""
import hashlib
import json

import pytest

from openleads import cli, cli_exposed, exposed

ME = "ada@acme.com"
HASH = hashlib.md5(ME.encode()).hexdigest()


def web(pages, default=(404, "")):
    def fetch(url, headers=None):
        return next(((200, v if isinstance(v, str) else json.dumps(v)) if not isinstance(v, int) else (v, "")
                     for k, v in pages.items() if k in url), default)
    return fetch


ALL = {"search/commits": {"total_count": 1204, "items": [{"author": {"login": "ada"}}]},
       "users/ada/gpg_keys": [{"emails": [{"email": "Ada@acme.com"}]}], "users/ada": {"email": ME},
       HASH: {"entry": [{"displayName": "Ada L", "profileUrl": "https://gravatar.com/ada"}]},
       "keys.openpgp.org": "-----BEGIN", "keyserver.ubuntu.com": f"uid:Ada <{ME}>",
       "hn.algolia.com": {"hits": [{"objectID": "7", "comment_text": "mail me: ada@acme.com"},
                                   {"objectID": "8", "comment_text": "ada at acme"}]}}


def clear_site(email):
    return exposed.Spot("Your website, acme.com", False)


def test_every_place_found_has_a_link_and_a_fix():
    ex = exposed.look(ME.upper(), fetch=web(ALL), site=clear_site)
    assert ex.login == "ada" and [s.place for s in ex.found] == [
        "Public commits on GitHub", "GitHub profile", "GitHub signing key", "Gravatar", "keys.openpgp.org",
        "Ubuntu key server", "Hacker News"]
    assert all(s.link.startswith("https://") and s.fix and s.what for s in ex.found)
    assert "1,204 public commits carry it" in ex.found[0].what and "1 post" in ex.found[-1].what


def test_nothing_found_is_clear():
    ex = exposed.look(ME, fetch=web({"search/commits": {"total_count": 0}, "hn.algolia": {"hits": []}}), site=clear_site)
    assert not ex.found and not ex.unknown and ex.login == ""


def test_no_answer_is_not_clear():
    ex = exposed.look(ME, fetch=web({"search/commits": 403}, default=(0, "")), site=clear_site)
    assert not ex.found and {s.place for s in ex.unknown} == {
        "Public commits on GitHub", "Gravatar", "keys.openpgp.org", "Ubuntu key server", "Hacker News"}
    assert "limit" in ex.unknown[0].error


def test_your_own_website(monkeypatch):
    monkeypatch.setattr("openleads.emails.groundtruth.site_pages", lambda d, **k: {ME: "/contact"})
    assert exposed.website(ME).link == "https://acme.com/contact"
    assert exposed.website("ada@gmail.com") is None


def test_the_command(monkeypatch, capsys):
    monkeypatch.setattr(exposed, "_fetch", web(ALL))
    monkeypatch.setattr("openleads.emails.groundtruth.site_pages", lambda d, **k: {})
    assert cli.main(["exposed", ME]) == 0
    out = capsys.readouterr().out
    assert "public in 7 places" in out and "Fix: GitHub, Settings, Emails" in out and "Clear: Your website" in out
    assert cli.main(["exposed", "nope"]) == 2


@pytest.mark.parametrize("address, code", [("", 2), ("1+ada@users.noreply.github.com", 0)])
def test_the_git_address(monkeypatch, address, code):
    monkeypatch.setattr(cli_exposed, "git_email", lambda: address)
    assert cli.main(["exposed"]) == code
