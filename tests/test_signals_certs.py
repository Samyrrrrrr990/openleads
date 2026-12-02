"""New-site signals: a workspace company's own domain gets a new name in the public
certificate logs (careers.acme.com, shop.acme.com, eu.acme.com)."""
from datetime import datetime, timedelta, timezone

import pytest

from openleads import signals
from openleads.signals import certs

T0 = 1_796_000_000.0
DAY = 86400.0


def iso(ts):
    return datetime.fromtimestamp(ts, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def cert(i, *names, at=T0 - 200 * DAY):
    return {"id": str(i), "dns_names": list(names), "not_before": iso(at)}


class Logs:
    """A fake Cert Spotter: pages of 100 by id, ``after=`` for what's newer."""

    def __init__(self, by_domain, limited=False):
        self.by_domain, self.limited, self.urls = by_domain, limited, []

    def __call__(self, url):
        self.urls.append(url)
        if self.limited:
            return 429, None
        from urllib.parse import parse_qs, urlparse
        q = parse_qs(urlparse(url).query)
        items = self.by_domain.get(q["domain"][0])
        if items is None:
            return 0, None
        after = int(q.get("after", ["0"])[0])
        newer = [c for c in items if int(c["id"]) > after]
        return 200, newer[:certs.PAGE]


@pytest.fixture()
def db(tmp_path, monkeypatch):
    monkeypatch.setenv("OPENLEADS_HOME", str(tmp_path))
    from openleads.db import DB
    d = DB(path=str(tmp_path / "ol.db"))
    for dom in ("acme.com", "beta.io", "gamma.dev"):
        d.execute("INSERT INTO accounts (domain, name) VALUES (?, ?)",
                  (dom, dom.split(".")[0].title()))
    yield d
    d.close()


@pytest.mark.parametrize("sub,kept,hint", [
    ("careers", True, "a careers site"),
    ("jobs", True, "a careers site"),
    ("shop", True, "a shop"),
    ("eu", True, "an EU site"),
    ("de", True, "a German site"),
    ("status", True, "a status page"),
    ("docs", True, "docs"),
    ("airlines", True, ""),
    ("agents.eu", True, ""),
    ("www", False, ""),
    ("mta-sts", False, ""),
    ("email.mg", False, ""),
    ("internal-cf", False, ""),
    ("staging", False, ""),
    ("app-static-prod", False, ""),
    ("71ffda41", False, ""),
    ("pr-1234", False, ""),
    ("a1b2c3d4e5", False, ""),
])
def test_which_names_mean_something(sub, kept, hint):
    assert (not certs.noise(sub)) is kept
    if kept:
        assert certs.hint(sub) == hint


def test_names_under_the_company_domain_only():
    got = certs.names_of([cert(1, "*.acme.com", "careers.acme.com", "acme.com",
                               "careers.acme.io", "71ffda41.sni.cloudflaressl.com",
                               "*.eu.acme.com", "notacme.com")], "acme.com")
    assert sorted(got) == ["careers.acme.com", "eu.acme.com"]


def test_the_first_look_is_a_baseline_across_pages(db):
    many = [cert(i, f"svc{i}.acme.com") for i in range(1, 101)] + \
           [cert(101, "careers.acme.com"), cert(102, "shop.acme.com")]
    logs = Logs({"acme.com": many})
    out = certs.check(db, fetch=logs, domains=["acme.com"], now=T0)
    assert out["signals"] == 0 and out["checked"] == 1 and out["queries"] == 2
    st = db.kv_get(certs.STATE + "acme.com")
    assert st["done"] and st["after"] == "102" and "careers.acme.com" in st["names"]


def test_a_new_name_later_is_a_signal_with_its_evidence(db):
    items = [cert(1, "acme.com", "www.acme.com", "app.acme.com")]
    logs = Logs({"acme.com": items})
    certs.check(db, fetch=logs, domains=["acme.com"], now=T0)
    items += [cert(2, "app.acme.com", at=T0 + DAY),                 # a renewal: not new
              cert(3, "careers.acme.com", "*.careers.acme.com", at=T0 + DAY),
              cert(4, "staging-2.acme.com", at=T0 + DAY)]           # noise
    out = certs.check(db, fetch=logs, domains=["acme.com"], now=T0 + 8 * DAY)
    assert out["signals"] == 1
    [s] = signals.recent(db)
    assert s["kind"] == "launch" and s["title"] == "Set up careers.acme.com, a careers site"
    assert s["evidence"] == "https://crt.sh/?q=careers.acme.com"
    assert s["detail"]["names"][0] == {"name": "careers.acme.com", "hint": "a careers site",
                                       "since": iso(T0 + DAY)[:10]}
    assert "after=4" in logs.urls[-1] or "after=1" in logs.urls[-1]
    again = certs.check(db, fetch=logs, domains=["acme.com"], now=T0 + 16 * DAY)
    assert again["signals"] == 0


def test_an_old_certificate_is_not_news(db):
    items = [cert(1, "acme.com")]
    logs = Logs({"acme.com": items})
    certs.check(db, fetch=logs, domains=["acme.com"], now=T0)
    items.append(cert(2, "legacy-portal.acme.com", at=T0 - 90 * DAY))
    assert certs.check(db, fetch=logs, domains=["acme.com"], now=T0 + 8 * DAY)["signals"] == 0


def test_several_names_make_one_signal(db):
    items = [cert(1, "acme.com")]
    logs = Logs({"acme.com": items})
    certs.check(db, fetch=logs, domains=["acme.com"], now=T0)
    items += [cert(2, "shop.acme.com", at=T0 + DAY), cert(3, "eu.acme.com", at=T0 + DAY),
              cert(4, "airlines.acme.com", at=T0 + DAY)]
    certs.check(db, fetch=logs, domains=["acme.com"], now=T0 + 8 * DAY)
    [s] = signals.recent(db)
    # Names with a known meaning lead: a shop and an EU site say more than "airlines".
    assert s["title"] == "Set up 3 new sites: eu.acme.com, shop.acme.com and 1 more"
    assert s["detail"]["count"] == 3


def test_the_free_limit_stops_the_run_and_it_carries_on_later(db):
    logs = Logs({}, limited=True)
    out = certs.check(db, fetch=logs, now=T0)
    assert out["limited"] is True and out["checked"] == 0 and len(logs.urls) == 1


def test_a_run_checks_the_least_recently_checked_first_within_its_budget(db):
    logs = Logs({d: [cert(1, d)] for d in ("acme.com", "beta.io", "gamma.dev")})
    out = certs.check(db, fetch=logs, now=T0, budget=2)
    assert out["checked"] == 2
    out = certs.check(db, fetch=logs, now=T0 + 3600, budget=2)
    assert out["checked"] == 1                                     # only gamma was due
    assert "gamma.dev" in logs.urls[-1]


def test_unreachable_is_counted_not_fatal(db):
    out = certs.check(db, fetch=Logs({}), domains=["acme.com"], now=T0)
    assert out["unreachable"] == 1 and out["signals"] == 0


def test_the_scheduler_checks_hourly_and_can_be_turned_off(db, monkeypatch, set_setting):
    from openleads.automate import scheduler
    calls = []
    monkeypatch.setattr(certs, "check", lambda db, **kw: calls.append(kw) or {"checked": 0})
    t0 = datetime(2026, 12, 2, 9, 0)
    assert scheduler.certs_step(db, now=t0) == {"checked": 0}
    assert scheduler.certs_step(db, now=t0 + timedelta(minutes=20)) is None
    assert scheduler.certs_step(db, now=t0 + timedelta(minutes=61)) == {"checked": 0}
    set_setting("signals_launch", "false")
    assert scheduler.certs_step(db, now=t0 + timedelta(hours=5)) is None


def test_the_email_opens_with_the_new_site(db):
    from openleads.automate.workflow.nodes import signal_fields, signal_phrase
    from openleads.outreach import compose
    detail = {"names": [{"name": "careers.acme.com", "hint": "a careers site", "since": "2026-12-01"}]}
    row = {"kind": "launch", "title": "Set up careers.acme.com, a careers site"}
    assert signal_phrase("launch", detail) == "you just set up careers.acme.com"
    lead = {"email": "ada@acme.com", "first_name": "Ada", "organization": "Acme",
            "domain": "acme.com", **signal_fields(row, detail)}
    d = compose.draft(lead)
    assert "careers.acme.com" in d.body


@pytest.mark.parametrize("text,params,said", [
    ("when a company sets up a new site, write an email",
     {"kind": "launch"}, "when a company sets up a new site"),
    ("when a company launches a new site for careers, create a task",
     {"kind": "launch", "match": "careers"}, "when a company sets up a new careers site"),
])
def test_workflows_can_start_from_a_new_site(text, params, said):
    from openleads.automate.workflow import describe
    trig, words = describe._signal_trigger(text)
    assert trig["params"] == params and words == said


def test_a_workflow_signal_trigger_matches_the_hint(db):
    from openleads.automate.workflow.nodes import _signal_text
    detail = {"names": [{"name": "careers.acme.com", "hint": "a careers site"}]}
    assert "careers" in _signal_text({"title": "Set up careers.acme.com"}, detail)


def test_the_cli(db, monkeypatch, capsys):
    from openleads import cli
    items = [cert(1, "acme.com")]
    logs = Logs({"acme.com": items})
    monkeypatch.setattr(certs, "_fetch", logs)
    monkeypatch.setattr("openleads.db.db_path", lambda: db.path)
    assert cli.main(["signals", "new-sites", "acme.com"]) == 0
    assert "1 looked at for the first time" in capsys.readouterr().out
    items.append(cert(2, "careers.acme.com", at=datetime.now().timestamp() - DAY))
    assert cli.main(["signals", "new-sites", "acme.com"]) == 0
    out = capsys.readouterr().out
    assert "1 set up new site" in out and "Set up careers.acme.com, a careers site" in out


def test_a_first_look_that_did_not_finish_carries_on_next_run(db):
    many = [cert(i, f"svc{i}.acme.com") for i in range(1, 251)]
    logs = Logs({"acme.com": many, "beta.io": [cert(1, "beta.io")], "gamma.dev": [cert(1, "gamma.dev")]})
    out = certs.check(db, fetch=logs, now=T0, budget=2)
    assert out["checked"] == 0 and not db.kv_get(certs.STATE + "acme.com").get("done")
    out = certs.check(db, fetch=logs, now=T0 + 3600, budget=2)   # an hour later, not a week
    assert out["checked"] == 2 and db.kv_get(certs.STATE + "acme.com")["done"]


def test_a_huge_domain_stops_its_first_look(db, monkeypatch):
    monkeypatch.setattr(certs, "FIRST_PAGES", 2)
    many = [cert(i, f"svc{i}.acme.com") for i in range(1, 501)]
    out = certs.check(db, fetch=Logs({"acme.com": many}), domains=["acme.com"], now=T0)
    assert out["queries"] == 2 and out["checked"] == 1
