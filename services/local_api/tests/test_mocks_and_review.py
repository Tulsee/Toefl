"""Full mocks, answer-key privacy for Build a Sentence, review records and stimulus families."""

import io
import wave

import pytest

from app import content, db
from conftest import HEADERS
from test_flow import _answer_part

PROV = {"origin": "original", "author": "test", "created": "2026-12-03"}


@pytest.fixture
def reviewed_mock(client):
    """Mark one shipped mock as reviewed in the live database for the length of a test, then restore it.

    This simulates an approved editorial review without editing the shipped content files.
    """
    form = content.get_form("mock-b")
    ids = sorted(content.form_group_ids(form))
    marks = ",".join("?" * len(ids))
    conn = db.connect()
    before = conn.execute(
        f"SELECT id, revision, review_state FROM task_group WHERE active=1 AND id IN ({marks})", ids
    ).fetchall()
    assert len(before) == len(ids), "every mock group must be imported"
    conn.execute(f"UPDATE task_group SET review_state='reviewed' WHERE active=1 AND id IN ({marks})", ids)
    try:
        yield form
    finally:
        for row in before:
            conn.execute("UPDATE task_group SET review_state=? WHERE id=? AND revision=?",
                         (row["review_state"], row["id"], row["revision"]))
        conn.close()


def test_shipped_mocks_are_hidden_until_reviewed(client):
    listed = {form["id"] for form in client.get("/api/tests").json()}
    assert not listed & {"mock-a", "mock-b", "mock-c"}
    for form_id in ("mock-a", "mock-b", "mock-c"):
        r = client.post("/api/sessions", json={"kind": "form", "form_id": form_id}, headers=HEADERS)
        assert r.status_code == 409
    for form in client.get("/api/tests?include_practice=true").json():
        if form["kind"] == "mock":
            assert form["practice_only"] and not form["reviewed"]


def test_shipped_mocks_meet_the_full_layout():
    forms = {form["id"]: form for form in content.load_forms()}
    for form_id in ("mock-a", "mock-b", "mock-c"):
        assert content.mock_layout_errors(forms[form_id]) == []
    reserved = [content.form_group_ids(forms[f]) for f in ("mock-a", "mock-b", "mock-c")]
    assert not (reserved[0] & reserved[1] or reserved[0] & reserved[2] or reserved[1] & reserved[2])


def _take_mock(client, form_id: str, correct: bool, *, practice: bool = False, submit_open_work: bool = False) -> dict:
    kind = "practice_form" if practice else "form"
    sid = client.post("/api/sessions", json={"kind": kind, "form_id": form_id}, headers=HEADERS).json()["id"]
    routes = {}
    parts = client.get(f"/api/sessions/{sid}").json()["parts"]
    for idx, part in enumerate(parts):
        state = client.post(f"/api/sessions/{sid}/parts/{idx}/start", headers=HEADERS).json()
        group_ids = [g["id"] for g in state["active"]["groups"]]
        if part["module"] == "stage2":
            routes[part["section"]] = group_ids
        if part["section"] in ("reading", "listening"):
            _answer_part(client, sid, state, correct)
        if submit_open_work:
            group = state["active"]["groups"][0]
            key = f"{group['id']}:{group['items'][0]['id']}"
            if group["task"] == "email":
                assert client.put(f"/api/sessions/{sid}/responses",
                                  json={"item_key": key, "value": "Dear advisor, could we move our meeting?"},
                                  headers=HEADERS).is_success
            elif group["task"] == "listen_repeat":
                buffer = io.BytesIO()
                with wave.open(buffer, "wb") as track:
                    track.setparams((1, 2, 8000, 0, "NONE", "not compressed"))
                    track.writeframes(b"\0\0" * 2000)
                assert client.post(
                    f"/api/sessions/{sid}/recordings", headers=HEADERS,
                    data={"item_key": key, "duration_ms": 250},
                    files={"file": ("fixture.wav", buffer.getvalue(), "audio/wav")},
                ).is_success
        if idx < len(parts) - 1:
            # review stays closed while the test is still running
            assert client.get(f"/api/sessions/{sid}/review").status_code == 403
        client.post(f"/api/sessions/{sid}/parts/{idx}/submit", headers=HEADERS)
    review = client.get(f"/api/sessions/{sid}/review").json()
    return {"routes": routes, "review": review}


