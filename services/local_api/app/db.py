"""SQLite storage: connection, versioned migrations, transactions and settings."""

from __future__ import annotations

import json
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from typing import Any, Iterator

from . import config

MIGRATIONS: list[str] = [
    """
    CREATE TABLE meta (key TEXT PRIMARY KEY, value TEXT NOT NULL);

    CREATE TABLE content_pack (
        id TEXT PRIMARY KEY, version TEXT NOT NULL, title TEXT NOT NULL, profile TEXT NOT NULL,
        checksum TEXT NOT NULL, imported_at TEXT NOT NULL, manifest TEXT NOT NULL
    );

    CREATE TABLE task_group (
        id TEXT NOT NULL, revision INTEGER NOT NULL, pack_id TEXT NOT NULL, task TEXT NOT NULL,
        section TEXT NOT NULL, level TEXT NOT NULL, topic TEXT NOT NULL,
        reserved INTEGER NOT NULL DEFAULT 0, active INTEGER NOT NULL DEFAULT 1,
        review_state TEXT NOT NULL, data TEXT NOT NULL, data_hash TEXT NOT NULL,
        PRIMARY KEY (id, revision)
    );
    CREATE INDEX idx_task_group_task ON task_group(task, active, reserved);

    CREATE TABLE session (
        id TEXT PRIMARY KEY, kind TEXT NOT NULL, mode TEXT NOT NULL, title TEXT NOT NULL,
        task TEXT, section TEXT, form_id TEXT, profile TEXT NOT NULL, seed INTEGER NOT NULL,
        status TEXT NOT NULL, current_part INTEGER NOT NULL DEFAULT 0,
        created_at TEXT NOT NULL, completed_at TEXT
    );

    CREATE TABLE session_part (
        session_id TEXT NOT NULL REFERENCES session(id) ON DELETE CASCADE,
        idx INTEGER NOT NULL, section TEXT NOT NULL, label TEXT NOT NULL, module TEXT NOT NULL,
        status TEXT NOT NULL, time_limit_s INTEGER, branch_limits TEXT,
        started_at TEXT, deadline TEXT, submitted_at TEXT,
        groups TEXT NOT NULL, candidates TEXT, route TEXT, result TEXT,
        PRIMARY KEY (session_id, idx)
    );

    CREATE TABLE response (
        session_id TEXT NOT NULL REFERENCES session(id) ON DELETE CASCADE,
        item_key TEXT NOT NULL, group_id TEXT NOT NULL, group_rev INTEGER NOT NULL,
        value TEXT NOT NULL, request_id TEXT, seq INTEGER NOT NULL DEFAULT 0, updated_at TEXT NOT NULL,
        PRIMARY KEY (session_id, item_key)
    );

    CREATE TABLE recording (
        id TEXT PRIMARY KEY,
        session_id TEXT NOT NULL REFERENCES session(id) ON DELETE CASCADE,
        item_key TEXT NOT NULL, path TEXT NOT NULL, mime TEXT NOT NULL, bytes INTEGER NOT NULL,
        duration_ms INTEGER, created_at TEXT NOT NULL
    );
    CREATE UNIQUE INDEX idx_recording_item ON recording(session_id, item_key);

    CREATE TABLE exposure (
        group_id TEXT NOT NULL,
        session_id TEXT NOT NULL REFERENCES session(id) ON DELETE CASCADE,
        seen_at TEXT NOT NULL, first_seen INTEGER NOT NULL,
        PRIMARY KEY (group_id, session_id)
    );

    CREATE TABLE grade (
        session_id TEXT NOT NULL REFERENCES session(id) ON DELETE CASCADE,
        item_key TEXT NOT NULL, method TEXT NOT NULL,
        group_id TEXT NOT NULL, group_rev INTEGER NOT NULL, task TEXT NOT NULL, section TEXT NOT NULL,
        score REAL NOT NULL, max_score REAL NOT NULL, correct INTEGER,
        first_seen INTEGER NOT NULL, assisted INTEGER NOT NULL,
        detail TEXT NOT NULL, created_at TEXT NOT NULL, updated_at TEXT NOT NULL,
        PRIMARY KEY (session_id, item_key, method)
    );
    CREATE INDEX idx_grade_task ON grade(task, method);
    """,
    """
    CREATE TABLE mistake_review (
        session_id TEXT NOT NULL REFERENCES session(id) ON DELETE CASCADE,
        item_key TEXT NOT NULL,
        PRIMARY KEY (session_id, item_key)
    );
    """,
    """
    CREATE TABLE official_result (
        taken_on TEXT PRIMARY KEY,
        reading REAL NOT NULL,
        listening REAL NOT NULL,
        writing REAL NOT NULL,
        speaking REAL NOT NULL,
        overall REAL NOT NULL,
        profile TEXT NOT NULL
    );
    """,
    """
    CREATE TABLE draft_job (
        id TEXT PRIMARY KEY,
        task TEXT NOT NULL,
        level TEXT NOT NULL,
        topic TEXT NOT NULL,
        status TEXT NOT NULL CHECK (status IN ('running', 'ready', 'failed')),
        detail TEXT,
        created_at TEXT NOT NULL,
        finished_at TEXT
    );
    CREATE UNIQUE INDEX draft_job_single_active ON draft_job((1)) WHERE status='running';
    """,
    """
    CREATE TABLE daily_practice (
        session_id TEXT PRIMARY KEY REFERENCES session(id) ON DELETE CASCADE,
        skill TEXT NOT NULL
    );
    """,
]

