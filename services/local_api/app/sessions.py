"""Exam engine: building sessions, saved deadlines, adaptive routing, responses, marking and review."""

from __future__ import annotations

import json
import os
import random
import re
import sqlite3
import uuid
from datetime import timedelta
from typing import Any

from fastapi import HTTPException

from . import config, content, db, generation, marking
from .profile import load_profile

SAVE_GRACE_S = 3        # late saves allowed after the deadline (network jitter)
UPLOAD_GRACE_S = 20     # recordings finish uploading after the last response window
EXPIRE_GRACE_S = 20     # an abandoned timed part is auto-submitted after this
ITEM_KEY_RE = re.compile(r"^[A-Za-z0-9_.-]+:[A-Za-z0-9_.-]+$")
AUDIO_TYPES = {
    "audio/webm": ".webm",
    "audio/ogg": ".ogg",
    "audio/mp4": ".m4a",
    "audio/mpeg": ".mp3",
    "audio/wav": ".wav",
    "audio/x-wav": ".wav",
}


def _err(status: int, code: str, message: str) -> None:
    raise HTTPException(status, {"code": code, "message": message})


def _new_id() -> str:
    return uuid.uuid4().hex[:16]


def _now():
    return db.utcnow()


def _session_row(conn: sqlite3.Connection, sid: str) -> sqlite3.Row:
    row = conn.execute("SELECT * FROM session WHERE id=?", (sid,)).fetchone()
    if row is None:
        _err(404, "not_found", "Session not found.")
    return row


def _part_rows(conn: sqlite3.Connection, sid: str) -> list[sqlite3.Row]:
    return conn.execute("SELECT * FROM session_part WHERE session_id=? ORDER BY idx", (sid,)).fetchall()


def _part_row(conn: sqlite3.Connection, sid: str, idx: int) -> sqlite3.Row:
    row = conn.execute("SELECT * FROM session_part WHERE session_id=? AND idx=?", (sid, idx)).fetchone()
    if row is None:
        _err(404, "not_found", "Part not found.")
    return row


def _groups(part: sqlite3.Row) -> list[tuple[str, int]]:
    return [(g[0], int(g[1])) for g in json.loads(part["groups"])]


def _rec_ref(row: sqlite3.Row) -> dict[str, Any]:
    return {
        "id": row["id"],
        "url": f"/api/recordings/{row['id']}",
        "mime": row["mime"],
        "duration_ms": row["duration_ms"],
    }


# --------------------------------------------------------------------------- selection
def _exposure_map(conn: sqlite3.Connection) -> dict[str, str]:
    rows = conn.execute("SELECT group_id, MAX(seen_at) AS last FROM exposure GROUP BY group_id")
    return {r["group_id"]: r["last"] for r in rows}


def pick_groups(conn: sqlite3.Connection, task: str, count: int, rng: random.Random, *,
                skill: str | None = None, level: str | None = None, unseen_only: bool = False) -> list[list[Any]]:
    """Prefer unseen practice groups; then the least recently seen. Reserved groups are never used."""
    pool = conn.execute(
        """SELECT id, revision FROM task_group WHERE task=? AND active=1 AND reserved=0
           AND (? IS NULL OR level=?) ORDER BY id""", (task, level, level)
    ).fetchall()
    if skill:
        pool = [r for r in pool if skill in content.group_skills(content.get_group(conn, r["id"], r["revision"])[0])]
    seen = _exposure_map(conn)
    unseen = [r for r in pool if r["id"] not in seen]
    rng.shuffle(unseen)
    if unseen_only:
        return [[r["id"], r["revision"]] for r in unseen[:count]]
    repeats = sorted((r for r in pool if r["id"] in seen), key=lambda r: seen[r["id"]])
    return [[r["id"], r["revision"]] for r in (unseen + repeats)[:count]]


def _seconds_for(conn: sqlite3.Connection, groups: list[list[Any]]) -> int:
    total = 0
    for gid, rev in groups:
        group, pack_id = content.get_group(conn, gid, rev)
        total += content.group_seconds(group, pack_id)
    return total


