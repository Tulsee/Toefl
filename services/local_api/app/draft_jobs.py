"""Keep one local authoring job active and expose its status to the learner."""

from __future__ import annotations

import os
import secrets
import sqlite3
import subprocess
import sys
from contextlib import closing

from fastapi import HTTPException

from . import config, content, db


def history(conn: sqlite3.Connection) -> list[dict]:
    return [dict(row) for row in conn.execute(
        "SELECT * FROM draft_job ORDER BY created_at DESC, id DESC LIMIT 20"
    )]


def recover(conn: sqlite3.Connection) -> None:
    """A pack published atomically to staging is still available after a restart."""
    with db.tx(conn):
        for row in conn.execute("SELECT id FROM draft_job WHERE status='running'").fetchall():
            pack = config.DATA_DIR / "draft-packs" / row["id"] / "manifest.json"
            ready = pack.is_file()
            conn.execute("UPDATE draft_job SET status=?, detail=?, finished_at=? WHERE id=?",
                         ("ready" if ready else "failed",
                          "Draft staged for review." if ready else "The app restarted before generation finished.",
                          db.iso(db.utcnow()), row["id"]))


def start(conn: sqlite3.Connection, task: str, level: str, topic: str) -> str:
    if task not in content.TASK_SECTION:
        raise HTTPException(422, "Choose a valid TOEFL task type.")
    job_id = f"app-draft-{secrets.token_hex(8)}"
    try:
        conn.execute(
            """INSERT INTO draft_job(id, task, level, topic, status, created_at)
               VALUES (?, ?, ?, ?, 'running', ?)""",
            (job_id, task, level, topic, db.iso(db.utcnow())),
        )
    except sqlite3.IntegrityError as exc:
        raise HTTPException(409, "A draft is already running. Wait for it to finish.") from exc
    return job_id


def generate(job_id: str, task: str, level: str, topic: str) -> None:
    command = [sys.executable, str(config.ROOT / "scripts" / "draft_content.py"), task, job_id,
               "--level", level, f"--topic={topic}", "--count", "1"]
    env = {**os.environ, "BANDWISE_DATA_DIR": str(config.DATA_DIR.resolve()), "PYTHONIOENCODING": "utf-8"}
    if model := os.environ.get("BANDWISE_DRAFT_MODEL"):
        command.extend(("--model", model))
    manifest = config.DATA_DIR / "draft-packs" / job_id / "manifest.json"
    status = "failed"
    try:
        completed = subprocess.run(command, cwd=config.ROOT, env=env, capture_output=True, encoding="utf-8",
                                   errors="replace", timeout=900, check=False,
                                   creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        if completed.returncode == 0 and manifest.is_file():
            status, detail = "ready", "Draft staged for review."
        else:
            lines = completed.stderr.strip().splitlines()
            detail = lines[-1][:450] if lines else "The local generator did not produce a draft."
    except subprocess.TimeoutExpired:
        detail = "The local generator exceeded its time limit."
    except OSError:
        detail = "The local generator could not start. Check the app installation."
    with closing(db.connect()) as conn:
        conn.execute("UPDATE draft_job SET status=?, detail=?, finished_at=? WHERE id=? AND status='running'",
                     (status, detail, db.iso(db.utcnow()), job_id))