DEFAULT_SETTINGS: dict[str, Any] = {
    "name": "",
    "goal_overall": 5.5,
    "exam_date": None,
    "section_minimums": {},
    "onboarded": False,
}


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def iso(dt: datetime | None) -> str | None:
    return dt.isoformat(timespec="milliseconds") if dt else None


def parse_iso(value: str | None) -> datetime | None:
    return datetime.fromisoformat(value) if value else None


def connect() -> sqlite3.Connection:
    config.DATA_DIR.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(config.db_path(), timeout=10, isolation_level=None, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA foreign_keys=ON")
    conn.execute("PRAGMA busy_timeout=5000")
    return conn


@contextmanager
def tx(conn: sqlite3.Connection) -> Iterator[sqlite3.Connection]:
    """Short write transaction. Nested use joins the outer transaction."""
    if conn.in_transaction:
        yield conn
        return
    conn.execute("BEGIN IMMEDIATE")
    try:
        yield conn
    except BaseException:
        conn.execute("ROLLBACK")
        raise
    conn.execute("COMMIT")


def migrate(conn: sqlite3.Connection) -> int:
    conn.execute("CREATE TABLE IF NOT EXISTS schema_version (version INTEGER NOT NULL)")
    row = conn.execute("SELECT version FROM schema_version").fetchone()
    current = row[0] if row else 0
    for version in range(current + 1, len(MIGRATIONS) + 1):
        script = (
            "BEGIN;\n" + MIGRATIONS[version - 1] +
            f"\nDELETE FROM schema_version;\nINSERT INTO schema_version VALUES ({version});\nCOMMIT;"
        )
        try:
            conn.executescript(script)
        except Exception:
            if conn.in_transaction:
                conn.execute("ROLLBACK")
            raise
    return len(MIGRATIONS)


def get_settings(conn: sqlite3.Connection) -> dict[str, Any]:
    settings = dict(DEFAULT_SETTINGS)
    for row in conn.execute("SELECT key, value FROM meta WHERE key LIKE 'setting.%'"):
        settings[row["key"].removeprefix("setting.")] = json.loads(row["value"])
    return settings


def put_settings(conn: sqlite3.Connection, patch: dict[str, Any]) -> dict[str, Any]:
    with tx(conn):
        for key, value in patch.items():
            if key not in DEFAULT_SETTINGS:
                continue
            conn.execute(
                "INSERT INTO meta(key, value) VALUES (?, ?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",
                (f"setting.{key}", json.dumps(value)),
            )
    return get_settings(conn)
