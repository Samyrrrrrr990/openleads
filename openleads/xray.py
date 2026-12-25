"""
The software a company uses, from its public DNS.

``openleads xray openai.com`` asks a public resolver for a domain's records and says
which products they name, in about a second. Three places give a company away:

* **verification records.** To set up single sign-on or claim its domain in a product, a
  company publishes something like ``linear-domain-verification=...``;
* **mail settings.** SPF lists every service allowed to send as the company (Zendesk,
  HubSpot, Greenhouse), MX says who runs its mailboxes, DMARC who reads the reports;
* **subdomains.** ``help.acme.com`` points at ``acme.zendesk.com``, ``status.`` at
  Statuspage. A short list of common names is tried.

Every product comes with the record that names it. A record means someone at the company
set the product up; it can outlive the contract, so this is "has set up", never "pays
for". Names OpenLeads can't read are counted, not guessed.

``openleads uses linear`` runs the same check over a list of companies (Y Combinator's by
default, or your own workspace) and keeps the ones whose DNS names it.
"""
from __future__ import annotations

import json
import re
import urllib.parse
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path

DNS = "https://dns.google/resolve?name={name}&type={type}"
TXT, MX, CNAME = 16, 15, 5
MAX_INCLUDES = 8
WORKERS = 48                 # small DNS questions; the resolver allows far more
CATEGORIES = ("AI", "Dev tools", "Work and docs", "Design", "Sales and marketing", "Support",
              "Docs and community", "Security and IT", "Money", "People", "Email and office",
              "Email sending", "Ads and search", "Research", "Shop", "Websites", "Other")

# linear-domain-verification=..., cursor-domain-verification-vncvvm=..., docusign=...,
# segment-site-verification=..., mixpanel-domain-verify=..., ZOOM_verify_Ji3V..., notion_verify_82^
_VERIFY = re.compile(
    r"^_?([a-z0-9][a-z0-9-]*?)[-_](?:(?:sending|platform|idp|dashboard|ci|search)[-_])?"
    r"(?:(?:domain|domains|site|sso|email|account|saml)[-_])?"
    r"(?:verification|verify|validation|verified|ownership|sso)(?:[-_ =:.]|$)", re.I)
_PLAIN = re.compile(r"^(docusign|whimsical|elevenlabs|webexdomainverification|segment|workplace)\s*[=:.]", re.I)
_SHAPES = (
    (re.compile(r"^MS=ms\d+", re.I), "Microsoft (domain verified)", "Email and office"),
    (re.compile(r"^TAILSCALE-"), "Tailscale", "Dev tools"),
    (re.compile(r"^SFMC-"), "Salesforce Marketing Cloud", "Sales and marketing"),
    (re.compile(r"^00D[A-Za-z0-9]{12}(?:[A-Za-z0-9]{3})?(?:=|$)"), "Salesforce", "Sales and marketing"),
    (re.compile(r"^_visual-studio-marketplace-"), "Visual Studio Marketplace", "Dev tools"),
    (re.compile(r"^fastly-domain-delegation-"), "Fastly", "Dev tools"),
    (re.compile(r"^have-i-been-pwned-"), "Have I Been Pwned", "Security and IT"),
    # How a company proves it owns the name of an MCP server in the official registry.
    (re.compile(r"^v=MCPv1;"), "MCP server (published)", "AI"),
    (re.compile(r"^(?:brevo|sendinblue)-code:", re.I), "Brevo", "Sales and marketing"),
    (re.compile(r"^firebase=", re.I), "Firebase", "Dev tools"),
    (re.compile(r"^(?:proxy-ssl|proxy|cdn)\.webflow\.com$"), "Webflow", "Websites"),
    (re.compile(r"^amazonses:"), "Amazon SES", "Email sending"),
    (re.compile(r"^pardot\d+="), "Salesforce Pardot", "Sales and marketing"),
    (re.compile(r"^teamtailor="), "Teamtailor", "People"),
    (re.compile(r"^loaderio="), "Loader.io", "Dev tools"),
)


@dataclass
class Product:
    name: str
    category: str
    record: str                 # the record that names it, as published
    where: str                  # "TXT openai.com" | "SPF openai.com" | "CNAME help.openai.com"
    known: bool = True          # False: named only by its own record, not on OpenLeads' list

    def to_dict(self) -> dict:
        return {"name": self.name, "category": self.category, "record": self.record,
                "where": self.where, **({} if self.known else {"known": False})}