# --------------------------------------------------------------------------- creation
def _create(conn: sqlite3.Connection, *, kind: str, mode: str, title: str, parts: list[dict[str, Any]],
            task: str | None = None, section: str | None = None, form_id: str | None = None) -> str:
    sid = _new_id()
    now = db.iso(_now())
    with db.tx(conn):
        conn.execute(
            """INSERT INTO session(id, kind, mode, title, task, section, form_id, profile, seed, status,
                 current_part, created_at) VALUES (?,?,?,?,?,?,?,?,?,'active',0,?)""",
            (sid, kind, mode, title, task, section, form_id, config.PROFILE_ID, random.randrange(1 << 30), now),
        )
        for idx, part in enumerate(parts):
            conn.execute(
                """INSERT INTO session_part(session_id, idx, section, label, module, status, time_limit_s,
                     branch_limits, groups, candidates) VALUES (?,?,?,?,?,'pending',?,?,?,?)""",
                (sid, idx, part["section"], part["label"], part["module"], part.get("time_limit_s"),
                 json.dumps(part["branch_limits"]) if part.get("branch_limits") else None,
                 json.dumps(part.get("groups", [])),
                 json.dumps(part["candidates"]) if part.get("candidates") else None),
            )
    return sid


def create_drill(conn: sqlite3.Connection, task: str, mode: str, *, skill: str | None = None,
                 level: str | None = None, unseen_only: bool = False) -> str:
    tasks = load_profile()["tasks"]
    if task not in tasks:
        _err(404, "unknown_task", "Unknown task.")
    info = tasks[task]
    groups = pick_groups(conn, task, info["drill_groups"], random.Random(),
                         skill=skill, level=level, unseen_only=unseen_only)
    if not groups:
        prefix = "No unseen sets" if unseen_only else "No sets"
        _err(409, "no_content", f"{prefix} available for {info['name']} with these filters.")
    return _create_drill_from_groups(conn, task, mode, info, groups)


def create_generated_drill(conn: sqlite3.Connection) -> str:
    task = "build_sentence"
    with db.tx(conn):
        groups = generation.sentence_drill(conn)
        return _create_drill_from_groups(conn, task, "guided", load_profile()["tasks"][task], groups)


def _create_drill_from_groups(conn: sqlite3.Connection, task: str, mode: str, info: dict[str, Any],
                              groups: list[list[Any]]) -> str:
    section = info["section"]
    if mode == "guided":
        parts = [
            {"section": section, "module": "drill",
             "label": info["name"] if len(groups) == 1 else f"{info['name']} · {i + 1} of {len(groups)}",
             "time_limit_s": None, "groups": [g]}
            for i, g in enumerate(groups)
        ]
    else:
        parts = [{"section": section, "label": info["name"], "module": "drill",
                  "time_limit_s": _seconds_for(conn, groups), "groups": groups}]
    return _create(conn, kind="drill", mode=mode, title=info["name"], parts=parts, task=task, section=section)


def create_section_test(conn: sqlite3.Connection, section: str) -> str:
    profile = load_profile()
    blocks = profile["section_tests"].get(section)
    if blocks is None:
        _err(404, "unknown_section", "Unknown section.")
    rng = random.Random()
    parts = []
    for block in blocks:
        groups: list[list[Any]] = []
        for task, count in block["tasks"]:
            groups += pick_groups(conn, task, count, rng)
        if groups:
            parts.append({"section": section, "label": block["label"], "module": "linear",
                          "time_limit_s": _seconds_for(conn, groups), "groups": groups})
    if not parts:
        _err(409, "no_content", "There is not enough content for this section yet.")
    name = profile["sections"][section]["name"]
    return _create(conn, kind="section", mode="timed", title=f"{name} section test", parts=parts, section=section)


def create_form_session(conn: sqlite3.Connection, form_id: str) -> str:
    form = content.get_form(form_id)
    if form is None:
        _err(404, "unknown_form", "Unknown test form.")
    if form.get("kind", "mock") == "mock":
        if not content.form_is_reviewed(conn, form):
            _err(409, "form_unreviewed", "This mock needs editorial review before it can be taken.")
        if content.mock_layout_errors(form):
            _err(409, "form_incomplete", "This mock's sections or adaptive branches are incomplete.")

    def resolve(ids: list[str]) -> list[list[Any]]:
        out = []
        for gid in ids:
            row = conn.execute("SELECT id, revision FROM task_group WHERE id=? AND active=1", (gid,)).fetchone()
            if row is None:
                _err(409, "form_incomplete", f"Content for this test is missing ({gid}).")
            out.append([row["id"], row["revision"]])
        return out

    parts = []
    for part in form["parts"]:
        limit = part.get("time_limit_s")
        if part["module"] == "stage2":
            candidates = {branch: resolve(ids) for branch, ids in part["candidates"].items()}
            limits = limit if isinstance(limit, dict) else {b: limit for b in candidates}
            parts.append({"section": part["section"], "label": part["label"], "module": "stage2",
                          "time_limit_s": None, "branch_limits": limits, "groups": [], "candidates": candidates})
        else:
            groups = resolve(part["groups"])
            parts.append({"section": part["section"], "label": part["label"], "module": part["module"],
                          "time_limit_s": limit or _seconds_for(conn, groups), "groups": groups})
    return _create(conn, kind=form.get("kind", "mock"), mode="timed", title=form["title"],
                   parts=parts, form_id=form_id)


