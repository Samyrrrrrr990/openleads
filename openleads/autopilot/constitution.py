"""
The constitution: what OpenLeads may send, whoever asks.

``~/.openleads/constitution.toml`` holds limits the engine checks in the send path,
before every email, underneath any person, schedule, workflow or AI agent that asked
for it. A prompt can be talked out of anything; this can't:

* ``[budget] emails_per_day``: every real send, from everyone, together.
* ``[who] fit_grade_at_least`` and ``countries``: who a first email may go to.
* ``[what] never_say``: whole phrases that hold an email, in any case.
* ``[escalate] replies_mentioning``: a reply with one of these hands the conversation
  to a person, and nothing more goes to them until the reply is marked handled.
* ``[autonomy]``: whether unattended first emails wait for approval, earned from the
  record and lost on a complaint (see :mod:`openleads.autopilot.autonomy`).
* ``[agents]``: which kinds of MCP tool an AI agent may use, per agent name (see
  :mod:`openleads.autopilot.scopes`).

No file means no limits beyond the usual ones (warm-up, suppression, outreach.txt).
A file with a mistake in it holds every email, previews included, until it's fixed,
so a typo can never quietly remove a limit.
"""
from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass
from pathlib import Path

from openleads.autopilot import toml_lite

FILE = "constitution.toml"
GRADES = ("A", "B", "C", "D")
SEEN = "constitution_sha"
SECTIONS = {
    "budget": ("emails_per_day",),
    "who": ("fit_grade_at_least", "countries"),
    "what": ("never_say",),
    "escalate": ("replies_mentioning",),
    "autonomy": ("start", "earn_after", "lose_on"),
    "agents": (),                    # any agent name: checked in scopes.parse
}
_EARN = {"sends": 200, "bounce_rate_below": 0.02, "complaints": 0}

STARTER = """\
# constitution.toml: what OpenLeads may send, whoever asks.
#
# OpenLeads checks this file before every email: yours, a schedule's, a workflow's or
# an AI agent's. An agent can propose anything; it can only send what this allows.
# A mistake in this file stops all sending until it's fixed, so a typo can never
# quietly remove a limit. See what's in force with: openleads constitution
#
# Every rule is optional: delete a line to drop that limit.

[budget]
emails_per_day = 40                   # every email sent, from everyone, together

[who]
# Who a first email may go to: people who haven't replied and aren't customers.
fit_grade_at_least = "B"              # A, B, C or D (Settings > ICP scoring sets fit)
# countries = ["US", "CA", "GB"]      # two-letter codes; an unknown country is held

[what]
never_say = ["guarantee", "risk-free", "act now"]   # whole phrases, any case

[escalate]
# A reply that mentions one of these goes to a person: nothing more is sent to them
# until you mark the reply handled.
replies_mentioning = ["price", "pricing", "contract", "legal", "lawyer", "complaint"]

[autonomy]
# First emails from schedules, workflows and sequences wait in Today for your approval
# until the record below is earned; then they send on their own, inside the budget.
# A complaint (a reply calling an email spam or unsolicited) takes that back.
start = "propose"                     # or "send" to trust it from the first day
earn_after = { sends = 200, bounce_rate_below = 0.02, complaints = 0 }
lose_on = { complaints = 1 }

[agents]
# What an AI agent connected over MCP may use: read, find, draft, workspace, send.
# Tools outside its list are hidden from it and refused. Give an agent its own list
# by starting it with `openleads mcp --as NAME` in the MCP client's settings.
default = ["read", "find", "draft", "workspace", "send"]
# researcher = ["read", "find"]
"""

_NAMES = {
    "united states": "US", "united states of america": "US", "usa": "US", "america": "US",
    "canada": "CA", "united kingdom": "GB", "uk": "GB", "great britain": "GB",
    "britain": "GB", "england": "GB", "scotland": "GB", "wales": "GB",
    "northern ireland": "GB", "ireland": "IE", "germany": "DE", "deutschland": "DE",
    "france": "FR", "spain": "ES", "españa": "ES", "italy": "IT", "italia": "IT",
    "netherlands": "NL", "the netherlands": "NL", "holland": "NL", "belgium": "BE",
    "switzerland": "CH", "austria": "AT", "sweden": "SE", "norway": "NO", "denmark": "DK",
    "finland": "FI", "iceland": "IS", "portugal": "PT", "poland": "PL",
    "czech republic": "CZ", "czechia": "CZ", "hungary": "HU", "romania": "RO",
    "bulgaria": "BG", "greece": "GR", "turkey": "TR", "türkiye": "TR", "ukraine": "UA",
    "estonia": "EE", "latvia": "LV", "lithuania": "LT", "luxembourg": "LU",
    "croatia": "HR", "slovenia": "SI", "slovakia": "SK", "serbia": "RS", "cyprus": "CY",
    "malta": "MT", "australia": "AU", "new zealand": "NZ", "india": "IN",
    "singapore": "SG", "japan": "JP", "china": "CN", "hong kong": "HK", "taiwan": "TW",
    "south korea": "KR", "korea": "KR", "israel": "IL", "united arab emirates": "AE",
    "uae": "AE", "saudi arabia": "SA", "qatar": "QA", "south africa": "ZA",
    "nigeria": "NG", "kenya": "KE", "egypt": "EG", "brazil": "BR", "mexico": "MX",
    "argentina": "AR", "chile": "CL", "colombia": "CO", "peru": "PE",
    "philippines": "PH", "indonesia": "ID", "malaysia": "MY", "thailand": "TH",
    "vietnam": "VN", "viet nam": "VN", "pakistan": "PK", "bangladesh": "BD",
    "russia": "RU",
}


