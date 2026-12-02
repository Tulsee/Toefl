"""Dashboard: what to practise next, which skills are improving, and evidence toward the goal."""

from __future__ import annotations

import sqlite3
from collections import defaultdict
from datetime import date, datetime, timedelta
from typing import Any

from . import content, db, sessions
from .profile import load_profile

RECENT_WINDOW = 20
MOCKS_FOR_READINESS = 3
MOCK_READINESS_DAYS = 30


def _days_since(stamp: str | None) -> int | None:
    if not stamp:
        return None
    then = datetime.fromisoformat(stamp)
    return max(0, (db.utcnow() - then).days)


def _streak(conn: sqlite3.Connection) -> int:
    days = {
        date.fromisoformat(r[0])
        for r in conn.execute("SELECT DISTINCT date(seen_at, 'localtime') FROM exposure")
        if r[0]
    }
    if not days:
        return 0
    cursor = date.today()
    if cursor not in days:
        cursor -= timedelta(days=1)
    streak = 0
    while cursor in days:
        streak += 1
        cursor -= timedelta(days=1)
    return streak


def dashboard(conn: sqlite3.Connection) -> dict[str, Any]:
    profile = load_profile()
    task_order = list(profile["tasks"].keys())

    auto = {r["task"]: r for r in conn.execute(
        "SELECT task, COUNT(*) AS n, COALESCE(SUM(correct),0) AS c, MAX(created_at) AS last "
        "FROM grade WHERE method='auto' GROUP BY task")}
    first_seen = {r["task"]: r for r in conn.execute(
        "SELECT task, COUNT(*) AS n, COALESCE(SUM(correct),0) AS c "
        "FROM grade WHERE method='auto' AND first_seen=1 AND assisted=0 GROUP BY task")}
    selfm = {r["task"]: r for r in conn.execute(
        "SELECT task, COUNT(*) AS n, AVG(score) AS avg, AVG(max_score) AS mx "
        "FROM grade WHERE method='self' GROUP BY task")}
    recent: dict[str, list[int]] = defaultdict(list)
    for r in conn.execute("SELECT task, correct FROM grade WHERE method='auto' ORDER BY created_at DESC"):
        if len(recent[r["task"]]) < RECENT_WINDOW:
            recent[r["task"]].append(r["correct"])
    supply = {r["task"]: r for r in conn.execute(
        "SELECT task, COUNT(*) AS n, SUM(CASE WHEN id NOT IN (SELECT group_id FROM exposure) THEN 1 ELSE 0 END) AS unseen "
        "FROM task_group WHERE active=1 AND reserved=0 GROUP BY task")}
    practised = {r["task"]: r for r in conn.execute(
        "SELECT tg.task AS task, COUNT(DISTINCT e.session_id) AS n, MAX(e.seen_at) AS last "
        "FROM exposure e JOIN (SELECT DISTINCT id, task FROM task_group) tg ON tg.id = e.group_id GROUP BY tg.task")}

    tasks: list[dict[str, Any]] = []
    for order, task_id in enumerate(task_order):
        info = profile["tasks"][task_id]
        a, s, sup, pr = auto.get(task_id), selfm.get(task_id), supply.get(task_id), practised.get(task_id)
        fs = first_seen.get(task_id)
        rec = recent.get(task_id, [])
        tasks.append({
            "task": task_id,
            "section": info["section"],
            "name": info["name"],
            "kind": "open" if task_id in content.OPEN_TASKS else "objective",
            "order": order,
            "attempted": a["n"] if a else 0,
            "correct": a["c"] if a else 0,
            "accuracy": (a["c"] / a["n"]) if a and a["n"] else None,
            "recent_accuracy": (sum(rec) / len(rec)) if rec else None,
            "first_seen_accuracy": (fs["c"] / fs["n"]) if fs and fs["n"] else None,
            "self_count": s["n"] if s else 0,
            "self_avg": round(s["avg"], 2) if s else None,
            "self_scale": content.SELF_MARK_SCALE.get(task_id),
            "sessions": pr["n"] if pr else 0,
            "last_practised": pr["last"] if pr else None,
            "available": sup["n"] if sup else 0,
            "unseen": (sup["unseen"] or 0) if sup else 0,
        })

    sections = []
    for sec_id, sec in profile["sections"].items():
        mine = [t for t in tasks if t["section"] == sec_id]
        n = sum(t["attempted"] for t in mine)
        c = sum(t["correct"] for t in mine)
        self_vals = [t["self_avg"] / t["self_scale"] for t in mine if t["self_avg"] is not None and t["self_scale"]]
        sections.append({
            "section": sec_id,
            "name": sec["name"],
            "attempted": n,
            "accuracy": c / n if n else None,
            "self_ratio": sum(self_vals) / len(self_vals) if self_vals else None,
            "practised_tasks": sum(1 for t in mine if t["sessions"]),
            "task_count": len(mine),
        })

    recommendations = []
    for t in tasks:
        if not t["available"]:
            continue
        days = _days_since(t["last_practised"])
        if not t["sessions"]:
            score, reason = 100 - t["order"], "You haven't tried this task yet."
        else:
            if t["kind"] == "objective":
                acc = t["recent_accuracy"]
            else:
                acc = (t["self_avg"] / t["self_scale"]) if t["self_avg"] is not None and t["self_scale"] else None
            if acc is None:
                score, reason = 55.0, "Practised, but not marked yet. Finish your self-marking."
            else:
                score = (1 - acc) * 80 + min(days or 0, 7) * 2 + (4 if t["unseen"] else 0)
                reason = f"{round(acc * 100)}% in recent work"
                if days and days >= 3:
                    reason += f" · last practised {days} days ago"
        recommendations.append({"task": t["task"], "section": t["section"], "name": t["name"],
                                "reason": reason, "unseen": t["unseen"], "score": score})
    recommendations.sort(key=lambda r: -r["score"])

    session_rows = conn.execute(
        "SELECT * FROM session WHERE status <> 'abandoned' ORDER BY created_at DESC LIMIT 8").fetchall()
    active = [sessions.session_summary(conn, r) for r in session_rows if r["status"] == "active"]
    recent_sessions = [sessions.session_summary(conn, r) for r in session_rows if r["status"] == "submitted"][:6]

    diag = conn.execute(
        "SELECT * FROM session WHERE kind='diagnostic' AND status='submitted' ORDER BY completed_at DESC LIMIT 1"
    ).fetchone()
    recent_since = db.iso(db.utcnow() - timedelta(days=MOCK_READINESS_DAYS))
    mocks = conn.execute(
        """SELECT COUNT(DISTINCT form_id) FROM session
           WHERE kind='mock' AND status='submitted' AND completed_at >= ?""",
        (recent_since,),
    ).fetchone()[0]
    timed_sections = {r["section"]: r["n"] for r in conn.execute(
        "SELECT section, COUNT(*) AS n FROM session WHERE kind='section' AND status='submitted' GROUP BY section")}

    total_auto = sum(t["attempted"] for t in tasks)
    total_correct = sum(t["correct"] for t in tasks)
    all_recent = [v for t in tasks for v in recent.get(t["task"], [])]
    return {
        "settings": db.get_settings(conn),
        "totals": {
            "questions": total_auto + sum(t["self_count"] for t in tasks),
            "accuracy": total_correct / total_auto if total_auto else None,
            "recent_accuracy": sum(all_recent) / len(all_recent) if all_recent else None,
            "sessions_completed": conn.execute(
                "SELECT COUNT(*) FROM session WHERE status='submitted'").fetchone()[0],
            "streak_days": _streak(conn),
        },
        "tasks": tasks,
        "sections": sections,
        "recommendations": recommendations[:3],
        "active_sessions": active,
        "recent_sessions": recent_sessions,
        "evidence": {
            "diagnostic": sessions.session_summary(conn, diag) if diag else None,
            "mocks_completed": mocks,
            "mocks_required": MOCKS_FOR_READINESS,
            "timed_sections": timed_sections,
        },
    }