# --------------------------------------------------------------------------- state
def _maybe_expire(conn: sqlite3.Connection, sid: str) -> None:
    """Submit a timed part whose saved deadline passed while the learner was away."""
    session = _session_row(conn, sid)
    if session["status"] != "active":
        return
    part = conn.execute(
        "SELECT * FROM session_part WHERE session_id=? AND idx=?", (sid, session["current_part"])
    ).fetchone()
    if part and part["status"] == "active" and part["deadline"]:
        if _now() > db.parse_iso(part["deadline"]) + timedelta(seconds=EXPIRE_GRACE_S):
            submit_part(conn, sid, part["idx"], expired=True)


def _part_info(part: sqlite3.Row, session: sqlite3.Row) -> dict[str, Any]:
    result = json.loads(part["result"]) if part["result"] else None
    finished = session["status"] == "submitted"
    groups = json.loads(part["groups"])
    if not groups and part["candidates"]:
        groups = next(iter(json.loads(part["candidates"]).values()))
    return {
        "idx": part["idx"],
        "section": part["section"],
        "label": part["label"],
        "module": part["module"],
        "status": part["status"],
        "time_limit_s": part["time_limit_s"],
        "started_at": part["started_at"],
        "deadline": part["deadline"],
        "submitted_at": part["submitted_at"],
        "group_count": len(groups),
        "route": part["route"] if finished else None,
        "result": result if (finished or session["mode"] == "guided") else None,
    }


def session_state(conn: sqlite3.Connection, sid: str) -> dict[str, Any]:
    _maybe_expire(conn, sid)
    session = _session_row(conn, sid)
    parts = _part_rows(conn, sid)
    state: dict[str, Any] = {
        "id": session["id"],
        "kind": session["kind"],
        "mode": session["mode"],
        "title": session["title"],
        "task": session["task"],
        "section": session["section"],
        "status": session["status"],
        "current_part": session["current_part"],
        "created_at": session["created_at"],
        "completed_at": session["completed_at"],
        "server_now": db.iso(_now()),
        "parts": [_part_info(p, session) for p in parts],
        "active": None,
    }
    if session["status"] == "active" and session["current_part"] < len(parts):
        part = parts[session["current_part"]]
        if part["status"] == "active":
            groups = _groups(part)
            views = []
            for gid, rev in groups:
                group, pack_id = content.get_group(conn, gid, rev)
                views.append(content.public_view(group, pack_id))
            gids = {gid for gid, _ in groups}
            responses = {
                r["item_key"]: json.loads(r["value"])
                for r in conn.execute("SELECT item_key, group_id, value FROM response WHERE session_id=?", (sid,))
                if r["group_id"] in gids
            }
            recordings = {
                r["item_key"]: _rec_ref(r)
                for r in conn.execute("SELECT * FROM recording WHERE session_id=?", (sid,))
                if r["item_key"].split(":", 1)[0] in gids
            }
            state["active"] = {"idx": part["idx"], "groups": views, "responses": responses,
                               "recordings": recordings}
    return state


def start_part(conn: sqlite3.Connection, sid: str, idx: int) -> dict[str, Any]:
    with db.tx(conn):
        session = _session_row(conn, sid)
        if session["status"] != "active":
            _err(409, "session_closed", "This session has finished.")
        if idx != session["current_part"]:
            _err(409, "not_current", "That part is not the current one.")
        part = _part_row(conn, sid, idx)
        if part["status"] == "pending":
            now = _now()
            deadline = now + timedelta(seconds=part["time_limit_s"]) if part["time_limit_s"] else None
            conn.execute(
                "UPDATE session_part SET status='active', started_at=?, deadline=? WHERE session_id=? AND idx=?",
                (db.iso(now), db.iso(deadline), sid, idx),
            )
    return session_state(conn, sid)


