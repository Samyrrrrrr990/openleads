"""
Core data models shared across the pipeline.

Every source yields normalized :class:`Entity` records. The email engine turns a
name+domain into an :class:`EmailResult`. The engine flattens both into a
:class:`Lead` for output. User intent is captured in a :class:`Query`.

All annotations use ``from __future__ import annotations`` so modern syntax
(``str | None``) is safe down to Python 3.8.
"""
from __future__ import annotations

from dataclasses import dataclass, field, fields


@dataclass
class Entity:
    """A normalized person/contact record produced by a source.

    Sources differ wildly (startups, doctors, researchers); this is the common
    shape the engine understands. ``domain`` is the email domain when known or
    derivable; ``links`` holds profile URLs (linkedin, github, orcid, npi, ...);
    ``extra`` holds vertical-specific metadata for transparency in output.
    """

    full_name: str
    title: str = ""
    organization: str = ""
    domain: str = ""
    website: str = ""
    location: str = ""
    links: dict = field(default_factory=dict)
    extra: dict = field(default_factory=dict)
    source: str = ""


@dataclass
class EmailResult:
    """Outcome of trying to find+verify an email for a name on a domain.

    ``confidence`` keeps v1's human labels for back-compat; ``score`` (0-100) is
    additive and ``signals`` records which checks fired so the score is explainable.
    v3 adds ``tier`` (safe|risky|bad — the send-decision) and ``reasons`` (a human
    list of why), driven by the multi-signal consensus in ``openleads.emails.score``.
    """

    email: str = ""
    confidence: str = "none"  # verified | catch_all_guess | pattern_guess | none
    score: int = 0
    signals: dict = field(default_factory=dict)
    tier: str = "bad"         # safe | risky | bad
    reasons: list = field(default_factory=list)
    confidence_pct: int = 0   # calibrated 0–100 deliverability likelihood (Hunter-style)


# v1 CSV schema, preserved exactly so automation.py / campaign keeps working.
# New columns are appended (never reordered) for back-compatibility.
CSV_FIELDS = [
    "First Name", "Last Name", "Email", "Title", "Organization Name",
    "Industry", "# Employees", "LinkedIn Url", "City", "Country",
    "Website", "Email Confidence",
    # v2 additions:
    "Email Score", "Source", "Vertical",
    # v3 addition: the send-decision tier (safe | risky | bad).
    "Email Tier",
    # v3.5 addition: calibrated deliverability likelihood (0–100), Hunter-style.
    "Confidence %",
    # v4.5 addition: how we know the address — found | pattern | guessed | none.
    "Email Evidence",
    # v5 additions: who the person is and what the company looks like.
    "Seniority", "Department", "Phone", "Company Size", "Company LinkedIn Url",
    "Twitter Url", "Facebook Url", "Technologies", "Company Description",
    # v5.1 addition: is this row a named person or a company-level contact?
    "Contact Type",
]


def evidence_of(email: str, signals: dict | None) -> str:
    """Classify the evidence behind ``email`` (see :attr:`Lead.evidence`)."""
    s = signals or {}
    if not email:
        return "none"
    if s.get("groundtruth_exact") or (s.get("smtp_verified") and not s.get("catch_all")):
        return "found"
    if s.get("observed_pattern"):
        return "pattern"
    return "guessed"


@dataclass
class Lead:
    """A finished lead: an :class:`Entity` joined with its :class:`EmailResult`."""

    first_name: str = ""
    last_name: str = ""
    email: str = ""
    title: str = ""
    organization: str = ""
    industry: str = ""
    employees: str = ""
    linkedin_url: str = ""
    city: str = ""
    country: str = ""
    website: str = ""
    confidence: str = "none"
    score: int = 0
    source: str = ""
    vertical: str = ""
    signals: dict = field(default_factory=dict)
    tier: str = "bad"                       # safe | risky | bad (the send-decision)
    reasons: list = field(default_factory=list)
    confidence_pct: int = 0                 # calibrated 0–100 deliverability likelihood
    # v5: structured person + company fields (see openleads.insights)
    seniority: str = ""                     # owner | founder | c_suite | ... | entry
    department: str = ""                    # engineering | sales | marketing | ...
    phone: str = ""                         # published business number, normalized
    company_size: str = ""                  # "11-50", "201-500", ...
    technologies: list = field(default_factory=list)
    socials: dict = field(default_factory=dict)   # company profiles: linkedin, twitter, ...
    description: str = ""                   # company one-liner from its homepage
    # v5.1: "person" (a named human) or "company" (a business / role address).
    contact_type: str = ""
    # v5.7: what the company's /.well-known/outreach.txt says (empty when it has none).
    outreach: dict = field(default_factory=dict)

    @property
    def kind(self) -> str:
        """``contact_type``, derived from the name when it wasn't set."""
        if self.contact_type:
            return self.contact_type
        return "person" if (self.first_name or self.last_name) else "company"

    @property
    def domain(self) -> str:
        return self.email.split("@", 1)[1].lower() if "@" in self.email else ""

    @property
    def evidence(self) -> str:
        """How the address is known, in plain words.

        ``found``   — seen published, or confirmed by the mail server.
        ``pattern`` — built from a pattern we saw a real address use at this domain.
        ``guessed`` — a common pattern with nothing confirming it.
        ``none``    — no address.
        """
        return evidence_of(self.email, self.signals)

    def to_csv_row(self) -> dict:
        """Map to the exact CSV header schema (``CSV_FIELDS``)."""
        return {
            "First Name": self.first_name,
            "Last Name": self.last_name,
            "Email": self.email,
            "Title": self.title,
            "Organization Name": self.organization,
            "Industry": self.industry,
            "# Employees": self.employees,
            "LinkedIn Url": self.linkedin_url,
            "City": self.city,
            "Country": self.country,
            "Website": self.website,
            "Email Confidence": self.confidence,
            "Email Score": self.score,
            "Source": self.source,
            "Vertical": self.vertical,
            "Email Tier": self.tier,
            "Confidence %": self.confidence_pct,
            "Email Evidence": self.evidence,
            "Seniority": self.seniority,
            "Department": self.department,
            "Phone": self.phone,
            "Company Size": self.company_size,
            "Company LinkedIn Url": (self.socials or {}).get("linkedin", ""),
            "Twitter Url": (self.socials or {}).get("twitter", ""),
            "Facebook Url": (self.socials or {}).get("facebook", ""),
            "Technologies": ", ".join(self.technologies or []),
            "Company Description": self.description,
            "Contact Type": self.kind,
        }

    def to_dict(self) -> dict:
        """Full JSON-friendly representation (includes signals)."""
        return {
            "first_name": self.first_name,
            "last_name": self.last_name,
            "email": self.email,
            "title": self.title,
            "organization": self.organization,
            "industry": self.industry,
            "employees": self.employees,
            "linkedin_url": self.linkedin_url,
            "city": self.city,
            "country": self.country,
            "website": self.website,
            "confidence": self.confidence,
            "score": self.score,
            "source": self.source,
            "vertical": self.vertical,
            "tier": self.tier,
            "reasons": self.reasons,
            "signals": self.signals,
            "confidence_pct": self.confidence_pct,
            "evidence": self.evidence,
            "seniority": self.seniority,
            "department": self.department,
            "phone": self.phone,
            "company_size": self.company_size,
            "technologies": list(self.technologies or []),
            "socials": dict(self.socials or {}),
            "description": self.description,
            "contact_type": self.kind,
            **({"outreach": dict(self.outreach)} if self.outreach else {}),
        }


