"""
Persistent, CLI- and web-writable configuration with a safe secret store.

v3 lets users configure everything *inside* OpenLeads — no hand-editing dotfiles
required. Two files live under ``~/.openleads`` (see :func:`openleads.config.home`):

* ``config.json``  — non-secret preferences (model, sender identity, send limits…).
* ``secrets.json`` — API keys + mailbox credentials, written ``chmod 0600``.

Resolution precedence for any key (highest first):

1. an explicit **environment variable** (back-compat with v2 / CI),
2. the **secret store** (for secret keys) or **config store** (for the rest),
3. the schema **default**.

Everything is stdlib-only (JSON, not TOML, so it works on Python 3.8+ with zero
dependencies). A tiny ``.env`` loader is included so env precedence keeps working
without requiring ``python-dotenv``.
"""
from __future__ import annotations

import json
import os
import stat
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from openleads.config import home

CONFIG_FILE = "config.json"
SECRETS_FILE = "secrets.json"


@dataclass(frozen=True)
class Setting:
    """One configurable knob, with the metadata that powers config UIs + doctor."""

    key: str
    env: tuple[str, ...]          # env var name(s) that override the store (first wins)
    secret: bool                  # stored in secrets.json (0600) and masked in listings
    type: str                     # "str" | "text" (multi-line str) | "int" | "bool"
    default: Any
    group: str                    # for grouping in `config` / web Settings
    description: str
    choices: tuple[str, ...] = () # optional enumerated values