# --------------------------------------------------------------------------- answers
def _locate(conn: sqlite3.Connection, session: sqlite3.Row, item_key: str) -> tuple[sqlite3.Row, str, int, str, Any]:
    if not ITEM_KEY_RE.match(item_key):
        _err(422, "bad_item", "Malformed item key.")
    gid, iid = item_key.split(":", 1)
    part = _part_row(conn, session["id"], session["current_part"])
    rev = next((r for g, r in _groups(part) if g == gid), None)
    if rev is None:
        _err(409, "not_in_part", "That question is not part of the current section.")
    group, _ = content.get_group(conn, gid, rev)
    if iid not in content.item_ids(group):
        _err(422, "bad_item", "Unknown question.")
    return part, gid, rev, iid, group


def _check_open(part: sqlite3.Row, grace_s: int) -> None:
    if part["status"] != "active":
        _err(409, "part_closed", "This part is not open for answers.")
    if part["deadline"] and _now() > db.parse_iso(part["deadline"]) + timedelta(seconds=grace_s):
        _err(409, "time_expired", "Time is up for this part.")


def save_response(conn: sqlite3.Connection, sid: str, item_key: str, value: Any,
                  request_id: str | None, seq: int) -> dict[str, Any]:
    raw = json.dumps(value, ensure_ascii=False)
    if len(raw) > 60_000:
        _err(413, "too_large", "Response is too long.")
    with db.tx(conn):
        session = _session_row(conn, sid)
        if session["status"] != "active":
            _err(409, "session_closed", "This session has finished.")
        part, gid, rev, _, _ = _locate(conn, session, item_key)
        _check_open(part, SAVE_GRACE_S)
        existing = conn.execute(
            "SELECT request_id, seq FROM response WHERE session_id=? AND item_key=?", (sid, item_key)
        ).fetchone()
        if existing and request_id and existing["request_id"] == request_id:
            return {"ok": True, "duplicate": True}
        if existing and seq < existing["seq"]:
            return {"ok": True, "stale": True}
        conn.execute(
            """INSERT INTO response(session_id, item_key, group_id, group_rev, value, request_id, seq, updated_at)
               VALUES (?,?,?,?,?,?,?,?)
               ON CONFLICT(session_id, item_key) DO UPDATE SET value=excluded.value,
                 request_id=excluded.request_id, seq=excluded.seq, updated_at=excluded.updated_at""",
            (sid, item_key, gid, rev, raw, request_id, seq, db.iso(_now())),
        )
    return {"ok": True}


def save_recording(conn: sqlite3.Connection, sid: str, item_key: str, mime: str, data: bytes,
                   duration_ms: int | None) -> dict[str, Any]:
    mime = mime.split(";")[0].strip().lower()
    if mime not in AUDIO_TYPES:
        _err(415, "bad_audio", "Unsupported audio format.")
    if len(data) > config.MAX_RECORDING_BYTES:
        _err(413, "too_large", "Recording is too large.")
    if len(data) < 64:
        _err(422, "empty_audio", "The recording is empty.")
    with db.tx(conn):
        session = _session_row(conn, sid)
        if session["status"] != "active":
            _err(409, "session_closed", "This session has finished.")
        part, gid, rev, _, group = _locate(conn, session, item_key)
        if group.task not in ("listen_repeat", "interview"):
            _err(422, "not_speaking", "Recordings are only accepted for speaking tasks.")
        _check_open(part, UPLOAD_GRACE_S)
        rid = _new_id()
        folder = config.recordings_dir() / sid
        folder.mkdir(parents=True, exist_ok=True)
        safe = re.sub(r"[^A-Za-z0-9_-]", "_", item_key)
        final = folder / f"{safe}{AUDIO_TYPES[mime]}"
        temp = folder / f".{safe}.{rid}.part"
        temp.write_bytes(data)
        old = conn.execute("SELECT path FROM recording WHERE session_id=? AND item_key=?", (sid, item_key)).fetchone()
        os.replace(temp, final)
        if old and old["path"] != str(final.relative_to(config.DATA_DIR)):
            (config.DATA_DIR / old["path"]).unlink(missing_ok=True)
        conn.execute("DELETE FROM recording WHERE session_id=? AND item_key=?", (sid, item_key))
        now = db.iso(_now())
        conn.execute(
            """INSERT INTO recording(id, session_id, item_key, path, mime, bytes, duration_ms, created_at)
               VALUES (?,?,?,?,?,?,?,?)""",
            (rid, sid, item_key, str(final.relative_to(config.DATA_DIR)), mime, len(data), duration_ms, now),
        )
        value = json.dumps({"recording_id": rid, "duration_ms": duration_ms})
        conn.execute(
            """INSERT INTO response(session_id, item_key, group_id, group_rev, value, request_id, seq, updated_at)
               VALUES (?,?,?,?,?,NULL,0,?)
               ON CONFLICT(session_id, item_key) DO UPDATE SET value=excluded.value, updated_at=excluded.updated_at""",
            (sid, item_key, gid, rev, value, now),
        )
        row = conn.execute("SELECT * FROM recording WHERE id=?", (rid,)).fetchone()
    return _rec_ref(row)