@dataclass
class Scan:
    domain: str
    products: list = field(default_factory=list)
    unread: int = 0             # verification records whose product can't be told
    error: str = ""

    @property
    def names(self) -> list:
        return [p.name for p in self.products]

    def to_dict(self) -> dict:
        return {"domain": self.domain, "products": [p.to_dict() for p in self.products],
                "unread": self.unread, **({"error": self.error} if self.error else {})}


@lru_cache(maxsize=1)
def rules() -> dict:
    return json.loads(Path(__file__).with_name("saas.json").read_text(encoding="utf-8"))


# --- reading records (pure) ------------------------------------------------------------------ #

def from_txt(value: str) -> tuple | None:
    """``(name, category, known)`` for a verification record; None when it isn't one, and
    ``("", "", False)`` when it is but doesn't say whose."""
    value = value.strip().strip('"').strip()
    for rx, name, cat in _SHAPES:
        if rx.match(value):
            return name, cat, True
    m = _PLAIN.match(value) or _VERIFY.match(value)
    if not m:
        return None
    slug = m.group(1).lower().replace("_", "-")
    tokens = rules()["tokens"]
    # "neat-pulse" and "atlassian-sending" belong to the longest name on the list they start with.
    for end in range(slug.count("-") + 1, 0, -1):
        key = "-".join(slug.split("-")[:end])
        if key in tokens:
            return (*tokens[key], True)
    if slug in rules()["skip"] or len(slug) < 4 or sum(c.isdigit() for c in slug) > 2:
        return "", "", False
    return " ".join(w.capitalize() for w in slug.split("-")), "Other", False


def from_host(name: str) -> tuple | None:
    """``(name, category)`` of the service a mail or CNAME host belongs to."""
    parts = name.lower().rstrip(".").split(".")
    hosts = rules()["hosts"]
    for i in range(len(parts) - 1):
        got = hosts.get(".".join(parts[i:]))
        if got:
            return tuple(got)
    return None


def spf_hosts(value: str) -> list:
    return [h.rstrip(".") for h in re.findall(r"\b(?:include:|redirect=)([\w.-]+)", value, re.I)]


def _data(answer, kind: int) -> list:
    return [re.sub(r'"\s*"', "", str(a.get("data", ""))).strip('"') for a in (answer or {}).get("Answer") or []
            if a.get("type") == kind]


class _Found:
    def __init__(self, domain: str):
        self.scan, self._seen = Scan(domain), set()

    def add(self, name: str, category: str, record: str, where: str, known: bool = True) -> None:
        if re.sub(r"[^a-z0-9]", "", name.lower()) == re.sub(r"[^a-z0-9]", "", self.scan.domain.split(".")[0]):
            return                            # Linear's own DNS naming Linear is not news
        if name.lower() not in self._seen:
            self._seen.add(name.lower())
            self.scan.products.append(Product(name, category, record[:160], where, known))


def _ask(name: str, kind: str, cache=None):
    from openleads._http import get_json
    from openleads.config import api_headers
    return get_json(DNS.format(name=urllib.parse.quote(name), type=kind), headers=api_headers(),
                    timeout=8, retries=1, cache=cache, ttl_ns="dns")