# --- the schema: the single source of truth for every setting ----------------- #
SCHEMA: tuple[Setting, ...] = (
    # AI writing (openleads.writing): keyless by default, an LLM when one is set up.
    Setting("writing_tone", (), False, "str", "plain", "ai",
            "Default tone for drafts: plain, warm, direct or casual.",
            choices=("plain", "warm", "direct", "casual")),
    Setting("writing_examples", (), False, "text", "", "ai",
            "Paste one to three emails you've written. An LLM copies their voice "
            "(never their facts); the built-in writer ignores them."),
    Setting("writing_llm", (), False, "str", "auto", "ai",
            "auto = draft with an LLM when one is configured (falls back to the built-in "
            "writer on any problem); off = always use the built-in writer.",
            choices=("auto", "off")),
    # Bring your own model (5.4): which model OpenLeads uses for plans, writing and replies.
    Setting("ai_provider", ("OPENLEADS_AI_PROVIDER",), False, "str", "auto", "ai",
            "Which model OpenLeads uses: claude or codex (your subscription, through its CLI), "
            "anthropic, openai or gemini (an API key), openrouter, ollama or custom (free or "
            "local). auto = only what's already set below; off = rules only. "
            "`openleads setup ai` picks for you.",
            choices=("auto", "claude", "codex", "anthropic", "openai", "gemini", "openrouter",
                     "ollama", "custom", "off")),
    Setting("ai_provider_model", ("OPENLEADS_AI_PROVIDER_MODEL",), False, "str", "", "ai",
            "Model for the provider above when it's a subscription or API key (blank = a good "
            "default). Cleared when you switch providers."),
    Setting("anthropic_api_key", ("ANTHROPIC_API_KEY",), True, "str", "", "ai",
            "Anthropic API key (used when ai_provider is anthropic)."),
    Setting("openai_api_key", ("OPENAI_API_KEY",), True, "str", "", "ai",
            "OpenAI API key (used when ai_provider is openai)."),
    Setting("gemini_api_key", ("GEMINI_API_KEY", "GOOGLE_API_KEY"), True, "str", "", "ai",
            "Google Gemini API key (used when ai_provider is gemini)."),
    # LLM (free) — used for drafting + natural-language understanding (optional).
    Setting("openrouter_api_key", ("OPENROUTER_API_KEY",), True, "str", "",
            "ai", "OpenRouter API key — unlocks free-LLM email drafting & NL parsing."),
    Setting("openrouter_model", ("OPENROUTER_MODEL",), False, "str",
            "openai/gpt-oss-120b:free", "ai",
            "Free OpenRouter model id used for drafting."),
    Setting("ai_base_url", ("OPENLEADS_AI_BASE_URL",), False, "str", "", "ai",
            "Any OpenAI-compatible endpoint, e.g. http://localhost:11434/v1 for Ollama. "
            "Blank = OpenRouter."),
    Setting("ai_api_key", ("OPENLEADS_AI_API_KEY",), True, "str", "", "ai",
            "Key for that endpoint (blank = the OpenRouter key, or none for local models)."),
    Setting("ai_model", ("OPENLEADS_AI_MODEL",), False, "str", "", "ai",
            "Model name for that endpoint (blank = the OpenRouter model above)."),
    Setting("ai_timeout", (), False, "int", 20, "ai",
            "Seconds to wait for the LLM before using the built-in writer instead."),
    # Discovery
    Setting("github_token", ("GITHUB_TOKEN",), True, "str", "",
            "discover", "GitHub token — raises API rate limits & enables commit-email ground truth."),
    Setting("signals_stack", (), False, "bool", True,
            "discover", "During scheduled runs, re-check your companies' websites once a week "
                        "and add a signal when one adds or removes a tool."),
    Setting("signals_hiring", (), False, "bool", True,
            "discover", "During scheduled runs, look at your companies' public job boards once a "
                        "week and add a signal when they post new roles."),
    Setting("signals_launch", (), False, "bool", True,
            "discover", "During scheduled runs, look up your companies' domains in the public "
                        "certificate logs (Cert Spotter) and add a signal when one sets up a new "
                        "site, like careers.acme.com. A few companies an hour, each about weekly."),
    Setting("signals_building", (), False, "bool", True,
            "discover", "During scheduled runs, look at the GitHub organization your companies' "
                        "homepages link to and add a signal when one publishes a new public repo."),
    Setting("signals_news", (), False, "bool", True,
            "discover", "During scheduled runs, ask Hacker News' public search about your "
                        "companies' sites and add a signal when one of them launches or is "
                        "on the front page. A few companies an hour, each about daily."),
    Setting("signals_shipping", (), False, "bool", True,
            "discover", "During scheduled runs, check the changelog or release-notes pages "
                        "your companies' homepages link to and add a signal when one ships "
                        "something new. A few companies an hour, each about weekly."),
    Setting("signals_customers", (), False, "bool", True,
            "discover", "During scheduled runs, re-read the sites you watch with "
                        "`openleads customers-of <site> --watch` about once a day and add a "
                        "signal when one names a new customer (a logo, case study or "
                        "testimonial)."),
    Setting("signals_digest", (), False, "bool", True,
            "discover", "Once a morning, post the new signals to notify_webhook (Slack, "
                        "Discord, Teams, ntfy or any webhook), each with its source link. "
                        "Nothing is posted on a day with nothing new."),
    Setting("signals_digest_hour", (), False, "int", 8,
            "discover", "The hour (0-23, this computer's time) the signals digest goes out, "
                        "or the first scheduled run after it."),
    Setting("signals_digest_every", (), False, "str", "daily",
            "discover", "How often the signals digest goes out: daily, or weekly (Monday, at "
                        "signals_digest_hour or the first scheduled run after it).",
            choices=("daily", "weekly")),
    Setting("commons_auto", (), False, "bool", True,
            "discover", "Refresh the Commons (open company email formats) once a week when a "
                        "search starts. It downloads the whole file, so it reveals nothing about "
                        "what you search."),
    Setting("commons_url", (), False, "str", "",
            "discover", "Where openleads commons pull downloads company email formats from: an "
                        "https URL or a file. Empty means the OpenLeads repository."),
    # Sender identity (the From header + how drafts are framed)
    Setting("sender_name", ("SENDER_NAME",), False, "str", "",
            "sender", "Your display name in the From header & signature."),
    Setting("sender_org", ("CAMPAIGN_ORG",), False, "str", "",
            "sender", "Who you represent (used to frame drafts)."),
    Setting("sender_context", ("CAMPAIGN_CONTEXT",), False, "str", "",
            "sender", "A few lines pitching what you're reaching out about."),
    Setting("sender_offer", (), False, "str", "",
            "sender", "The next step you offer, e.g. 'a 15-minute walkthrough'. Drafts ask for it."),
    Setting("sender_proof", (), False, "str", "",
            "sender", "One line of proof, e.g. 'Northside Dental filled 40 more slots a month'. "
            "Used as written; drafts never invent proof."),
    # Mailbox (SMTP) — credentials are secret
    Setting("smtp_provider", (), False, "str", "custom",
            "mailbox", "Mailbox provider preset.",
            choices=("gmail", "workspace", "outlook", "office365", "zoho", "custom")),
    Setting("smtp_host", ("SMTP_HOST",), False, "str", "",
            "mailbox", "SMTP server host (auto-filled by provider preset)."),
    Setting("smtp_port", ("SMTP_PORT",), False, "int", 465,
            "mailbox", "SMTP port (465 SSL or 587 STARTTLS)."),
    Setting("smtp_user", ("SMTP_USER", "PRIVATEMAIL_USER"), True, "str", "",
            "mailbox", "Mailbox login (usually your email address)."),
    Setting("smtp_pass", ("SMTP_PASS", "PRIVATEMAIL_PASS"), True, "str", "",
            "mailbox", "Mailbox app password (NOT your normal password)."),
    # Inbox (IMAP) — optional, for reply/bounce detection
    Setting("imap_host", ("IMAP_HOST",), False, "str", "",
            "mailbox", "IMAP host for reply/bounce detection (optional)."),
    Setting("imap_user", ("IMAP_USER",), True, "str", "",
            "mailbox", "IMAP login (defaults to smtp_user)."),
    Setting("imap_pass", ("IMAP_PASS",), True, "str", "",
            "mailbox", "IMAP password (defaults to smtp_pass)."),
    Setting("save_to_sent", (), False, "str", "auto",
            "mailbox", "Save sent mail to your IMAP Sent folder so it shows in your "
            "mail client. auto = on for all providers except Gmail (which already does it).",
            choices=("auto", "always", "never")),
    # Sending policy (deliverability guardrails)
    Setting("daily_cap", ("CAMPAIGN_MAX",), False, "int", 40,
            "sending", "Max emails to send per day (deliverability cap)."),
    Setting("warmup_start", (), False, "int", 10,
            "sending", "Warmup: emails on day 1 of a fresh mailbox."),
    Setting("warmup_step", (), False, "int", 5,
            "sending", "Warmup: how many more emails allowed each day (the 'linear' plan)."),
    Setting("warmup_plan", (), False, "str", "standard",
            "sending", "Warm-up plan: how fast a new mailbox ramps to the daily cap. "
                       "gentle ~30 days, standard ~3 weeks, fast ~12 days; linear uses "
                       "warmup_start/warmup_step; off = only the daily cap.",
            ("gentle", "standard", "fast", "linear", "off")),
    Setting("warmup_window", (), False, "str", "09:00-17:00",
            "sending", "Hours warm-up emails go out, your local time, e.g. 09:00-17:00."),
    Setting("warmup_weekends", (), False, "str", "quiet",
            "sending", "Weekends: quiet sends about a third as much, off sends nothing, "
                       "normal treats them like weekdays.", ("quiet", "off", "normal")),
    Setting("warmup_volume", (), False, "int", 0,
            "sending", "Most warm-up emails to send in a day (0 = set by the plan)."),
    Setting("send_delay_min", (), False, "int", 25,
            "sending", "Minimum seconds between sends (human-like pacing)."),
    Setting("send_delay_max", (), False, "int", 90,
            "sending", "Maximum seconds between sends."),
    Setting("glass_box", (), False, "bool", True,
            "sending", "End every cold email with how you found the address and why, and "
                       "that \"stop\" or \"erase\" is all it takes (GDPR Article 14)."),
    Setting("optout_lists", (), False, "str", "",
            "sending", "Shared opt-out lists to check before every email (One Unsubscribe): "
                       "https URLs or folders, comma-separated. Build one with openleads "
                       "optout publish."),
    Setting("include_risky", (), False, "bool", False,
            "sending", "Allow sending to 'risky' (unverified) addresses. Off = safer."),
    Setting("approve_first_emails", (), False, "str", "auto",
            "sending", "Hold first emails from sequences and scheduled workflows in Today "
                       "until you approve them. auto: on for workspaces created in 5.3 or "
                       "later.", ("auto", "on", "off")),
    Setting("presend_hook", ("OPENLEADS_PRESEND_HOOK",), False, "str", "",
            "sending", "Optional check before every real send: a shell command or an "
                       "https:// URL that answers send or hold (see docs/sending.md)."),
    Setting("presend_hook_on_error", (), False, "str", "hold",
            "sending", "If the pre-send hook times out or answers badly: hold the email "
                       "or send it anyway.", ("hold", "send")),
    Setting("presend_hook_timeout", (), False, "int", 10,
            "sending", "Seconds to wait for the pre-send hook."),
    # Studio sites (demo websites for leads)
    Setting("site_base_url", ("OPENLEADS_SITE_BASE_URL",), False, "str", "",
            "sites", "Where you host published demo sites, e.g. https://demos.youragency.com. "
                     "{{site_url}} becomes this + the site's slug. Blank = Netlify URL, if any."),
    Setting("netlify_token", ("NETLIFY_AUTH_TOKEN",), True, "str", "",
            "sites", "Netlify personal access token: Publish deploys each demo site to its "
                     "own free Netlify URL."),
    # Web dashboard
    Setting("web_port", ("OPENLEADS_WEB_PORT",), False, "int", 8787,
            "web", "Port for the local web dashboard (openleads web)."),
    # Integrations / exports (all optional; CSV/JSON/webhook need no token)
    Setting("webhook_url", ("OPENLEADS_WEBHOOK_URL",), False, "str", "",
            "integrations", "POST new leads/replies here as NDJSON (Zapier/Make/n8n)."),
    Setting("notify_webhook", ("OPENLEADS_NOTIFY_WEBHOOK",), False, "str", "",
            "integrations", "Slack, Discord, Teams or ntfy webhook: a morning digest of new "
            "signals, and an alert when a scheduled run fails."),
    Setting("notion_token", ("NOTION_TOKEN",), True, "str", "",
            "integrations", "Notion integration token — enables export to a Notion database."),
    Setting("notion_database_id", ("NOTION_DATABASE_ID",), False, "str", "",
            "integrations", "Notion database id leads are exported to."),
    Setting("hubspot_token", ("HUBSPOT_TOKEN",), True, "str", "",
            "integrations", "HubSpot private app token — enables contact export."),
    Setting("airtable_token", ("AIRTABLE_TOKEN",), True, "str", "",
            "integrations", "Airtable personal access token — enables export to a base."),
    Setting("airtable_base", ("AIRTABLE_BASE",), False, "str", "",
            "integrations", "Airtable base id (appXXXX) leads are exported to."),
    Setting("airtable_table", ("AIRTABLE_TABLE",), False, "str", "Leads",
            "integrations", "Airtable table name leads are exported to."),
)