def recording_file(conn: sqlite3.Connection, rid: str) -> tuple[str, str]:
    row = conn.execute("SELECT path, mime FROM recording WHERE id=?", (rid,)).fetchone()
    if row is None:
        _err(404, "not_found", "Recording not found.")
    return str(config.DATA_DIR / row["path"]), row["mime"]


# --------------------------------------------------------------------------- submission
def submit_part(conn: sqlite3.Connection, sid: str, idx: int, expired: bool = False) -> dict[str, Any]:
    threshold = load_profile()["routing"]["threshold"]
    with db.tx(conn):
        session = _session_row(conn, sid)
        part = _part_row(conn, sid, idx)
        if part["status"] == "submitted":
            result = json.loads(part["result"])
        else:
            if session["status"] != "active" or idx != session["current_part"]:
                _err(409, "not_current", "That part is not the current one.")
            now_s = db.iso(_now())
            assisted = 1 if session["mode"] == "guided" else 0
            correct = total = open_items = 0
            for gid, rev in _groups(part):
                group, _ = content.get_group(conn, gid, rev)
                prior = conn.execute(
                    "SELECT 1 FROM exposure WHERE group_id=? AND session_id<>? LIMIT 1", (gid, sid)
                ).fetchone()
                first_seen = 0 if prior else 1
                conn.execute(
                    "INSERT OR IGNORE INTO exposure(group_id, session_id, seen_at, first_seen) VALUES (?,?,?,?)",
                    (gid, sid, now_s, first_seen),
                )
                responses = {
                    r["item_key"].split(":", 1)[1]: json.loads(r["value"])
                    for r in conn.execute(
                        "SELECT item_key, value FROM response WHERE session_id=? AND group_id=?", (sid, gid)
                    )
                }
                for iid, mark in marking.mark_group(group, responses).items():
                    conn.execute(
                        """INSERT OR REPLACE INTO grade(session_id, item_key, method, group_id, group_rev, task,
                             section, score, max_score, correct, first_seen, assisted, detail, created_at, updated_at)
                           VALUES (?,?,'auto',?,?,?,?,?,?,?,?,?,?,?,?)""",
                        (sid, f"{gid}:{iid}", gid, rev, group.task, content.TASK_SECTION[group.task],
                         mark["score"], mark["max_score"], int(mark["correct"]), first_seen, assisted,
                         json.dumps(mark["detail"]), now_s, now_s),
                    )
                    total += 1
                    correct += int(mark["correct"])
                if group.task in content.OPEN_TASKS:
                    open_items += len(content.item_ids(group))
            result = {"correct": correct, "total": total, "open_items": open_items, "expired": expired}

            parts = _part_rows(conn, sid)
            if part["module"] == "routing":
                ratio = correct / total if total else 0.0
                branch = "upper" if ratio >= threshold else "lower"
                for nxt in parts:
                    if (nxt["idx"] > idx and nxt["section"] == part["section"] and nxt["module"] == "stage2"
                            and nxt["status"] == "pending"):
                        candidates = json.loads(nxt["candidates"])
                        limits = json.loads(nxt["branch_limits"] or "{}")
                        groups = candidates[branch]
                        conn.execute(
                            "UPDATE session_part SET groups=?, route=?, time_limit_s=? WHERE session_id=? AND idx=?",
                            (json.dumps(groups), branch, limits.get(branch) or _seconds_for(conn, groups),
                             sid, nxt["idx"]),
                        )
                        break
            conn.execute(
                "UPDATE session_part SET status='submitted', submitted_at=?, result=? WHERE session_id=? AND idx=?",
                (now_s, json.dumps(result), sid, idx),
            )
            following = idx + 1
            if following >= len(parts):
                conn.execute("UPDATE session SET status='submitted', current_part=?, completed_at=? WHERE id=?",
                             (following, now_s, sid))
            else:
                conn.execute("UPDATE session SET current_part=? WHERE id=?", (following, sid))
    session = _session_row(conn, sid)
    out: dict[str, Any] = {
        "result": result,
        "session_status": session["status"],
        "current_part": session["current_part"],
        "feedback": None,
    }
    if session["mode"] == "guided":
        out["feedback"] = part_review(conn, sid, idx)
    return out