def country_code(value: str) -> str:
    """``"United States"``, ``"us"`` or ``"US"`` -> ``"US"``; ``""`` if unknown."""
    v = (value or "").strip()
    if len(v) == 2 and v.isalpha():
        return v.upper()
    return _NAMES.get(v.lower(), "")


def mentions(text: str, phrases) -> list:
    """The phrases in ``text`` as whole words, in any case."""
    low = (text or "").lower().replace("’", "'")
    return [p for p in phrases if re.search(r"(?<!\w)" + re.escape(p) + r"(?!\w)", low)]


@dataclass
class Rules:
    emails_per_day: int | None = None
    fit_grade: str = ""
    countries: tuple = ()
    never_say: tuple = ()
    escalate: tuple = ()
    autonomy: dict | None = None     # start, sends, bounce_rate_below, complaints, lose_complaints
    agents: dict | None = None       # {name: ("read", ...)}; None: an agent may use every tool
    error: str = ""                  # set: the file has a mistake and everything holds
    sha: str = ""
    text: str = ""
    path: str = ""

    def as_dict(self) -> dict:
        return {"emails_per_day": self.emails_per_day, "fit_grade_at_least": self.fit_grade,
                "countries": list(self.countries), "never_say": list(self.never_say),
                "replies_mentioning": list(self.escalate),
                **({"autonomy": dict(self.autonomy)} if self.autonomy else {}),
                **({"agents": {k: list(v) for k, v in self.agents.items()}}
                   if self.agents is not None else {})}

    def plain(self) -> list:
        """The rules in plain words, for people and agents."""
        if self.error:
            return [f"Nothing sends until constitution.toml is fixed: {self.error}"]
        out = []
        if self.emails_per_day is not None:
            out.append(f"At most {self.emails_per_day} emails a day, from everyone and "
                       "everything together.")
        if self.fit_grade:
            out.append(f"First emails only to people with fit grade {self.fit_grade} or better.")
        if self.countries:
            out.append(f"First emails only to people in {', '.join(self.countries)}.")
        if self.never_say:
            out.append("Never sends an email that says " + _quoted(self.never_say) + ".")
        if self.escalate:
            out.append("A reply that mentions " + _quoted(self.escalate) + " goes to a "
                       "person, and nothing more is sent to them until it's handled.")
        if self.autonomy:
            a = self.autonomy
            lose = f"{a['lose_complaints']} complaint{'' if a['lose_complaints'] == 1 else 's'}"
            bar = (f"{a['sends']} sends with under {a['bounce_rate_below'] * 100:g}% bounced and "
                   + ("no complaints" if a["complaints"] == 0
                      else f"at most {a['complaints']} complaints"))
            if a["start"] == "propose":
                out.append("First emails from schedules, workflows and sequences wait for your "
                           f"approval until {bar} earn sending on their own; {lose} takes "
                           "that back.")
            else:
                out.append("First emails from schedules, workflows and sequences send without "
                           f"approval until {lose}; then they wait until {bar} earn it back.")
        if self.agents is not None:
            from openleads.autopilot import scopes
            out += scopes.plain(self.agents)
        return out or ["The file sets no limits yet."]

    def budget_left(self, db) -> int | None:
        if self.error:
            return 0
        if self.emails_per_day is None:
            return None
        return max(0, self.emails_per_day - db.sent_today())

    def hold_reason(self, db, email: str, subject: str, body: str, lead: dict | None) -> str:
        """Why this email can't go, or ``""``. Budget is counted by the sender."""
        from openleads.outreach.outreach_txt import is_cold
        from openleads.workspace.scoring import grade
        if self.error:
            return ("constitution.toml has a mistake, so nothing sends until it's fixed "
                    f"({self.error})")
        if self.escalate:
            words = escalated(db, email)
            if words:
                return (f'escalated: their reply mentions "{words[0]}", so a person answers '
                        "this one (mark the reply handled to release it)")
        said = mentions(f"{subject}\n{body}", self.never_say)
        if said:
            return f"says \"{said[0]}\", which is on the constitution's never_say list"
        if not is_cold(lead):
            return ""
        lead = lead or {}
        if self.fit_grade:
            g = grade(int(lead.get("fit_score") or 0))
            if GRADES.index(g) > GRADES.index(self.fit_grade):
                return (f"fit grade {g}, and the constitution sends first emails only to "
                        f"{self.fit_grade} or better")
        if self.countries:
            raw = (lead.get("country") or "").strip()
            allowed = ", ".join(self.countries)
            if not raw:
                return f"country unknown, and the constitution only allows {allowed}"
            if country_code(raw) not in self.countries:
                return f"{raw} isn't one of the countries the constitution allows ({allowed})"
        return ""