_BY_KEY = {s.key: s for s in SCHEMA}


# --- tiny stdlib .env loader (so env precedence works without python-dotenv) --- #
def _load_dotenv_once() -> None:
    if getattr(_load_dotenv_once, "_done", False):
        return
    _load_dotenv_once._done = True  # type: ignore[attr-defined]
    path = Path.cwd() / ".env"
    if not path.exists():
        return
    try:
        for line in path.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            k, v = line.split("=", 1)
            k, v = k.strip(), v.strip().strip('"').strip("'")
            os.environ.setdefault(k, v)  # never clobber a real env var
    except OSError:
        pass


# --- file helpers -------------------------------------------------------------- #
def _read_json(path: Path) -> dict:
    try:
        return json.loads(path.read_text(encoding="utf-8")) or {}
    except (OSError, ValueError):
        return {}


def _config_path() -> Path:
    return home() / CONFIG_FILE


def _secrets_path() -> Path:
    return home() / SECRETS_FILE


def _write_secret_file(path: Path, data: dict) -> None:
    """Write secrets with 0600 perms (create the file private from the start)."""
    path.write_text(json.dumps(data, indent=2), encoding="utf-8")
    try:
        path.chmod(stat.S_IRUSR | stat.S_IWUSR)  # 0600
    except OSError:
        pass