# --------------------------------------------------------------------------- review
def _review_group(conn: sqlite3.Connection, sid: str, gid: str, rev: int) -> dict[str, Any]:
    group, pack_id = content.get_group(conn, gid, rev)
    view = content.review_view(group, pack_id)
    prefix = f"{gid}:"
    view["responses"] = {
        r["item_key"][len(prefix):]: json.loads(r["value"])
        for r in conn.execute("SELECT item_key, value FROM response WHERE session_id=? AND group_id=?", (sid, gid))
    }
    grades: dict[str, dict[str, Any]] = {}
    for r in conn.execute("SELECT * FROM grade WHERE session_id=? AND group_id=?", (sid, gid)):
        grades.setdefault(r["item_key"][len(prefix):], {})[r["method"]] = {
            "score": r["score"],
            "max_score": r["max_score"],
            "correct": None if r["correct"] is None else bool(r["correct"]),
            "first_seen": bool(r["first_seen"]),
            "detail": json.loads(r["detail"]),
            "updated_at": r["updated_at"],
        }
    view["grades"] = grades
    view["recordings"] = {
        r["item_key"][len(prefix):]: _rec_ref(r)
        for r in conn.execute("SELECT * FROM recording WHERE session_id=?", (sid,))
        if r["item_key"].startswith(prefix)
    }
    return view


def part_review(conn: sqlite3.Connection, sid: str, idx: int) -> dict[str, Any]:
    part = _part_row(conn, sid, idx)
    if part["status"] != "submitted":
        _err(403, "review_locked", "Review opens after this part is submitted.")
    return {
        "idx": part["idx"],
        "label": part["label"],
        "section": part["section"],
        "module": part["module"],
        "route": part["route"],
        "result": json.loads(part["result"]) if part["result"] else None,
        "groups": [_review_group(conn, sid, gid, rev) for gid, rev in _groups(part)],
    }


def _summary(parts: list[dict[str, Any]]) -> dict[str, Any]:
    sections: dict[str, dict[str, Any]] = {}
    tasks: dict[str, dict[str, Any]] = {}
    open_total = open_marked = 0
    for part in parts:
        for g in part["groups"]:
            task = tasks.setdefault(g["task"], {"task": g["task"], "section": g["section"], "correct": 0,
                                                "total": 0, "self_total": 0.0, "self_max": 0.0, "self_count": 0,
                                                "open_items": 0})
            sec = sections.setdefault(g["section"], {"section": g["section"], "correct": 0, "total": 0})
            for iid in g["item_ids"]:
                grade = g["grades"].get(iid, {})
                if "auto" in grade:
                    ok = int(bool(grade["auto"]["correct"]))
                    task["total"] += 1
                    task["correct"] += ok
                    sec["total"] += 1
                    sec["correct"] += ok
                if g["task"] in content.OPEN_TASKS:
                    task["open_items"] += 1
                    open_total += 1
                    if "self" in grade:
                        open_marked += 1
                        task["self_count"] += 1
                        task["self_total"] += grade["self"]["score"]
                        task["self_max"] += grade["self"]["max_score"]
    return {"sections": list(sections.values()), "tasks": list(tasks.values()),
            "open_total": open_total, "open_marked": open_marked}