def _quoted(items) -> str:
    q = [f'"{x}"' for x in items]
    return q[0] if len(q) == 1 else ", ".join(q[:-1]) + " or " + q[-1]


def path() -> Path:
    from openleads.config import home
    return home() / FILE


def load(where=None) -> Rules | None:
    """The rules in force, ``None`` without a file, or :class:`Rules` with ``error``."""
    p = Path(where) if where else path()
    try:
        raw = p.read_bytes()
    except FileNotFoundError:
        return None
    except OSError as e:
        return Rules(error=f"it can't be read ({e.strerror or e})", path=str(p))
    sha = hashlib.sha256(raw).hexdigest()
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError:
        return Rules(error="it isn't UTF-8 text", sha=sha, path=str(p))
    try:
        rules = _rules(toml_lite.parse(text))
    except ValueError as e:                         # TOMLError is a ValueError too
        rules = Rules(error=str(e))
    rules.sha, rules.text, rules.path = sha, text, str(p)
    return rules


def _phrases(section: str, key: str, value) -> tuple:
    if not isinstance(value, list) or not all(isinstance(x, str) for x in value):
        raise ValueError(f'[{section}] {key} should be a list of phrases, like ["guarantee"]')
    out = set()
    for x in value:
        x = " ".join(x.lower().replace("’", "'").split())
        if not x:
            raise ValueError(f"[{section}] {key} has an empty phrase")
        out.add(x)
    return tuple(sorted(out))


def _rules(data: dict) -> Rules:
    for name, value in data.items():
        if not isinstance(value, dict):
            raise ValueError(f"{name} needs to be inside a section like [budget]")
        if name not in SECTIONS:
            raise ValueError(f"[{name}] isn't a section the constitution knows yet; it knows "
                             "[budget], [who], [what], [escalate], [autonomy] and [agents]")
        if name == "agents":
            continue
        for key in value:
            if key not in SECTIONS[name]:
                raise ValueError(f"[{name}] {key} isn't a rule the constitution knows; "
                                 f"[{name}] can hold {', '.join(SECTIONS[name])}")
    r = Rules()
    budget, who = data.get("budget", {}), data.get("who", {})
    if "emails_per_day" in budget:
        n = budget["emails_per_day"]
        if isinstance(n, bool) or not isinstance(n, int):
            raise ValueError("[budget] emails_per_day should be a whole number, like 40")
        if n < 0:
            raise ValueError("[budget] emails_per_day should be 0 or more")
        r.emails_per_day = n
    if "fit_grade_at_least" in who:
        g = who["fit_grade_at_least"]
        if not isinstance(g, str) or g.strip().upper() not in GRADES:
            raise ValueError("[who] fit_grade_at_least should be A, B, C or D")
        r.fit_grade = g.strip().upper()
    if "countries" in who:
        names = who["countries"]
        if not isinstance(names, list) or not all(isinstance(x, str) for x in names):
            raise ValueError('[who] countries should be a list, like ["US", "GB"]')
        if not names:
            raise ValueError("[who] countries is empty, which would hold every first email; "
                             "delete the line to allow any country")
        codes = set()
        for x in names:
            code = country_code(x)
            if not code:
                raise ValueError(f'[who] countries: "{x}" isn\'t a country this knows; use '
                                 'its two-letter code, like "DE"')
            codes.add(code)
        r.countries = tuple(sorted(codes))
    if "never_say" in data.get("what", {}):
        r.never_say = _phrases("what", "never_say", data["what"]["never_say"])
    if "replies_mentioning" in data.get("escalate", {}):
        r.escalate = _phrases("escalate", "replies_mentioning",
                              data["escalate"]["replies_mentioning"])
    if "autonomy" in data:
        r.autonomy = _autonomy(data["autonomy"])
    if "agents" in data:
        from openleads.autopilot import scopes
        r.agents = scopes.parse(data["agents"])
    return r