# --- coercion ------------------------------------------------------------------ #
def _coerce(setting: Setting, value: Any) -> Any:
    if value is None or value == "":
        return setting.default
    if setting.type == "int":
        try:
            return int(value)
        except (TypeError, ValueError):
            return setting.default
    if setting.type == "bool":
        if isinstance(value, bool):
            return value
        return str(value).strip().lower() in ("1", "true", "yes", "on", "y")
    return str(value)


# --- public API ---------------------------------------------------------------- #
def get(key: str, default: Any = None) -> Any:
    """Resolve ``key`` using env > store > schema-default precedence."""
    setting = _BY_KEY.get(key)
    _load_dotenv_once()
    if setting is None:  # unknown key: fall back to an uppercase env var
        return os.environ.get(key.upper(), default)

    for env in setting.env:
        if os.environ.get(env, "").strip():
            return _coerce(setting, os.environ[env].strip())

    store = _read_json(_secrets_path() if setting.secret else _config_path())
    if key in store and store[key] not in (None, ""):
        return _coerce(setting, store[key])
    return setting.default if default is None else default


def set(key: str, value: Any) -> None:
    """Persist ``key`` to the right store (secret keys → 0600 secrets.json)."""
    setting = _BY_KEY.get(key)
    if setting is None:
        raise KeyError(f"unknown setting: {key!r}")
    if setting.choices and str(value) not in setting.choices:
        raise ValueError(f"{key} must be one of {setting.choices}")
    coerced = _coerce(setting, value)
    if setting.secret:
        path = _secrets_path()
        data = _read_json(path)
        data[key] = coerced
        _write_secret_file(path, data)
    else:
        path = _config_path()
        data = _read_json(path)
        data[key] = coerced
        path.write_text(json.dumps(data, indent=2), encoding="utf-8")


