"""One Unsubscribe: a shared opt-out list as static files, checked like Have I Been Pwned
checks passwords (a hash prefix goes out, a bucket comes back, the match is local)."""
import hashlib
import json

import pytest

from openleads.db import DB
from openleads.models import Draft
from openleads.outreach import glassbox, sender
from openleads.outreach import optout as oo


def h(email):
    return hashlib.sha256(email.strip().lower().encode()).hexdigest()


@pytest.fixture
def db(tmp_path, monkeypatch):
    monkeypatch.setenv("OPENLEADS_HOME", str(tmp_path))
    d = DB(path=str(tmp_path / "ol.db"))
    yield d
    d.close()


@pytest.fixture
def web(monkeypatch):
    """A registry at https://optout.example/list/ serving FILES; DOWN makes it time out."""
    state = {"files": {}, "down": False, "asked": []}

    def fake(url, timeout):
        state["asked"].append(url)
        if state["down"]:
            raise OSError("timed out")
        if url in state["files"]:
            return state["files"][url]
        raise oo.NotThere("HTTP 404")
    monkeypatch.setattr(oo, "_open", fake)
    return state


BASE = "https://optout.example/list/"


def _serve(web, emails, prefix=2):
    web["files"][BASE + "manifest.json"] = json.dumps({"format": oo.FORMAT, "prefix": prefix})
    buckets: dict = {}
    for e in emails:
        x = h(e)
        buckets.setdefault(x[:prefix], []).append(x[prefix:])
    for k, v in buckets.items():
        web["files"][f"{BASE}{k}.txt"] = "\n".join(v) + "\n"


def test_a_listed_address_is_found_and_only_its_prefix_leaves(web):
    _serve(web, ["jane@acme.example"])
    assert oo.listed("Jane@Acme.example ", [BASE]) == "optout.example"
    asked = [u for u in web["asked"] if not u.endswith("manifest.json")]
    assert asked == [f"{BASE}{h('jane@acme.example')[:2]}.txt"]       # the prefix, nothing more
    assert "jane" not in "".join(web["asked"])
    assert oo.listed("ann@acme.example", [BASE]) is None


def test_an_empty_bucket_is_a_404(web):
    _serve(web, [])
    assert oo.listed("ann@acme.example", [BASE]) is None


def test_a_registry_that_cant_be_reached_fails_open(web):
    web["down"] = True
    assert oo.listed("jane@acme.example", [BASE]) is None


def test_a_bad_manifest_is_ignored(web):
    web["files"][BASE + "manifest.json"] = "<html>nope</html>"
    assert oo.listed("jane@acme.example", [BASE]) is None


def test_answers_are_cached(web, tmp_path):
    from openleads.cache.store import Cache
    _serve(web, ["jane@acme.example"])
    cache = Cache(path=tmp_path / "c.db")
    assert oo.listed("jane@acme.example", [BASE], cache=cache)
    n = len(web["asked"])
    assert oo.listed("jane@acme.example", [BASE], cache=cache)
    assert oo.listed("bob@acme.example", [BASE], cache=cache) is None
    assert len(web["asked"]) <= n + 1                  # the manifest isn't asked for again
    cache.close()


def test_registries_come_from_settings(set_setting):
    assert oo.registries() == []
    set_setting("optout_lists", "https://a.example/optout, https://b.example/x/\n/srv/optout")
    assert oo.registries() == ["https://a.example/optout/", "https://b.example/x/", "/srv/optout/"]


def test_http_registries_are_refused(set_setting):
    set_setting("optout_lists", "http://a.example/optout")
    assert oo.registries() == []


# --- publishing ------------------------------------------------------------------------- #
def test_publish_builds_a_registry_from_your_opt_outs(db, tmp_path):
    db.suppress("jane@acme.example", "asked to unsubscribe")
    db.suppress("bounce@acme.example", "bounced")              # a bounce isn't an opt-out
    glassbox.erase(db, "ann@acme.example")                    # only a hash is left: still works
    out = tmp_path / "optout"
    res = oo.publish(db, str(out))
    assert res["count"] == 2 and res["prefix"] == 2
    manifest = json.loads((out / "manifest.json").read_text())
    assert manifest["format"] == oo.FORMAT and manifest["count"] == 2
    assert len(list(out.glob("*.txt"))) == 256                 # every bucket exists
    text = "".join(p.read_text() for p in out.glob("*.txt"))
    assert "jane" not in text and "bounce" not in text
    # And a sender reading that folder finds both, and not the bounce.
    assert oo.listed("jane@acme.example", [str(out)]) == "optout"
    assert oo.listed("ann@acme.example", [str(out)]) == "optout"
    assert oo.listed("bounce@acme.example", [str(out)]) is None


def test_publish_merges_with_what_is_already_there(db, tmp_path):
    out = tmp_path / "optout"
    db.suppress("jane@acme.example", "asked to unsubscribe")
    oo.publish(db, str(out))
    db2 = DB(path=str(tmp_path / "other.db"))
    db2.suppress("bob@beta.example", "asked to unsubscribe")
    assert oo.publish(db2, str(out))["count"] == 2              # a teammate adds theirs
    db2.close()
    assert oo.listed("jane@acme.example", [str(out)]) and oo.listed("bob@beta.example", [str(out)])


# --- sending ------------------------------------------------------------------------------- #
def test_the_sender_skips_anyone_on_a_shared_list(db, web, set_setting):
    _serve(web, ["jane@acme.example"])
    set_setting("optout_lists", BASE)
    db.upsert_lead({"email": "jane@acme.example", "first_name": "Jane", "tier": "safe"})
    db.upsert_lead({"email": "bob@acme.example", "first_name": "Bob", "tier": "safe"})
    res = sender.send_drafts([Draft(email="jane@acme.example", subject="Hi", body="Hello"),
                              Draft(email="bob@acme.example", subject="Hi", body="Hello")],
                             dry_run=True, db=db)
    assert [r.status for r in res] == ["skipped", "preview"]
    assert res[0].detail == "suppressed: on the shared opt-out list at optout.example"


def test_the_optout_commands(tmp_path, monkeypatch, capsys):
    from openleads import cli
    monkeypatch.setenv("OPENLEADS_HOME", str(tmp_path))
    d = DB()
    d.suppress("jane@acme.example", "asked to unsubscribe")
    d.close()
    folder = tmp_path / "optout"
    assert cli.main(["optout", "publish", str(folder)], _tips=False) == 0
    assert "Published 1 opt-outs" in capsys.readouterr().out
    assert cli.main(["optout", "check", "jane@acme.example", "--list", str(folder)],
                    _tips=False) == 1
    assert "is on the opt-out list at optout" in capsys.readouterr().out
    assert cli.main(["optout", "check", "bob@acme.example", "--list", str(folder)],
                    _tips=False) == 0
    assert cli.main(["optout", "check", "bob@acme.example"], _tips=False) == 2
