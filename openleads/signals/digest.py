"""
A morning digest of new signals, posted where you already are: Slack, Discord,
Microsoft Teams, ntfy, or anything that takes a webhook (Zapier, Make, n8n).

    openleads signals digest            what the next digest would say
    openleads signals digest --send     post it now

The digest goes to ``notify_webhook``, the same address failed runs alert. Scheduled
runs post one a day, at ``signals_digest_hour`` (8 by default) or the first run
after it (one a week, on Monday, with ``signals_digest_every`` set to ``weekly``), and only when something new came in since the last one. Each line is a
company, what changed, and the link it came from, so the digest is checkable from
the chat without opening OpenLeads.
"""
from __future__ import annotations

import json
import time
import urllib.request
from datetime import datetime, timedelta
from urllib.parse import urlparse

from openleads import signals

LAST = "signals_digest_at"
SHOWN = 10
FIRST_LOOK = 86400                   # the very first digest covers the last day


def _host(url: str) -> str:
    return (urlparse(url or "").hostname or "").lower()


def flavor(url: str) -> str:
    """How the webhook at ``url`` wants its message: slack, discord, ntfy or json."""
    host = _host(url)
    if host in ("discord.com", "discordapp.com", "ptb.discord.com", "canary.discord.com") \
            and not (urlparse(url).path or "").rstrip("/").endswith("/slack"):
        return "discord"
    if host == "hooks.slack.com":
        return "slack"
    if host == "ntfy.sh" or host.startswith("ntfy."):
        return "ntfy"
    return "json"


def _line(sig: dict, style: str) -> str:
    name, title, link = sig.get("name") or sig.get("domain") or "", sig["title"], sig.get("evidence")
    if style == "slack":
        text = f"*{name}*: {title}"
        return f"• {text} <{link}|source>" if link else f"• {text}"
    if style == "discord":
        text = f"**{name}**: {title}"
        return f"- {text} ([source](<{link}>))" if link else f"- {text}"
    return f"- {name}: {title}" + (f" {link}" if link else "")


def compose(rows: list, style: str = "plain") -> dict:
    """``{"title", "text", "count"}`` for these signals, newest first."""
    n = len(rows)
    by_kind: dict = {}
    for r in rows:
        by_kind[r["label"]] = by_kind.get(r["label"], 0) + 1
    kinds = ", ".join(f"{k} {v}" for k, v in sorted(by_kind.items(), key=lambda x: -x[1]))
    title = f"OpenLeads: {n} new {'signal' if n == 1 else 'signals'}" + (f" ({kinds})" if kinds else "")
    lines = [_line(r, style) for r in rows[:SHOWN]]
    if n > SHOWN:
        lines.append(f"...and {n - SHOWN} more: openleads signals")
    lines.append("Draft emails from any of them in Today, or: openleads signals draft <#>")
    return {"title": title, "text": "\n".join(lines), "count": n}


def payload(url: str, title: str, text: str, extra: dict | None = None):
    """``(body bytes, headers)`` shaped for the service behind ``url``."""
    kind = flavor(url)
    if kind == "discord":
        content = f"**{title}**\n{text}"
        if len(content) > 1990:
            content = content[:1987] + "..."
        return json.dumps({"content": content}).encode(), {"Content-Type": "application/json"}
    if kind == "ntfy":
        return text.encode("utf-8"), {"Title": title.encode("ascii", "replace").decode(),
                                      "Content-Type": "text/plain; charset=utf-8"}
    body = {"text": f"*{title}*\n{text}" if kind == "slack" else f"{title}\n{text}",
            "title": title, "message": text, **(extra or {})}
    return json.dumps(body).encode(), {"Content-Type": "application/json"}


def post(url: str, title: str, text: str, extra: dict | None = None, opener=None) -> str:
    """POST to the webhook; ``"sent"`` or ``"failed: why"``. Never raises."""
    body, headers = payload(url, title, text, extra)
    req = urllib.request.Request(url, data=body, method="POST", headers=headers)
    try:
        (opener or urllib.request.urlopen)(req, timeout=10).close()
        return "sent"
    except Exception as e:  # noqa: BLE001 (a digest must never break a run)
        return f"failed: {e}"


def pending(db, now: float | None = None) -> list:
    """Signals that came in since the last digest, newest first."""
    now = time.time() if now is None else now
    since = float(db.kv_get(LAST, 0) or 0) or now - FIRST_LOOK
    rows = db.query("SELECT * FROM signals WHERE ts > ? ORDER BY ts DESC, id DESC LIMIT 200",
                    (since,))
    return [signals._row(r) for r in rows]


def send(db, url: str = "", now: float | None = None, opener=None) -> dict:
    """Post the digest now, if there's a webhook and something new."""
    from openleads import settings
    now = time.time() if now is None else now
    url = url or settings.get("notify_webhook") or ""
    if not url:
        return {"sent": False, "count": 0,
                "message": "No webhook set: openleads config set notify_webhook <Slack or "
                           "Discord webhook URL>"}
    rows = pending(db, now)
    if not rows:
        return {"sent": False, "count": 0, "message": "Nothing new since the last digest."}
    style = flavor(url)
    msg = compose(rows, style if style in ("slack", "discord") else "plain")
    extra = {"signals": [{k: r.get(k) for k in ("id", "kind", "label", "domain", "name",
                                                 "title", "evidence")} for r in rows[:50]]}
    status = post(url, msg["title"], msg["text"], extra=extra, opener=opener)
    if status != "sent":
        return {"sent": False, "count": msg["count"], "message": f"The webhook {status}"}
    db.kv_set(LAST, now)
    return {"sent": True, "count": msg["count"], "message": f"Posted {msg['count']} "
            f"{'signal' if msg['count'] == 1 else 'signals'} to {_host(url) or 'the webhook'}."}


def due(db, now: datetime, hour: int, every: str = "daily") -> bool:
    """True once a day (or, with ``every="weekly"``, once a week on Monday), at ``hour``
    or the first run after it."""
    if now.hour < hour and every != "weekly":
        return False
    last = float(db.kv_get(LAST, 0) or 0)
    if every == "weekly":
        slot = (now - timedelta(days=now.weekday())).replace(hour=hour, minute=0, second=0, microsecond=0)
        if now < slot:                       # Monday before the hour: this week's slot is still ahead
            slot -= timedelta(days=7)
        return not last or last < slot.timestamp()
    if not last:
        return True
    return datetime.fromtimestamp(last).date() < now.date()
