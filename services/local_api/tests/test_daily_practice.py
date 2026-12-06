from contextlib import closing
from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient

from app import config, content, db, sessions
from app.main import app
from conftest import HEADERS


@pytest.mark.parametrize(
    "task, section, skill, label, passes, interval",
    [
        ("academic_passage", "reading", "vocabulary", "Vocabulary in context", True, 4),
        ("announcement", "listening", "purpose", "Purpose", False, 1),
    ],
)
def test_daily_practice_revisits_missed_skills_on_fresh_material(
    monkeypatch, tmp_path, task, section, skill, label, passes, interval
):
    monkeypatch.setattr(config, "DATA_DIR", tmp_path)
    now = datetime(2026, 12, 6, 12, tzinfo=timezone.utc)
    monkeypatch.setattr(db, "utcnow", lambda: now)
    monkeypatch.setattr(sessions, "new_seed", lambda: 0)

    with TestClient(app, base_url="http://127.0.0.1") as client:
        def plan():
            response = client.get("/api/dashboard")
            response.raise_for_status()
            return response.json()["daily_practice"]

        def start(kind, **kwargs):
            response = client.post("/api/sessions", json={"kind": kind, **kwargs}, headers=HEADERS)
            response.raise_for_status()
            return response.json()["id"]

        def state(sid):
            response = client.get(f"/api/sessions/{sid}")
            response.raise_for_status()
            return response.json()

        def submit(sid, groups, correct):
            with closing(db.connect()) as conn:
                for view in groups:
                    if view["task"] != task:
                        continue
                    group, _ = content.get_group(conn, view["id"], view["revision"])
                    for item in group.items:
                        if item.subskill != skill:
                            continue
                        answer = item.answer if correct else next(o.id for o in item.options if o.id != item.answer)
                        response = client.put(
                            f"/api/sessions/{sid}/responses",
                            json={"item_key": f"{group.id}:{item.id}", "value": answer},
                            headers=HEADERS,
                        )
                        response.raise_for_status()
            response = client.post(f"/api/sessions/{sid}/parts/0/submit", headers=HEADERS)
            response.raise_for_status()

        assert plan()["status"] == "ready"
        original = start("drill", task=task, mode="timed", skill=skill)
        response = client.post(f"/api/sessions/{original}/parts/0/start", headers=HEADERS)
        response.raise_for_status()
        original_groups = response.json()["active"]["groups"]
        submit(original, original_groups, correct=False)
        if section == "reading":
            discarded = start("drill", task=task, mode="timed", skill=skill)
            response = client.post(f"/api/sessions/{discarded}/parts/0/start", headers=HEADERS)
            response.raise_for_status()
            original_groups += response.json()["active"]["groups"]
            client.post(f"/api/sessions/{discarded}/discard", headers=HEADERS).raise_for_status()

        recommendation = plan()
        assert recommendation["focus"] == {"task": task, "section": section, "skill": skill, "label": label}
        assert not recommendation["check"]
        daily = start("daily")
        assert start("daily") == daily
        assert plan()["status"] == "active"
        initial = state(daily)
        initial_groups = initial["active"]["groups"]
        assert initial["mode"] == "guided"
        assert initial["daily_skill"] == skill
        assert not {g["id"] for g in initial_groups} & {g["id"] for g in original_groups}
        submit(daily, initial_groups, correct=True)
        assert start("daily") == daily
        assert plan()["status"] == "completed"
        assert plan()["evidence"]["next_due"] == (now.astimezone().date() + timedelta(days=2)).isoformat()

        now += timedelta(days=1)
        assert plan()["focus"] != recommendation["focus"]
        now += timedelta(days=1)
        assert plan()["focus"] == recommendation["focus"]
        assert plan()["check"]
        check = start("daily")
        followup = state(check)
        followup_groups = followup["active"]["groups"]
        assert followup["mode"] == "timed"
        assert followup["parts"][0]["deadline"] is None
        assert not {g["id"] for g in followup_groups} & {g["id"] for g in original_groups + initial_groups}
        assert all("answer" not in item for g in followup_groups for item in g["items"])
        assert client.get(f"/api/sessions/{check}/review").status_code == 403
        submit(check, followup_groups, correct=passes)
        evidence = plan()["evidence"]
        assert evidence["checks"] == [evidence["latest"]]
        score = evidence["latest"]
        assert score["total"] > 0
        assert score["correct"] == (score["total"] if passes else 0)
        assert evidence["next_due"] == (now.astimezone().date() + timedelta(days=interval)).isoformat()

        if section == "reading":
            timed = start("section", section=section)
            response = client.post(f"/api/sessions/{timed}/parts/0/start", headers=HEADERS)
            response.raise_for_status()
            submit(timed, response.json()["active"]["groups"], correct=True)
            [timed_score] = plan()["evidence"]["timed_sections"]
            assert timed_score["correct"] == timed_score["total"] > 0