def scan(domain: str, cache=None, deep: bool = True, ask=None) -> Scan:
    """Every product ``domain``'s DNS names. ``deep=False`` reads only its TXT and MX
    records (two questions), for going through thousands of companies."""
    from openleads._concurrency import gather
    from openleads.customers import clean_domain
    domain = clean_domain(domain)
    ask = ask or (lambda name, kind: _ask(name, kind, cache))
    found = _Found(domain)
    if "." not in domain:
        found.scan.error = f"{domain} doesn't look like a domain"
        return found.scan
    if deep:
        subs = rules()["subdomains"]
        txt, mx, dmarc, *names = gather(
            [lambda: ask(domain, "TXT"), lambda: ask(domain, "MX"), lambda: ask(f"_dmarc.{domain}", "TXT")]
            + [lambda s=s: ask(f"{s}.{domain}", "CNAME") for s in subs])
    else:
        (txt, mx), dmarc, subs, names = (ask(domain, "TXT"), ask(domain, "MX")), None, [], []
    if txt is None and mx is None:
        found.scan.error = f"no answer about {domain} from the public resolver"
        return found.scan
    if (txt or {}).get("Status") == 3:
        found.scan.error = f"{domain} isn't registered"
        return found.scan
    spf: list = []
    for value in _data(txt, TXT):
        if value.lower().startswith("v=spf1"):
            spf.append(value)
            continue
        got = from_txt(value)
        if got and got[0]:
            found.add(got[0], got[1], value, f"TXT {domain}", got[2])
        elif got:
            found.scan.unread += 1
    for value in _data(mx, MX):
        got = from_host(value.split()[-1] if value else "")
        if got:
            found.add(*got, f"MX {value}", f"MX {domain}")
    todo = [(h, domain) for v in spf for h in spf_hosts(v)]
    asked = {domain}
    while todo:
        h, owner = todo.pop(0)
        got = from_host(h)
        if got:
            found.add(*got, f"include:{h}", f"SPF {owner}")
        elif deep and h not in asked and len(asked) <= MAX_INCLUDES and h.endswith("." + domain):
            asked.add(h)                      # the company's own list of senders, one level in
            todo += [(x, h) for v in _data(ask(h, "TXT"), TXT) if v.lower().startswith("v=spf1")
                     for x in spf_hosts(v)]
    for value in _data(dmarc, TXT):
        for h in re.findall(r"mailto:[^@,;\s]+@([\w.-]+)", value, re.I):
            got = None if h.lower().endswith(domain) else from_host(h)
            if got and got[1] == "Security and IT":
                found.add(*got, value, f"DMARC {domain}")
    for sub, answer in zip(subs, names):
        for target in _data(answer, CNAME):
            got = from_host(target)
            if got:
                found.add(*got, f"{sub}.{domain} -> {target.rstrip('.')}", f"CNAME {sub}.{domain}")
                break
    found.scan.products.sort(key=lambda p: (CATEGORIES.index(p.category) if p.category in CATEGORIES else 99,
                                            not p.known, p.name.lower()))
    return found.scan


def by_category(products: list) -> dict:
    out: dict = {}
    for p in products:
        out.setdefault(p.category, []).append(p)
    return out


# --- many companies ------------------------------------------------------------------------------ #

def product_named(text: str) -> str:
    """The product someone means: "open ai" -> "OpenAI"; an unknown name comes back as is."""
    want = re.sub(r"[^a-z0-9]", "", (text or "").lower())
    known = {v[0] for v in rules()["tokens"].values()} | {v[0] for v in rules()["hosts"].values()} | {
        name for _, name, _ in _SHAPES}
    for name in sorted(known, key=len):
        flat = re.sub(r"[^a-z0-9]", "", name.lower())
        if flat == want or (len(want) >= 4 and flat.startswith(want)):
            return name
    return (text or "").strip()


def yc_companies(cache=None, active: bool = True) -> list:
    """``[{"name", "domain", "batch"}]`` from the public Y Combinator directory."""
    from openleads._http import get_json
    from openleads.customers import clean_domain
    rows = get_json("https://yc-oss.github.io/api/companies/all.json", timeout=40, cache=cache,
                    ttl_ns="dataset") or []
    out, seen = [], set()
    for r in rows:
        domain = clean_domain(r.get("website") or "")
        if "." in domain and domain not in seen and (not active or r.get("status") in ("Active", "Public")):
            seen.add(domain)
            out.append({"name": r.get("name") or domain, "domain": domain, "batch": r.get("batch") or ""})
    return out


def scan_many(companies: list, cache=None, progress=None, workers: int = WORKERS) -> list:
    """``[(company, Scan)]`` for each company that answered, in order."""
    from openleads._concurrency import ordered_map
    out = []
    for i, (c, s) in enumerate(zip(companies, ordered_map(
            lambda c: scan(c["domain"], cache=cache, deep=False), companies, workers)), 1):
        if s and not s.error:
            out.append((c, s))
        if progress and (i % 25 == 0 or i == len(companies)):
            progress(i, len(companies))
    return out


def users_of(product: str, scans: list) -> list:
    """``[(company, Product)]`` whose DNS names ``product``."""
    want = product.lower()
    return [(c, p) for c, s in scans for p in s.products if p.name.lower() == want]
