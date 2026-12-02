"""
The OpenLeads application database — one small stdlib ``sqlite3`` file that turns
a one-shot finder into a stateful outreach machine.

Distinct from the network *cache* (``openleads/cache/store.py``): this is durable
user data that compounds across runs. It lives at ``~/.openleads/openleads.db``
and holds:

* ``patterns``    — per-domain learned email patterns (the deliverability flywheel:
                    once we see one real address at a domain, every future guess
                    there gets smarter).
* ``leads``       — a lightweight local CRM of everyone you've found.
* ``touches``     — every email attempt (for follow-ups, warmup math, reporting).
* ``suppression`` — addresses we must never contact (bounced/unsubscribed/dupes).
* ``campaigns``   — named outreach runs + their state.
* ``kv``          — misc state (warmup counters, last-run, …).

All methods are safe to call repeatedly; tables are created on first use.
"""
from __future__ import annotations

import contextlib
import hashlib
import json
import sqlite3
import threading
import time
from datetime import date, datetime
from pathlib import Path

from openleads.config import home

# Suppression / status vocabulary (kept small + explicit).
STATUS_NEW = "new"
STATUS_QUEUED = "queued"
STATUS_SENT = "sent"
STATUS_REPLIED = "replied"
STATUS_BOUNCED = "bounced"
STATUS_UNSUB = "unsubscribed"
STATUS_DNC = "do_not_contact"

SUPPRESSED_STATUSES = {STATUS_BOUNCED, STATUS_UNSUB, STATUS_DNC}


def db_path() -> Path:
    return home() / "openleads.db"



def tombstone(email: str) -> str:
    """How an erased address is remembered: ``erased:`` and its SHA-256, never the address.
    It's enough to refuse the address if a later search finds it again."""
    return "erased:" + hashlib.sha256((email or "").lower().strip().encode()).hexdigest()