def session_summary(conn: sqlite3.Connection, session: sqlite3.Row) -> dict[str, Any]:
    sid = session["id"]
    agg = conn.execute(
        "SELECT COUNT(*) AS total, COALESCE(SUM(correct), 0) AS correct FROM grade WHERE session_id=? AND method='auto'",
        (sid,),
    ).fetchone()
    self_marked = conn.execute(
        "SELECT COUNT(*) FROM grade WHERE session_id=? AND method='self'", (sid,)
    ).fetchone()[0]
    parts = _part_rows(conn, sid)
    open_items = sum(json.loads(p["result"]).get("open_items", 0) for p in parts if p["result"])
    return {
        "id": sid,
        "kind": session["kind"],
        "mode": session["mode"],
        "title": session["title"],
        "task": session["task"],
        "section": session["section"],
        "form_id": session["form_id"],
        "status": session["status"],
        "created_at": session["created_at"],
        "completed_at": session["completed_at"],
        "correct": agg["correct"],
        "total": agg["total"],
        "open_items": open_items,
        "self_marked": self_marked,
        "sections": sorted({p["section"] for p in parts}, key=["reading", "listening", "writing", "speaking"].index),
        "parts_total": len(parts),
        "parts_done": sum(1 for p in parts if p["status"] == "submitted"),
    }


def session_review(conn: sqlite3.Connection, sid: str) -> dict[str, Any]:
    _maybe_expire(conn, sid)
    session = _session_row(conn, sid)
    if session["status"] != "submitted" and session["mode"] != "guided":
        _err(403, "review_locked", "Review opens after you finish the test.")
    parts = [part_review(conn, sid, p["idx"]) for p in _part_rows(conn, sid) if p["status"] == "submitted"]
    return {"session": session_summary(conn, session), "parts": parts, "summary": _summary(parts)}


def self_mark(conn: sqlite3.Connection, sid: str, item_key: str, score: int, detail: dict[str, Any]) -> dict[str, Any]:
    if not ITEM_KEY_RE.match(item_key):
        _err(422, "bad_item", "Malformed item key.")
    gid, iid = item_key.split(":", 1)
    with db.tx(conn):
        session = _session_row(conn, sid)
        part = next((p for p in _part_rows(conn, sid) if any(g == gid for g, _ in _groups(p))), None)
        if part is None:
            _err(404, "not_found", "That response is not part of this session.")
        if part["status"] != "submitted":
            _err(409, "not_submitted", "Submit the response before marking it.")
        rev = next(r for g, r in _groups(part) if g == gid)
        group, _ = content.get_group(conn, gid, rev)
        scale = content.SELF_MARK_SCALE.get(group.task)
        if scale is None or iid not in content.item_ids(group):
            _err(422, "not_self_marked", "This item is marked automatically.")
        if not 0 <= score <= scale:
            _err(422, "bad_score", f"Score must be between 0 and {scale}.")
        exposure = conn.execute(
            "SELECT first_seen FROM exposure WHERE group_id=? AND session_id=?", (gid, sid)
        ).fetchone()
        previous = conn.execute(
            "SELECT score, max_score, detail, updated_at, created_at FROM grade "
            "WHERE session_id=? AND item_key=? AND method='self'",
            (sid, item_key),
        ).fetchone()
        history = []
        created = db.iso(_now())
        if previous:
            old = json.loads(previous["detail"])
            history = (old.get("history") or []) + [
                {"score": previous["score"], "max_score": previous["max_score"], "at": previous["updated_at"]}
            ]
            created = previous["created_at"]
        record = {**detail, "history": history[-5:], "method": "self-marked with practice rubric"}
        now = db.iso(_now())
        conn.execute(
            """INSERT OR REPLACE INTO grade(session_id, item_key, method, group_id, group_rev, task, section, score,
                 max_score, correct, first_seen, assisted, detail, created_at, updated_at)
               VALUES (?,?,'self',?,?,?,?,?,?,NULL,?,?,?,?,?)""",
            (sid, item_key, gid, rev, group.task, content.TASK_SECTION[group.task], score, scale,
             exposure["first_seen"] if exposure else 1, 1 if session["mode"] == "guided" else 0,
             json.dumps(record), created, now),
        )
    return {"item_key": item_key, "score": score, "max_score": scale, "updated_at": now}


# --------------------------------------------------------------------------- lists
def list_sessions(conn: sqlite3.Connection, limit: int = 100) -> list[dict[str, Any]]:
    rows = conn.execute(
        "SELECT * FROM session WHERE status <> 'abandoned' ORDER BY created_at DESC LIMIT ?", (limit,)
    ).fetchall()
    return [session_summary(conn, r) for r in rows]


def discard_session(conn: sqlite3.Connection, sid: str) -> None:
    with db.tx(conn):
        session = _session_row(conn, sid)
        if session["status"] == "active":
            conn.execute("UPDATE session SET status='abandoned', completed_at=? WHERE id=?",
                         (db.iso(_now()), sid))