def test_practice_mock_can_finish_without_counting_as_a_benchmark(client):
    before = client.get("/api/dashboard").json()["evidence"]["mocks_completed"]
    result = _take_mock(client, "mock-a", False, practice=True)
    review = result["review"]
    assert review["session"]["kind"] == "practice_mock"
    assert [section["section"] for section in review["summary"]["sections"]] == [
        "reading", "listening", "writing", "speaking",
    ]
    assert client.get("/api/dashboard").json()["evidence"]["mocks_completed"] == before

    ids = content.form_group_ids(content.get_form("mock-a"))
    conn = db.connect()
    try:
        conn.executemany("UPDATE task_group SET review_state='reviewed' WHERE id=?", ((gid,) for gid in ids))
        allowed = client.post("/api/sessions", json={"kind": "form", "form_id": "mock-a"}, headers=HEADERS)
        assert allowed.status_code == 409 and allowed.json()["detail"]["code"] == "form_familiar"
    finally:
        conn.executemany("UPDATE task_group SET review_state='draft' WHERE id=?", ((gid,) for gid in ids))
        conn.close()


@pytest.mark.parametrize("correct, branch", [(True, "-u"), (False, "-l")])
def test_reviewed_mock_runs_end_to_end_on_both_routes(client, reviewed_mock, correct, branch):
    listed = {form["id"]: form for form in client.get("/api/tests").json()}
    assert listed["mock-b"]["reviewed"] is True
    before = client.get("/api/dashboard").json()["evidence"]["mocks_completed"]
    result = _take_mock(client, "mock-b", correct)
    for section in ("reading", "listening"):
        ids = result["routes"][section]
        assert ids and all(branch in gid for gid in ids), (section, ids)
    review = result["review"]
    assert review["session"]["status"] == "submitted"
    assert [s["section"] for s in review["summary"]["sections"]] == ["reading", "listening", "writing", "speaking"]
    # the stored route matches the branch that was served
    stage2 = [p for p in review["parts"] if p["module"] == "stage2"]
    assert {p["route"] for p in stage2} == {"upper" if correct else "lower"}
    assert client.get("/api/dashboard").json()["evidence"]["mocks_completed"] == before


def test_reviewed_mock_counts_with_work_in_all_four_sections(client, reviewed_mock):
    _take_mock(client, "mock-b", True, submit_open_work=True)
    assert client.get("/api/dashboard").json()["evidence"]["mocks_completed"] == 1


def _sentence_drill(client):
    sid = client.post("/api/sessions", json={"kind": "drill", "task": "build_sentence", "mode": "guided"},
                      headers=HEADERS).json()["id"]
    state = client.post(f"/api/sessions/{sid}/parts/0/start", headers=HEADERS).json()
    return sid, state["active"]["groups"][0]


def test_sentence_chunks_use_private_tokens_and_still_mark_correctly(client):
    sid, public = _sentence_drill(client)
    conn = db.connect()  # the served group may be a local practice group that exists only in the database
    rev = conn.execute("SELECT MAX(revision) AS r FROM task_group WHERE id=?", (public["id"],)).fetchone()["r"]
    group, _ = content.get_group(conn, public["id"], rev)
    conn.close()
    item, shown = group.items[0], public["items"][0]
    real_ids = {chunk.id for chunk in item.chunks}
    shown_ids = [chunk["id"] for chunk in shown["chunks"]]
    assert real_ids.isdisjoint(shown_ids), "public chunk ids must not reveal the answer order"
    by_text = {chunk["text"]: chunk["id"] for chunk in shown["chunks"]}
    text_of = {chunk.id: chunk.text for chunk in item.chunks}
    id_of = {text: cid for cid, text in text_of.items()}
    assert [id_of[c["text"]] for c in shown["chunks"]] not in item.answers, "the shuffle never shows the accepted order"

    answer_tokens = [by_text[text_of[cid]] for cid in item.answers[0]]
    key = f"{group.id}:{item.id}"
    bad = client.put(f"/api/sessions/{sid}/responses", json={"item_key": key, "value": ["c1", "c2"]}, headers=HEADERS)
    assert bad.status_code == 422
    for invalid in ([{"id": shown_ids[0]}], [shown_ids[0], shown_ids[0]]):
        rejected = client.put(f"/api/sessions/{sid}/responses",
                              json={"item_key": key, "value": invalid}, headers=HEADERS)
        assert rejected.status_code == 422
    assert client.put(f"/api/sessions/{sid}/responses", json={"item_key": key, "value": answer_tokens},
                      headers=HEADERS).json()["ok"]
    # the saved response comes back in the same private tokens
    state = client.get(f"/api/sessions/{sid}").json()
    assert state["active"]["responses"][key] == answer_tokens
    feedback = client.post(f"/api/sessions/{sid}/parts/0/submit", headers=HEADERS).json()["feedback"]
    grades = feedback["groups"][0]["grades"][item.id]
    assert any(grade["correct"] is True for grade in grades.values())
    # the review shows real chunk ids, now that the answer is open
    assert feedback["groups"][0]["responses"][item.id] == item.answers[0]