@dataclass
class Query:
    """Parsed user intent that drives the engine."""

    action: str = "find"            # find | verify | export
    source: str | None = None       # source name; None = federated routing
    text: str = ""                  # original free-text query (federation routes on it)
    count: int = 20
    industry: str | None = None
    location: str | None = None
    title: str | None = None
    keyword: str | None = None
    verified_only: bool = False     # keep only 'safe'-tier (deliverable) leads
    deep: bool = False              # turn on heavier ground-truth harvesting
    discover: bool = True           # expand companies into people via team-page discovery
    fmt: str = "csv"                # csv | json | ndjson
    out: str | None = None
    max_companies: int = 400
    use_cache: bool = True
    budget: int = 90                # wall-clock seconds before a search stops and returns
    company_profile: bool = True    # read each company's homepage: tech, socials, phone
    seniority: list = field(default_factory=list)    # keep only these seniorities
    department: list = field(default_factory=list)   # keep only these departments
    # Seed for sources that sample (YC). None = derived from the query text, so the
    # same search returns the same companies run after run.
    seed: int | None = None

    def replace(self, **changes) -> "Query":
        """Return a copy with the given fields changed (for chat refinement)."""
        valid = {f.name for f in fields(self)}
        bad = set(changes) - valid
        if bad:
            raise ValueError(f"unknown Query field(s): {sorted(bad)}")
        data = {f.name: getattr(self, f.name) for f in fields(self)}
        data.update(changes)
        return Query(**data)


@dataclass
class SourceInfo:
    """Lightweight descriptor used by ``openleads sources`` and the registry."""

    name: str
    kind: str          # "company" | "people"
    description: str
    vertical: str = "" # human label: "startup founders", "US doctors", ...


@dataclass
class Draft:
    """A personalized outreach email produced by ``openleads.outreach.compose``."""

    email: str = ""                 # recipient
    subject: str = ""
    body: str = ""                  # plain text (deliverability-first default)
    first_name: str = ""
    organization: str = ""
    lint: dict = field(default_factory=dict)   # spam-lint report (score + warnings)
    model: str = ""                 # which generator produced it ("writer", "template" or model id)
    # v5.2 (openleads.writing): optional, filled by the writer and the quality gate.
    quality: dict = field(default_factory=dict)    # 0–100 score + reasons
    brief: dict = field(default_factory=dict)      # the facts the draft could use
    angle: str = ""                 # mutual-signal | compliment | curiosity | pain | short-ask | inbox | …
    step: int = 0                   # 1 = first email, 2+ = follow-ups
    variants: list = field(default_factory=list)   # A/B alternatives: [{subject, body, angle, quality}]
    explain: list = field(default_factory=list)    # why each line was chosen
    subject_options: list = field(default_factory=list)

    def to_dict(self) -> dict:
        out = {
            "email": self.email, "subject": self.subject, "body": self.body,
            "first_name": self.first_name, "organization": self.organization,
            "lint": self.lint, "model": self.model,
        }
        for key in ("quality", "brief", "angle", "step", "variants", "explain", "subject_options"):
            val = getattr(self, key)
            if val:
                out[key] = val
        return out


@dataclass
class SendResult:
    """Outcome of attempting to send one email."""

    email: str = ""
    status: str = "preview"         # sent | preview | skipped | error
    message_id: str = ""
    error: str = ""
    detail: str = ""                # e.g. "suppressed: bounced", "daily cap reached"

    def to_dict(self) -> dict:
        return {
            "email": self.email, "status": self.status, "message_id": self.message_id,
            "error": self.error, "detail": self.detail,
        }
