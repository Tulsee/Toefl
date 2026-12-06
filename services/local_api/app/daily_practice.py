"""Select and schedule short Reading and Listening sessions from local practice history."""

from __future__ import annotations

import sqlite3
from collections import Counter, defaultdict
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from typing import Any

from fastapi import HTTPException

from . import content, db, sessions
from .profile import load_profile

Focus = tuple[str, str]
BUDGET_SECONDS = 480  # Allow the last two minutes for reviewing answers.
TARGET_QUESTIONS = 3
DAILY_SECTIONS = ("reading", "listening")


@dataclass
class Result:
    day: date
    mode: str
    correct: int = 0
    total: int = 0

    def add(self, correct: int) -> None:
        self.correct += correct
        self.total += 1

    def score(self) -> dict[str, int]:
        return {"correct": self.correct, "total": self.total}


def _local_day(stamp: str) -> date:
    return datetime.fromisoformat(stamp).astimezone().date()


def _item_skills(group: Any) -> dict[str, str]:
    primary = group.subskills[0] if group.subskills else None
    if isinstance(group, content.CompleteWordsGroup):
        return {iid: primary for iid in content.item_ids(group)} if primary else {}
    return {item.id: item.subskill or primary for item in group.items if item.subskill or primary}


def _history(conn: sqlite3.Connection) -> tuple[
    dict[Focus, list[Result]], dict[Focus, list[Result]], Counter[Focus]
]:
    since = db.iso(db.utcnow() - timedelta(days=30))
    rows = conn.execute(
        """SELECT g.*, s.kind, s.mode, s.completed_at, d.skill AS focus_skill,
                  COALESCE(json_extract(g.detail, '$.skipped'), 0) AS skipped
           FROM grade g JOIN session s ON s.id=g.session_id
           LEFT JOIN daily_practice d ON d.session_id=s.id
           WHERE s.status='submitted' AND g.method='auto' AND g.section IN (?, ?)
             AND (s.kind IN ('daily', 'section') OR g.created_at >= ?)
           ORDER BY s.completed_at DESC, s.id DESC, g.item_key""",
        (*DAILY_SECTIONS, since),
    )
    daily: dict[Focus, dict[str, Result]] = defaultdict(dict)
    timed: dict[Focus, dict[str, Result]] = defaultdict(dict)
    misses: Counter[Focus] = Counter()
    recent_items: set[str] = set()
    skills_by_group: dict[tuple[str, int], dict[str, str]] = {}
    profile = load_profile()["tasks"]
    for row in rows:
        key = (row["group_id"], row["group_rev"])
        if key not in skills_by_group:
            skills_by_group[key] = _item_skills(content.get_group(conn, *key)[0])
        skill = skills_by_group[key].get(row["item_key"].split(":", 1)[1])
        if skill not in profile[row["task"]]["subskills"]:
            continue
        focus = (row["task"], skill)
        if row["created_at"] >= since and row["item_key"] not in recent_items and not row["skipped"]:
            misses[focus] += 1 - row["correct"]
            recent_items.add(row["item_key"])
        if not row["first_seen"]:
            continue
        if row["kind"] == "daily" and skill == row["focus_skill"]:
            target = daily[focus]
        elif row["kind"] == "section" and row["mode"] == "timed":
            target = timed[focus]
        else:
            continue
        sid = row["session_id"]
        if sid not in target:
            target[sid] = Result(_local_day(row["completed_at"]), row["mode"])
        target[sid].add(row["correct"])
    return (
        {focus: list(results.values()) for focus, results in daily.items()},
        {focus: list(results.values()) for focus, results in timed.items()},
        misses,
    )


def _next_due(results: list[Result]) -> date:
    latest = results[0]
    if latest.mode == "guided":
        return latest.day + timedelta(days=2)
    successful_days = set()
    for result in results:
        if result.mode != "timed" or result.correct * 5 < result.total * 4:
            break
        successful_days.add(result.day)
    intervals = (1, 4, 7, 14)
    return latest.day + timedelta(days=intervals[min(len(successful_days), 3)])