def test_sentence_tokens_differ_between_sessions(client):
    _, first = _sentence_drill(client)
    _, second = _sentence_drill(client)
    if first["id"] == second["id"]:
        assert {c["id"] for c in first["items"][0]["chunks"]}.isdisjoint(
            {c["id"] for c in second["items"][0]["chunks"]})


def _cloze(**extra):
    return content.GroupAdapter.validate_python({
        "id": "t-review", "task": "complete_words", "title": "t", "topic": "t", "level": "B2",
        "provenance": PROV, "stimulus": {"text": "Intro sentence. A neigh[bourhood] is kno[wn]."}, **extra})


def test_reviewed_state_needs_an_approval_for_the_current_revision():
    assert content.review_errors(_cloze(review_state="reviewed"))
    stale = {"reviewer": "R. Editor", "date": "2026-12-01", "revision": 1, "decision": "approved"}
    assert content.review_errors(_cloze(review_state="reviewed", revision=2, reviews=[stale]))
    refused = {**stale, "revision": 2, "decision": "changes_requested"}
    assert content.review_errors(_cloze(review_state="reviewed", revision=2, reviews=[refused]))
    assert content.review_errors(_cloze(review_state="reviewed", revision=2, reviews=[{**stale, "revision": 2}]))
    approved = {**stale, "revision": 2, "attempted_before_key": True}
    assert content.review_errors(_cloze(review_state="reviewed", revision=2, reviews=[approved])) == []
    future = {**stale, "revision": 5}
    assert any("future revision" in e for e in content.review_errors(_cloze(reviews=[future])))


def _passage(gid: str, text: str, family: str | None = None):
    return content.GroupAdapter.validate_python({
        "id": gid, "task": "daily_life", "title": gid, "topic": "t", "level": "B2", "provenance": PROV,
        **({"family": family} if family else {}),
        "stimulus": {"format": "notice", "text": text},
        "items": [{"id": "q1", "prompt": "When?", "answer": "a",
                   "options": [{"id": k, "text": k * 3} for k in "abcd"],
                   "evidence": [text.split(".")[0]], "explanation": "Stated."}]})


NOTICE = ("The library will close early on Friday because of a staff meeting. Books can still be returned "
          "through the drop box by the main entrance. Study rooms booked for Friday evening will be moved to Saturday.")


def test_family_and_near_duplicate_checks():
    original = _passage("p-one", NOTICE, family="library-close")
    reworded = _passage("p-two", NOTICE.replace("Friday", "Thursday"))
    unrelated = _passage("p-three", "Bus routes change on Monday. Check the new map online before you travel to campus.")
    assert content.similarity(content.stimulus_signature(original), content.stimulus_signature(reworded)) \
        >= content.NEAR_DUPLICATE
    assert content.similarity(content.stimulus_signature(original), content.stimulus_signature(unrelated)) \
        < content.NEAR_DUPLICATE

    groups = {g.id: (g, "pack") for g in (original, reworded, unrelated)}
    # a near-copy reserved by a mock while the original stays in practice would leak the mock
    errors = content.family_errors(groups, {"p-two": "mock-x"})
    assert any("p-one" in e and "p-two" in e for e in errors)
    # both in practice is fine
    assert content.family_errors(groups, {}) == []
    # one family split between a mock and practice is reported even when the wording differs
    sibling = _passage("p-four", "Completely different wording about printers and quiet floors in the building.",
                       family="library-close")
    groups["p-four"] = (sibling, "pack")
    assert any("library-close" in e for e in content.family_errors(groups, {"p-one": "mock-x"}))


def _wav_bytes(seconds: float = 0.5) -> bytes:
    import io
    import wave

    buffer = io.BytesIO()
    with wave.open(buffer, "wb") as handle:
        handle.setnchannels(1)
        handle.setsampwidth(2)
        handle.setframerate(16000)
        handle.writeframes(b"\x01\x00" * int(16000 * seconds))
    return buffer.getvalue()