def unset(key: str) -> None:
    """Remove ``key`` from its store (env vars are untouched)."""
    setting = _BY_KEY.get(key)
    if setting is None:
        raise KeyError(f"unknown setting: {key!r}")
    path = _secrets_path() if setting.secret else _config_path()
    data = _read_json(path)
    if key in data:
        del data[key]
        if setting.secret:
            _write_secret_file(path, data)
        else:
            path.write_text(json.dumps(data, indent=2), encoding="utf-8")


def mask(value: str) -> str:
    """Mask a secret for display: keep the last 4 chars."""
    s = str(value or "")
    if not s:
        return ""
    if len(s) <= 4:
        return "•" * len(s)
    return "•" * (len(s) - 4) + s[-4:]


def source_of(key: str) -> str:
    """Where a value currently resolves from: 'env' | 'store' | 'default'."""
    setting = _BY_KEY.get(key)
    if setting is None:
        return "unknown"
    _load_dotenv_once()
    for env in setting.env:
        if os.environ.get(env, "").strip():
            return "env"
    store = _read_json(_secrets_path() if setting.secret else _config_path())
    if key in store and store[key] not in (None, ""):
        return "store"
    return "default"


def all_settings(reveal_secrets: bool = False) -> list[dict]:
    """Resolved view of every setting, for `config list` / web Settings / doctor."""
    out = []
    for s in SCHEMA:
        raw = get(s.key)
        display = raw
        if s.secret and not reveal_secrets:
            display = mask(raw)
        out.append({
            "key": s.key, "group": s.group, "secret": s.secret, "type": s.type,
            "value": display, "is_set": bool(get(s.key)) if s.type != "bool" else True,
            "source": source_of(s.key), "description": s.description,
            "choices": list(s.choices), "default": s.default,
        })
    return out


def groups() -> list[str]:
    seen: list[str] = []
    for s in SCHEMA:
        if s.group not in seen:
            seen.append(s.group)
    return seen