def _fresh_sets(conn: sqlite3.Connection) -> dict[Focus, list[list[Any]]]:
    seen = set(sessions.seen_families(conn))
    # A started part can expose a passage or recording even if it was never submitted.
    seen.update(row[0] for row in conn.execute(
        """SELECT DISTINCT COALESCE(json_extract(g.data, '$.family'), g.id)
           FROM session_part p, json_each(p.groups) entry
           JOIN task_group g ON g.id=json_extract(entry.value, '$[0]')
                            AND g.revision=json_extract(entry.value, '$[1]')
           WHERE p.started_at IS NOT NULL AND p.section IN (?, ?)""",
        DAILY_SECTIONS,
    ))
    tasks = load_profile()["tasks"]
    pools: dict[Focus, list[tuple[int, int, str, list[Any]]]] = defaultdict(list)
    for row in sessions.practice_candidates(conn):
        task = row["task"]
        if tasks[task]["section"] not in DAILY_SECTIONS or row["family"] in seen:
            continue
        gid, rev = row["id"], row["revision"]
        group, pack_id = content.get_group(conn, gid, rev)
        seconds = content.group_seconds(group, pack_id)
        for skill, count in Counter(_item_skills(group).values()).items():
            if skill in tasks[task]["subskills"] and seconds <= BUDGET_SECONDS:
                pools[(task, skill)].append((seconds, count, row["family"], [gid, rev]))

    sets = {}
    for focus, pool in pools.items():
        # Leave a family in the bank for a later check when there is enough material.
        max_families = max(1, len({entry[2] for entry in pool}) - 1)
        families: set[str] = set()
        groups = []
        remaining = BUDGET_SECONDS
        questions = 0
        ordered = sorted(pool, key=lambda entry: (-entry[1], entry[0], entry[3][0]))
        for seconds, count, family, group_ref in ordered:
            if family in families or seconds > remaining:
                continue
            families.add(family)
            groups.append(group_ref)
            remaining -= seconds
            questions += count
            if questions >= TARGET_QUESTIONS or len(families) >= max_families:
                break
        sets[focus] = groups
    return sets


def _focus_view(focus: Focus) -> dict[str, str]:
    task, skill = focus
    info = load_profile()["tasks"][task]
    return {"task": task, "section": info["section"], "skill": skill, "label": info["subskills"][skill]}


def _plan(conn: sqlite3.Connection) -> tuple[dict[str, Any], list[list[Any]]]:
    today = db.utcnow().astimezone().date()
    daily, timed, misses = _history(conn)
    sessions_today = conn.execute(
        """SELECT s.*, d.skill FROM daily_practice d JOIN session s ON s.id=d.session_id
           WHERE s.status IN ('active', 'submitted')
           ORDER BY s.completed_at DESC, s.id DESC""",
    ).fetchall()
    active = next((row for row in sessions_today if row["status"] == "active"), None)
    latest = next((row for row in sessions_today if row["status"] == "submitted"), None)
    evidence = None
    sets = _fresh_sets(conn)
    if latest:
        focus = (latest["task"], latest["skill"])
        results = daily.get(focus, [])
        if results:
            checks = [result.score() for result in results if result.mode == "timed"]
            evidence = {
                "focus": _focus_view(focus),
                "latest": results[0].score(),
                "checks": checks[:2],
                "timed_sections": [result.score() for result in timed.get(focus, [])[:2]],
                "next_due": _next_due(results).isoformat() if focus in sets else None,
            }
    view: dict[str, Any] = {
        "status": "unavailable", "focus": None, "check": False, "session_id": None,
        "next_due": None, "evidence": evidence,
    }
    if active or (latest and _local_day(latest["completed_at"]) == today):
        row = active if active else latest
        view.update(status="active" if active else "completed",
                    focus=_focus_view((row["task"], row["skill"])),
                    check=row["mode"] == "timed", session_id=row["id"])
        return view, []

    due = {focus: _next_due(daily[focus]) for focus in sets if focus in daily}
    ready = [focus for focus in sets if due.get(focus, today) <= today]
    if ready:
        focus = min(ready, key=lambda key: (key not in due, due.get(key, today), -misses[key], key))
        view.update(status="ready", focus=_focus_view(focus), check=focus in daily)
        return view, sets[focus]
    if due:
        view.update(status="waiting", next_due=min(due.values()).isoformat())
    return view, []


def dashboard_card(conn: sqlite3.Connection) -> dict[str, Any]:
    return _plan(conn)[0]


def start(conn: sqlite3.Connection) -> str:
    with db.tx(conn):
        plan, groups = _plan(conn)
        if plan["session_id"]:
            return plan["session_id"]
        if plan["status"] != "ready":
            raise HTTPException(409, {"code": "daily_unavailable", "message": "No daily practice is ready today."})
        focus = plan["focus"]
        return sessions.create_daily_session(conn, focus["task"], focus["skill"], plan["check"], groups)