def test_backup_and_restore_keep_sessions_grades_and_recordings(client, tmp_path):
    import importlib.util
    import sqlite3
    from pathlib import Path

    from app import config

    sid = client.post("/api/sessions", json={"kind": "drill", "task": "listen_repeat"}, headers=HEADERS).json()["id"]
    group = client.post(f"/api/sessions/{sid}/parts/0/start", headers=HEADERS).json()["active"]["groups"][0]
    key = f"{group['id']}:{group['items'][0]['id']}"
    audio = _wav_bytes()
    uploaded = client.post(f"/api/sessions/{sid}/recordings", data={"item_key": key, "duration_ms": "500"},
                           files={"file": ("take.wav", audio, "audio/wav")}, headers=HEADERS)
    assert uploaded.is_success, uploaded.text
    client.post(f"/api/sessions/{sid}/parts/0/submit", headers=HEADERS)
    client.post(f"/api/sessions/{sid}/self-marks", json={"item_key": key, "score": 3}, headers=HEADERS)

    script = Path(__file__).resolve().parents[3] / "scripts" / "backup_data.py"
    spec = importlib.util.spec_from_file_location("backup_data", script)
    backup_data = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(backup_data)
    archive, restored = tmp_path / "bandwise-backup.zip", tmp_path / "restored"
    backup_data.backup(config.DATA_DIR.resolve(), archive)
    backup_data.restore(archive, restored)
    with pytest.raises(ValueError):
        backup_data.restore(archive, restored)  # never overwrites an existing folder

    with sqlite3.connect(restored / "app.db") as conn:
        session = conn.execute("SELECT status FROM session WHERE id=?", (sid,)).fetchone()
        grade = conn.execute("SELECT score FROM grade WHERE session_id=? AND item_key=? AND method='self'",
                             (sid, key)).fetchone()
        path = conn.execute("SELECT path FROM recording WHERE session_id=? AND item_key=?", (sid, key)).fetchone()
    assert session == ("submitted",) and grade == (3,)
    assert (restored / path[0]).read_bytes() == audio


def test_pack_revision_keeps_earlier_attempts_on_their_original_revision(client):
    sid = client.post("/api/sessions", json={"kind": "drill", "task": "daily_life", "mode": "guided"},
                      headers=HEADERS).json()["id"]
    group = client.post(f"/api/sessions/{sid}/parts/0/start", headers=HEADERS).json()["active"]["groups"][0]
    item = group["items"][0]
    client.put(f"/api/sessions/{sid}/responses",
               json={"item_key": f"{group['id']}:{item['id']}", "value": item["options"][0]["id"]}, headers=HEADERS)
    client.post(f"/api/sessions/{sid}/parts/0/submit", headers=HEADERS)
    before = client.get(f"/api/sessions/{sid}/review").json()["parts"][0]["groups"][0]

    conn = db.connect()
    row = conn.execute("SELECT * FROM task_group WHERE id=? AND active=1", (group["id"],)).fetchone()
    import json as _json
    data = {**_json.loads(row["data"]), "title": "Edited in a later revision", "revision": row["revision"] + 1}
    conn.execute("UPDATE task_group SET active=0 WHERE id=? AND revision=?", (row["id"], row["revision"]))
    conn.execute(
        """INSERT INTO task_group(id, revision, pack_id, task, section, level, topic, reserved, active, review_state,
             data, data_hash) VALUES (?,?,?,?,?,?,?,?,1,?,?,?)""",
        (row["id"], row["revision"] + 1, row["pack_id"], row["task"], row["section"], row["level"], row["topic"],
         row["reserved"], row["review_state"], _json.dumps(data), "test-revision"))
    try:
        after = client.get(f"/api/sessions/{sid}/review").json()["parts"][0]["groups"][0]
        assert after["title"] == before["title"] != "Edited in a later revision"
        assert after["grades"] == before["grades"] and after["responses"] == before["responses"]
        fresh = client.post("/api/sessions", json={"kind": "drill", "task": "daily_life", "mode": "timed"},
                            headers=HEADERS).json()["id"]
        served = conn.execute("SELECT groups FROM session_part WHERE session_id=?", (fresh,)).fetchone()["groups"]
        assert [row["id"], row["revision"]] not in _json.loads(served)  # new sessions never get the old revision
    finally:
        conn.execute("DELETE FROM task_group WHERE id=? AND revision=?", (row["id"], row["revision"] + 1))
        conn.execute("UPDATE task_group SET active=1 WHERE id=? AND revision=?", (row["id"], row["revision"]))
        conn.close()
