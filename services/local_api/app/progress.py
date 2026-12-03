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


def practice_filters(conn: sqlite3.Connection) -> list[dict[str, Any]]:
    options: dict[str, dict[str, set[str]]] = defaultdict(lambda: {"levels": set(), "skills": set()})
    for row in sessions.practice_candidates(conn):
        group, _ = content.get_group(conn, row["id"], row["revision"])
        options[row["task"]]["levels"].add(row["level"])
        options[row["task"]]["skills"].update(content.group_skills(group))
    return [
        {"task": task, "levels": sorted(values["levels"]), "skills": sorted(values["skills"])}
        for task, values in options.items()
    ]


def mistakes(conn: sqlite3.Connection) -> list[dict[str, Any]]:
    rows = conn.execute(
        """WITH attempted AS (
               SELECT g.*, ROW_NUMBER() OVER (
                   PARTITION BY g.item_key ORDER BY g.created_at DESC, g.session_id DESC
               ) AS latest
               FROM grade g JOIN session s ON s.id = g.session_id
               WHERE g.method='auto' AND s.status='submitted'
                 AND COALESCE(json_extract(g.detail, '$.skipped'), 0) = 0
           )
           SELECT * FROM attempted WHERE latest=1 AND correct=0
             AND NOT EXISTS (
                 SELECT 1 FROM mistake_review
                 WHERE session_id=attempted.session_id AND item_key=attempted.item_key
             )
           ORDER BY created_at DESC, item_key LIMIT 60"""
    )
    pending: list[dict[str, Any]] = []
    unseen_skills: dict[str, list[set[str]]] = defaultdict(list)
    seen = sessions.seen_families(conn)
    for row in sessions.practice_candidates(conn):
        if row["family"] in seen:
            continue
        group, _ = content.get_group(conn, row["id"], row["revision"])
        unseen_skills[row["task"]].append(content.group_skills(group))
    for row in rows:
        group, _ = content.get_group(conn, row["group_id"], row["group_rev"])
        item_id = row["item_key"].split(":", 1)[1]
        skill = group.subskills[0] if group.subskills else None
        evidence: list[str] = []
        prompt = group.title
        explanation = ""
        if isinstance(group, content.CompleteWordsGroup):
            idx = content.item_ids(group).index(item_id)
            prompt = f"Missing letters for word {idx + 1}"
            if group.explanations:
                explanation = group.explanations[idx]
        else:
            item = next(item for item in group.items if item.id == item_id)
            explanation = item.explanation
            if isinstance(item, content.ChoiceItem):
                skill = item.subskill or skill
                prompt = item.prompt
                evidence = item.evidence
        pending.append({
            "item_key": row["item_key"], "session_id": row["session_id"], "task": row["task"],
            "section": row["section"], "title": group.title, "prompt": prompt, "skill": skill,
            "evidence": evidence, "explanation": explanation, "attempted_at": row["created_at"],
            "has_unseen": any(skill is None or skill in skills for skills in unseen_skills[row["task"]]),
        })
    return pending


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
        "SELECT task, COUNT(*) AS n, AVG(score / NULLIF(max_score, 0)) AS ratio "
        "FROM grade WHERE method='self' GROUP BY task")}
    recent: dict[str, list[int]] = defaultdict(list)
    for r in conn.execute("SELECT task, correct FROM grade WHERE method='auto' ORDER BY created_at DESC"):
        if len(recent[r["task"]]) < RECENT_WINDOW:
            recent[r["task"]].append(r["correct"])
    seen = sessions.seen_families(conn)
    supply: dict[str, set[str]] = defaultdict(set)
    for row in sessions.practice_candidates(conn):
        supply[row["task"]].add(row["family"])
    practised = {r["task"]: r for r in conn.execute(
        "SELECT tg.task AS task, COUNT(DISTINCT e.session_id) AS n, MAX(e.seen_at) AS last "
        "FROM exposure e JOIN (SELECT DISTINCT id, task FROM task_group) tg ON tg.id = e.group_id GROUP BY tg.task")}

    tasks: list[dict[str, Any]] = []
    for order, task_id in enumerate(task_order):
        info = profile["tasks"][task_id]
        a, s, sup, pr = auto.get(task_id), selfm.get(task_id), supply[task_id], practised.get(task_id)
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
            "self_avg": round(s["ratio"] * content.SELF_MARK_SCALE[task_id], 2) if s and s["ratio"] is not None else None,
            "self_scale": content.SELF_MARK_SCALE.get(task_id),
            "sessions": pr["n"] if pr else 0,
            "last_practised": pr["last"] if pr else None,
            "available": len(sup),
            "unseen": len(sup - seen.keys()),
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
        """SELECT COUNT(DISTINCT s.form_id) FROM session s
           WHERE s.kind='mock' AND s.status='submitted' AND s.completed_at >= ?
             AND 2 = (
                 SELECT COUNT(DISTINCT g.section) FROM grade g
                 WHERE g.session_id=s.id AND g.method='auto' AND g.section IN ('reading','listening')
                   AND COALESCE(json_extract(g.detail, '$.skipped'), 0)=0
             )
             AND EXISTS (
                 SELECT 1 FROM response r JOIN task_group g ON g.id=r.group_id AND g.revision=r.group_rev
                 WHERE r.session_id=s.id AND g.task IN ('email','academic_discussion')
                   AND json_type(r.value)='text'
                   AND length(trim(json_extract(r.value, '$'), ' ' || char(9) || char(10) || char(13)))>0
             )
             AND EXISTS (SELECT 1 FROM recording r WHERE r.session_id=s.id AND r.bytes>0)
             AND NOT EXISTS (
                 SELECT 1 FROM session_part p WHERE p.session_id=s.id AND json_extract(p.result,'$.expired')=1
             )""",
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