class DB:
    """Durable user state. Open one per process; ``close()`` when done."""

    def __init__(self, path=None):
        self.path = str(path) if path else str(db_path())
        # The engine learns email patterns from concurrent resolver threads, so
        # this connection is shared across threads — open it cross-thread and
        # serialize the methods those threads touch (learn_pattern/patterns_for).
        self._lock = threading.Lock()
        self._conn = sqlite3.connect(self.path, check_same_thread=False, timeout=10)
        self._conn.row_factory = sqlite3.Row
        self._pragmas()
        self._init()

    def _pragmas(self) -> None:
        """WAL lets the dashboard read while the scheduler writes; wait, don't fail, on locks."""
        try:
            self._conn.execute("PRAGMA busy_timeout = 10000")
            self._conn.execute("PRAGMA foreign_keys = ON")
            if self.path != ":memory:":
                self._conn.execute("PRAGMA journal_mode = WAL")
                self._conn.execute("PRAGMA synchronous = NORMAL")
        except sqlite3.DatabaseError:
            pass  # e.g. a network filesystem without shared-memory support

    # --- generic helpers (used by the workspace modules) -------------------- #
    def query(self, sql: str, params=()) -> list[dict]:
        """Run a SELECT and return plain dict rows."""
        with self._lock:
            rows = self._conn.execute(sql, params).fetchall()
        return [dict(r) for r in rows]

    def query_one(self, sql: str, params=()) -> dict | None:
        with self._lock:
            row = self._conn.execute(sql, params).fetchone()
        return dict(row) if row else None

    def scalar(self, sql: str, params=(), default=None):
        """First column of the first row (``COUNT(*)`` and friends)."""
        with self._lock:
            row = self._conn.execute(sql, params).fetchone()
        return row[0] if row and row[0] is not None else default

    def execute(self, sql: str, params=()) -> sqlite3.Cursor:
        """Run one write statement and commit. Returns the cursor (``lastrowid``, ``rowcount``)."""
        with self._lock:
            cur = self._conn.execute(sql, params)
            self._conn.commit()
        return cur

    @contextlib.contextmanager
    def atomic(self):
        """A write transaction that takes the write lock up front (BEGIN IMMEDIATE), for
        read-then-write steps another process mustn't slip between. Yields the raw
        connection; commits on success, rolls back on any error."""
        with self._lock:
            if self._conn.in_transaction:
                self._conn.commit()
            self._conn.execute("BEGIN IMMEDIATE")
            try:
                yield self._conn
            except BaseException:
                self._conn.rollback()
                raise
            self._conn.commit()

    def executemany(self, sql: str, seq) -> int:
        with self._lock:
            cur = self._conn.executemany(sql, seq)
            self._conn.commit()
        return cur.rowcount

    def _init(self) -> None:
        c = self._conn
        c.executescript(
            """
            CREATE TABLE IF NOT EXISTS patterns (
                domain TEXT NOT NULL, pattern TEXT NOT NULL,
                support INTEGER NOT NULL DEFAULT 1, updated REAL NOT NULL,
                PRIMARY KEY (domain, pattern)
            );
            CREATE TABLE IF NOT EXISTS leads (
                email TEXT PRIMARY KEY, name TEXT, organization TEXT, title TEXT,
                domain TEXT, tier TEXT, score INTEGER, status TEXT, source TEXT,
                data TEXT, created REAL, updated REAL
            );
            CREATE TABLE IF NOT EXISTS touches (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                email TEXT NOT NULL, campaign TEXT, step INTEGER DEFAULT 1,
                subject TEXT, status TEXT, message_id TEXT, error TEXT, ts REAL NOT NULL
            );
            CREATE TABLE IF NOT EXISTS suppression (
                email TEXT PRIMARY KEY, reason TEXT, ts REAL NOT NULL
            );
            CREATE TABLE IF NOT EXISTS campaigns (
                name TEXT PRIMARY KEY, data TEXT, created REAL, updated REAL
            );
            CREATE TABLE IF NOT EXISTS kv (
                k TEXT PRIMARY KEY, v TEXT, ts REAL
            );
            CREATE INDEX IF NOT EXISTS idx_touches_email ON touches (email);
            CREATE INDEX IF NOT EXISTS idx_leads_status ON leads (status);
            """
        )
        c.commit()
        from openleads import schema
        schema.migrate(c)

    @property
    def schema_version(self) -> int:
        from openleads import schema
        return schema.current_version(self._conn)

    # --- patterns (deliverability flywheel) -------------------------------- #
    def learn_pattern(self, domain: str, pattern: str) -> None:
        """Record/strengthen a learned local-part pattern for ``domain``."""
        domain = (domain or "").lower().strip()
        if not domain or not pattern:
            return
        with self._lock:
            self._conn.execute(
                "INSERT INTO patterns (domain, pattern, support, updated) VALUES (?,?,1,?) "
                "ON CONFLICT(domain, pattern) DO UPDATE SET support = support + 1, updated = ?",
                (domain, pattern, time.time(), time.time()),
            )
            self._conn.commit()

    def patterns_for(self, domain: str) -> list[dict]:
        """Learned patterns for ``domain``, strongest first."""
        with self._lock:
            rows = self._conn.execute(
                "SELECT pattern, support FROM patterns WHERE domain=? ORDER BY support DESC",
                ((domain or "").lower().strip(),),
            ).fetchall()
        return [dict(r) for r in rows]

    # --- suppression ------------------------------------------------------- #
    def suppress(self, email: str, reason: str) -> None:
        email = (email or "").lower().strip()
        if not email:
            return
        self._conn.execute(
            "INSERT OR REPLACE INTO suppression (email, reason, ts) VALUES (?,?,?)",
            (email, reason, time.time()),
        )
        self._conn.commit()

    def is_suppressed(self, email: str) -> str | None:
        email = (email or "").lower().strip()
        row = self._conn.execute(
            "SELECT reason FROM suppression WHERE email IN (?, ?) ORDER BY email LIMIT 1",
            (email, tombstone(email)),
        ).fetchone()
        return row["reason"] if row else None

    def is_erased(self, email: str) -> bool:
        """True when this person asked to be erased. Only a hash of the address is kept."""
        email = (email or "").lower().strip()
        return bool(email) and self._conn.execute(
            "SELECT 1 FROM suppression WHERE email=?", (tombstone(email),)).fetchone() is not None

    def list_suppressed(self) -> list[dict]:
        rows = self._conn.execute(
            "SELECT email, reason, ts FROM suppression ORDER BY ts DESC"
        ).fetchall()
        return [dict(r) for r in rows]

    # --- leads (local CRM) ------------------------------------------------- #
    def upsert_lead(self, lead: dict) -> bool:
        """Insert/update a lead by email. Returns True if newly inserted.

        Source fields (name, title, tier, location, …) are refreshed on every
        upsert; what a person decided (stage, owner, notes, tags) is never touched.
        """
        from openleads.schema import contact_fields
        from openleads.workspace.stages import STATUS_TO_STAGE
        email = (lead.get("email") or "").lower().strip()
        if not email or self.is_erased(email):
            return False
        now = time.time()
        existing = self._conn.execute(
            "SELECT email, status, data FROM leads WHERE email=?", (email,)
        ).fetchone()
        # Hand edits (see workspace.people.update) survive a search that refinds them.
        edited = {}
        if existing:
            try:
                edited = json.loads(existing["data"] or "{}").get("_edited") or {}
            except (ValueError, AttributeError):
                edited = {}
        if edited:
            lead = {**lead, **edited, "_edited": edited}
        name = (f"{lead.get('first_name','')} {lead.get('last_name','')}").strip() \
            or lead.get("name", "")
        domain = lead.get("domain") or (email.split("@", 1)[1] if "@" in email else "")
        if domain and not lead.get("outreach"):
            # The company's outreach.txt is per domain: a contact added by hand, imported,
            # or refound without a lookup still carries the last reading.
            known = self._account_outreach(domain)
            if known:
                lead = {**lead, "outreach": known}
        status = lead.get("status") or (existing["status"] if existing else STATUS_NEW)
        base = {
            "name": name, "organization": lead.get("organization", ""),
            "title": lead.get("title", ""), "domain": domain, "tier": lead.get("tier", ""),
            "score": int(lead.get("score", 0) or 0), "status": status,
            "source": lead.get("source", ""), "data": json.dumps(lead),
        }
        cols = {**base, **contact_fields(lead)}
        from openleads.schema import sync_account
        with self._lock:
            sync_account(self._conn, domain, lead, now)
            if existing:
                sets = ", ".join(f"{k}=?" for k in cols)
                self._conn.execute(f"UPDATE leads SET {sets}, updated=? WHERE email=?",
                                   (*cols.values(), now, email))
                self._conn.commit()
                return False
            cols.update(email=email, stage=lead.get("stage") or STATUS_TO_STAGE.get(status, "new"),
                        created=now, updated=now)
            marks = ",".join("?" for _ in cols)
            self._conn.execute(f"INSERT INTO leads ({', '.join(cols)}) VALUES ({marks})",
                               tuple(cols.values()))
            src = lead.get("source") or ""
            self._activity(email, "created", f"via {src}" if src else "",
                           {"source": src, "tier": lead.get("tier", "")})
            self._conn.commit()
        return True

    def _account_outreach(self, domain: str) -> dict | None:
        try:
            row = self._conn.execute("SELECT outreach FROM accounts WHERE domain=?",
                                     (domain.lower(),)).fetchone()
        except sqlite3.OperationalError:          # a workspace from before migration 7
            return None
        if not row or not row[0]:
            return None
        try:
            val = json.loads(row[0])
        except ValueError:
            return None
        return val if isinstance(val, dict) else None

    def get_lead(self, email: str) -> dict | None:
        row = self._conn.execute(
            "SELECT * FROM leads WHERE email=?", ((email or "").lower().strip(),)
        ).fetchone()
        return dict(row) if row else None

    def set_status(self, email: str, status: str) -> None:
        """Record a send-status change and move the contact's stage along with it."""
        from openleads.workspace.stages import auto_stage
        email = (email or "").lower().strip()
        row = self._conn.execute("SELECT stage FROM leads WHERE email=?", (email,)).fetchone()
        now = time.time()
        self._conn.execute("UPDATE leads SET status=?, updated=? WHERE email=?",
                           (status, now, email))
        if row is not None:
            new_stage = auto_stage(row["stage"], status)
            if new_stage and new_stage != row["stage"]:
                self._conn.execute("UPDATE leads SET stage=? WHERE email=?", (new_stage, email))
                self._log_stage(email, row["stage"], new_stage, auto=True)
        self._conn.commit()
        if status in SUPPRESSED_STATUSES:
            self.suppress(email, status)
        self._after_status(email, status)

    def _activity(self, email: str, kind: str, summary: str = "", data: dict | None = None) -> None:
        self._conn.execute(
            "INSERT INTO activity (ref_type, ref, kind, summary, data, ts) VALUES (?,?,?,?,?,?)",
            ("contact", email, kind, summary, json.dumps(data or {}), time.time()))

    def _log_stage(self, email: str, old: str, new: str, auto: bool = False) -> None:
        from openleads.workspace.stages import label
        self._activity(email, "stage", f"{label(old or 'new')} → {label(new)}",
                       {"from": old, "to": new, "auto": auto})

    def _after_status(self, email: str, status: str) -> None:
        """Replies, bounces and opt-outs land in the timeline and stop every sequence."""
        stop = {STATUS_REPLIED: "replied", STATUS_BOUNCED: "bounced",
                STATUS_UNSUB: "unsubscribed", STATUS_DNC: "unsubscribed"}.get(status)
        if not stop:
            return
        if status in (STATUS_REPLIED, STATUS_BOUNCED):
            self._activity(email, status)
        now = time.time()
        self._conn.execute(
            "UPDATE enrollments SET status=?, finished=?, next_due=NULL "
            "WHERE email=? AND status IN ('active', 'paused')", (stop, now, email))
        self._conn.commit()
        if status == STATUS_REPLIED:
            self._reply_task(email)

    def _reply_task(self, email: str) -> None:
        """A reply deserves an answer: put a high-priority task in the queue, once."""
        open_task = self._conn.execute(
            "SELECT 1 FROM tasks WHERE contact=? AND status='open' AND title LIKE 'Reply to %'",
            (email,)).fetchone()
        if open_task:
            return
        from openleads.workspace import tasks
        lead = self.get_lead(email) or {}
        who = lead.get("name") or lead.get("first_name") or email
        tasks.create(self, f"Reply to {who}", kind="email", contact=email, due="now",
                     priority="high", note="They replied to your outreach.")

    def backup(self, dest) -> dict:
        """Write a consistent copy of the whole database to ``dest`` (SQLite's online
        backup API — safe while the dashboard or scheduler is writing)."""
        dest = Path(dest).expanduser()
        if dest.is_dir() or not dest.suffix:        # a folder (made if missing): timestamped name
            dest.mkdir(parents=True, exist_ok=True)
            stamp, n = time.strftime("%Y%m%d-%H%M%S"), 1
            folder, dest = dest, dest / f"openleads-{stamp}.db"
            while dest.exists():                    # two backups in the same second
                n += 1
                dest = folder / f"openleads-{stamp}-{n}.db"
        if dest.exists():
            raise ValueError(f"{dest} already exists")
        dest.parent.mkdir(parents=True, exist_ok=True)
        with self._lock:
            target = sqlite3.connect(str(dest))
            try:
                self._conn.backup(target)
            finally:
                target.close()
        try:
            dest.chmod(0o600)            # it holds your contacts; keep it private
        except OSError:
            pass
        return {"path": str(dest), "bytes": dest.stat().st_size}

    def list_leads(self, status: str | None = None, limit: int = 1000) -> list[dict]:
        if status:
            rows = self._conn.execute(
                "SELECT * FROM leads WHERE status=? ORDER BY updated DESC LIMIT ?",
                (status, limit),
            ).fetchall()
        else:
            rows = self._conn.execute(
                "SELECT * FROM leads ORDER BY updated DESC LIMIT ?", (limit,)
            ).fetchall()
        return [dict(r) for r in rows]

    def lead_counts(self) -> dict:
        rows = self._conn.execute(
            "SELECT status, COUNT(*) AS n FROM leads GROUP BY status"
        ).fetchall()
        return {r["status"]: r["n"] for r in rows}

    # --- touches (send log) ------------------------------------------------ #
    def record_touch(self, email: str, status: str, subject: str = "",
                     campaign: str = "", step: int = 1, message_id: str = "",
                     error: str = "") -> None:
        now = time.time()
        email = (email or "").lower().strip()
        self._conn.execute(
            "INSERT INTO touches (email, campaign, step, subject, status, message_id, "
            "error, ts) VALUES (?,?,?,?,?,?,?,?)",
            (email, campaign, step, subject, status, message_id, error, now),
        )
        if status == STATUS_SENT:
            self._conn.execute("UPDATE leads SET last_contacted=? WHERE email=?", (now, email))
        self._conn.commit()

    def touches_for(self, email: str) -> list[dict]:
        rows = self._conn.execute(
            "SELECT * FROM touches WHERE email=? ORDER BY ts ASC",
            ((email or "").lower().strip(),),
        ).fetchall()
        return [dict(r) for r in rows]

    def sent_today(self) -> int:
        """How many emails were actually sent since local midnight (for warmup caps)."""
        start = datetime.combine(date.today(), datetime.min.time()).timestamp()
        row = self._conn.execute(
            "SELECT COUNT(*) AS n FROM touches WHERE status=? AND ts>=?",
            (STATUS_SENT, start),
        ).fetchone()
        return row["n"] if row else 0

    def sent_total(self) -> int:
        row = self._conn.execute(
            "SELECT COUNT(*) AS n FROM touches WHERE status=?", (STATUS_SENT,)
        ).fetchone()
        return row["n"] if row else 0

    def first_send_date(self) -> date | None:
        row = self._conn.execute(
            "SELECT MIN(ts) AS t FROM touches WHERE status=?", (STATUS_SENT,)
        ).fetchone()
        if not row or not row["t"]:
            return None
        return datetime.fromtimestamp(row["t"]).date()

    # --- key/value state --------------------------------------------------- #
    def kv_get(self, key: str, default=None):
        row = self._conn.execute("SELECT v FROM kv WHERE k=?", (key,)).fetchone()
        if not row:
            return default
        try:
            return json.loads(row["v"])
        except (ValueError, TypeError):
            return default

    def kv_set(self, key: str, value) -> None:
        self._conn.execute(
            "INSERT OR REPLACE INTO kv (k, v, ts) VALUES (?,?,?)",
            (key, json.dumps(value), time.time()),
        )
        self._conn.commit()

    # --- campaigns --------------------------------------------------------- #
    def save_campaign(self, name: str, data: dict) -> None:
        now = time.time()
        self._conn.execute(
            "INSERT INTO campaigns (name, data, created, updated) VALUES (?,?,?,?) "
            "ON CONFLICT(name) DO UPDATE SET data=?, updated=?",
            (name, json.dumps(data), now, now, json.dumps(data), now),
        )
        self._conn.commit()

    def list_campaigns(self) -> list[dict]:
        rows = self._conn.execute(
            "SELECT name, data, created, updated FROM campaigns ORDER BY updated DESC"
        ).fetchall()
        out = []
        for r in rows:
            d = dict(r)
            try:
                d["data"] = json.loads(d["data"])
            except (ValueError, TypeError):
                d["data"] = {}
            out.append(d)
        return out

    def get_campaign(self, name: str) -> dict | None:
        row = self._conn.execute(
            "SELECT name, data FROM campaigns WHERE name=?", (name,)
        ).fetchone()
        if not row:
            return None
        d = dict(row)
        try:
            d["data"] = json.loads(d["data"])
        except (ValueError, TypeError):
            d["data"] = {}
        return d

    def delete_campaign(self, name: str) -> bool:
        cur = self._conn.execute("DELETE FROM campaigns WHERE name=?", (name,))
        self._conn.commit()
        return cur.rowcount > 0

    def close(self) -> None:
        # Under the lock: a search returns before its last resolver threads finish,
        # and closing the connection while one of them is inside a query crashed
        # the interpreter (SQLite use-after-close). Later calls raise instead.
        with self._lock:
            try:
                self._conn.close()
            except Exception:
                pass