def _whole(key: str, value, least: int) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise ValueError(f"[autonomy] {key} should be a whole number")
    if value < least:
        raise ValueError(f"[autonomy] {key} should be {least} or more")
    return value


def _autonomy(sec: dict) -> dict:
    start = sec.get("start", "propose")
    if start not in ("propose", "send"):
        raise ValueError('[autonomy] start should be "propose" or "send"')
    out = {"start": start, **_EARN, "lose_complaints": 1}
    earn = sec.get("earn_after", {})
    if not isinstance(earn, dict):
        raise ValueError("[autonomy] earn_after should look like { sends = 200, "
                         "bounce_rate_below = 0.02, complaints = 0 }")
    for key, value in earn.items():
        if key not in _EARN:
            raise ValueError(f"[autonomy] {key} isn't something earn_after knows; earn_after can "
                             "hold sends, bounce_rate_below and complaints")
        if key == "bounce_rate_below":
            if isinstance(value, bool) or not isinstance(value, (int, float)) \
                    or not 0 < value <= 1:
                raise ValueError("[autonomy] bounce_rate_below should be a share between 0 and "
                                 "1, like 0.02 for 2%")
            out[key] = float(value)
        else:
            out[key] = _whole(f"earn_after {key}" if key != "sends" else "sends", value, 0)
    lose = sec.get("lose_on", {})
    if not isinstance(lose, dict) or any(k != "complaints" for k in lose):
        raise ValueError("[autonomy] lose_on can hold complaints, like { complaints = 1 }")
    if "complaints" in lose:
        out["lose_complaints"] = _whole("lose_on complaints", lose["complaints"], 1)
    return out


# --- escalation ------------------------------------------------------------------------- #
def escalations(subject: str, body: str) -> list:
    """The escalation words in a reply (its new text), if the constitution has any."""
    r = load()
    if r is None or r.error or not r.escalate:
        return []
    return mentions(f"{subject}\n{body}", r.escalate)


def escalated(db, email: str) -> list:
    """The words that escalated ``email``'s latest reply, until it's handled."""
    email = (email or "").strip().lower()
    row = db.query_one("SELECT data, ts FROM activity WHERE ref_type='contact' AND ref=? "
                       "AND kind='reply' ORDER BY ts DESC, id DESC LIMIT 1", (email,))
    if not row:
        return []
    try:
        words = json.loads(row["data"] or "{}").get("escalated") or []
    except ValueError:
        return []
    if words and db.scalar("SELECT 1 FROM activity WHERE ref_type='contact' AND ref=? AND "
                           "kind IN ('reply_done', 'you_replied') AND ts >= ?",
                           (email, row["ts"])):
        return []
    return list(words)


# --- the record ------------------------------------------------------------------------- #
def note_version(db, rules: Rules | None) -> None:
    """Ledger the file's text whenever it differs from the last one ledgered."""
    from openleads.autopilot import ledger
    sha = rules.sha if rules else ""
    last = str(db.kv_get(SEEN, "") or "")
    if sha == last:
        return
    if not sha:
        summary = "constitution.toml removed"
    else:
        summary = "constitution.toml changed" if last else "constitution.toml in force"
    ledger.append(db, "constitution", summary,
                  {"sha256": sha, "text": rules.text if rules else "",
                   **({"error": rules.error} if rules and rules.error else {})})
    db.kv_set(SEEN, sha)


def status(db) -> dict:
    """What's in force, today's budget and the ledger's state, as plain data."""
    from openleads.autopilot import ledger
    rules = load()
    check = ledger.verify(db)
    out = {"file": str(path()), "in_force": rules is not None, "sent_today": db.sent_today(),
           "ledger": {k: check.get(k) for k in ("ok", "entries", "erased", "head", "problem",
                                                 "at") if k in check}}
    if rules is None:
        return {**out, "rules": {}, "budget_left_today": None,
                "plain": [("No constitution: the usual limits apply (warm-up, suppression, "
                           "outreach.txt). `openleads constitution init` writes one to edit.")]}
    from openleads.autopilot import autonomy
    auto = autonomy.status(db, rules)
    return {**out, "rules": rules.as_dict(), "budget_left_today": rules.budget_left(db),
            "plain": rules.plain(), "sha256": rules.sha,
            **({"autonomy": auto} if auto else {}),
            **({"error": rules.error} if rules.error else {})}
