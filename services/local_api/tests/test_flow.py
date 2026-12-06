from conftest import HEADERS


def test_health_and_bootstrap(client):
    assert client.get("/api/health").json()["ok"] is True
    boot = client.get("/api/bootstrap").json()
    assert len(boot["profile"]["tasks"]) == 12
    assert boot["content"]["groups"] > 20


def test_targeted_mistake_review_and_fresh_practice(client):
    filters = client.get("/api/practice/filters").json()
    assert any(entry["task"] == "daily_life" and "purpose" in entry["skills"] for entry in filters)
    request = {"kind": "drill", "mode": "timed", "task": "daily_life", "skill": "purpose", "level": "B2"}
    sid = client.post("/api/sessions", json=request, headers=HEADERS).json()["id"]
    state = client.post(f"/api/sessions/{sid}/parts/0/start", headers=HEADERS).json()
    served = state["active"]["groups"]
    assert all(g["task"] == "daily_life" and g["level"] == "B2" for g in served)
    group = next(g for g in served if g["id"] == "rd-dl-001")
    key = f"{group['id']}:q1"
    assert client.put(f"/api/sessions/{sid}/responses", json={"item_key": key, "value": "a"}, headers=HEADERS).is_success
    assert all(row["session_id"] != sid for row in client.get("/api/mistakes").json())
    assert client.post(f"/api/sessions/{sid}/parts/0/submit", headers=HEADERS).is_success
    mistakes = [row for row in client.get("/api/mistakes").json() if row["session_id"] == sid]
    assert len(mistakes) == 1 and mistakes[0]["skill"] == "purpose" and mistakes[0]["evidence"]
    retry = client.post("/api/sessions", json={**request, "unseen_only": True}, headers=HEADERS)
    assert retry.status_code == 409
    assert client.post("/api/mistakes/review", json={"session_id": sid, "item_key": key}, headers=HEADERS).is_success
    assert all(row["session_id"] != sid for row in client.get("/api/mistakes").json())


def test_local_sentence_practice_survives_pack_reload(client):
    seen = set()
    for _ in range(2):
        response = client.post("/api/sessions", json={"kind": "generated"}, headers=HEADERS)
        assert response.is_success
        sid = response.json()["id"]
        assert client.post("/api/content/reload", headers=HEADERS).is_success
        group = client.post(f"/api/sessions/{sid}/parts/0/start", headers=HEADERS).json()["active"]["groups"][0]
        assert group["task"] == "build_sentence"
        assert group["review_state"] == "checked"
        assert group["id"] not in seen
        seen.add(group["id"])


def test_resource_catalog_available_locally(client):
    entries = client.get("/api/resources").json()["entries"]
    assert len(entries) == 41
    assert all(entry["links"] and entry["guidance"] for entry in entries)


def test_word_list_covers_every_vocabulary_drill_word(client):
    import json

    from app import config, study

    data = client.get("/api/study/vocabulary").json()
    words = [word for theme in data["themes"] for word in theme["words"]]
    assert len(words) >= 1304 and len(data["themes"]) >= 24
    assert len({word["id"] for word in words}) == len(words)
    assert all(word["meaning"] and word["example"] and word["pos"] for word in words)
    pack = config.CONTENT_DIR / "packs" / "vocabulary-grammar" / "groups" / "vocabulary.json"
    drilled = {item["evidence"][0] for group in json.loads(pack.read_text(encoding="utf-8")) for item in group["items"]}
    missing = [term for term in drilled if not any(study.word_pattern(w["word"]).match(term) for w in words)]
    assert not missing, f"drill words missing from the word list: {missing}"


def test_known_words_are_saved_and_cleared_by_reset(client):
    from contextlib import closing

    from app import db, study

    url = "/api/study/vocabulary/known"
    assert client.put(url, json={"word": "concise", "known": True}).status_code == 403
    assert client.put(url, json={"word": "concise", "known": True}, headers=HEADERS).json()["known"] == ["concise"]
    assert client.put(url, json={"word": "account-for", "known": True}, headers=HEADERS).json()["known"] == [
        "account-for", "concise"]
    assert client.get("/api/study/vocabulary").json()["known"] == ["account-for", "concise"]
    assert client.put(url, json={"word": "concise", "known": False}, headers=HEADERS).json()["known"] == ["account-for"]
    assert client.put(url, json={"word": "not-a-word", "known": True}, headers=HEADERS).status_code == 404
    with closing(db.connect()) as conn:
        study.forget_known(conn)
        assert study.known_words(conn) == []


def test_grammar_rule_book_lists_rules_and_common_confusions(client):
    categories = client.get("/api/study/grammar").json()["categories"]
    topics = [topic for category in categories for topic in category["topics"]]
    assert len(categories) >= 9 and len(topics) >= 71
    assert all(len(topic["rules"]) >= 2 and len(topic["confusions"]) >= 2 and topic["remember"] for topic in topics)
    skills = {topic["practice"]["skill"] for topic in topics if topic.get("practice", {}).get("task") == "build_sentence"}
    assert skills == {"word_order", "questions", "clauses", "modifiers", "agreement"}


def test_study_examples_must_use_their_word():
    from app import study

    assert study.word_pattern("analyze").search("The team analyzed the data.")
    assert study.word_pattern("account for").search("The model accounts for tides.")
    assert not study.word_pattern("deposit").search("Customers pay a small fee.")


def test_local_draft_queue_imports_into_practice(client, monkeypatch):
    import json
    from contextlib import closing
    from pathlib import Path
    from types import SimpleNamespace

    from app import content, db, draft_jobs, sessions

    example = next(group for pack in content.load_all_packs() for group in pack.groups
                   if group.task == "academic_talk")
    draft = example.model_dump(mode="json")
    draft.update(id="test-auto-draft", family=None, level="C1", review_state="draft", reviews=[])

    def run(command, **kwargs):
        task, pack_id = command[2:4]
        assert task == "academic_talk" and "--topic=Campus water systems" in command
        assert kwargs["timeout"] == 900
        dest = Path(kwargs["env"]["BANDWISE_DATA_DIR"]) / "draft-packs" / pack_id
        dest.mkdir(parents=True)
        manifest = {"id": pack_id, "files": ["groups.json"]}
        (dest / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
        (dest / "groups.json").write_text(json.dumps([draft]), encoding="utf-8")
        return SimpleNamespace(returncode=0, stderr="")

    monkeypatch.setattr(draft_jobs.subprocess, "run", run)
    body = {"task": "academic_talk", "topic": "Campus water systems", "level": "C1"}
    response = client.post("/api/drafts", json=body, headers=HEADERS)
    assert response.status_code == 202
    job_id = response.json()["id"]
    jobs = client.get("/api/drafts").json()
    assert next(job for job in jobs if job["id"] == job_id)["status"] == "ready"
    assert next(pack for pack in client.get("/api/content/status").json()["packs"] if pack["id"] == job_id)["groups"] == 1
    assert client.post("/api/content/reload", headers=HEADERS).is_success
    with closing(db.connect()) as conn:
        assert any(row["id"] == draft["id"] for row in sessions.practice_candidates(conn, "academic_talk", "C1"))
        assert content.get_group(conn, draft["id"], draft["revision"])[0].review_state == "draft"
        conn.execute("UPDATE draft_job SET detail='Draft staged for review.' WHERE id=?", (job_id,))
        conn.execute("DELETE FROM task_group WHERE pack_id=?", (job_id,))
        conn.execute("DELETE FROM content_pack WHERE id=?", (job_id,))
        draft_jobs.recover(conn)
        assert any(row["id"] == draft["id"] for row in sessions.practice_candidates(conn, "academic_talk", "C1"))
        assert conn.execute("SELECT detail FROM draft_job WHERE id=?", (job_id,)).fetchone()["detail"] == (
            "Added to the practice question bank."
        )


def test_coaching_uses_only_submitted_writing(client):
    payload = {"kind": "drill", "mode": "timed", "task": "email"}
    sid = client.post("/api/sessions", json=payload, headers=HEADERS).json()["id"]
    group = client.post(f"/api/sessions/{sid}/parts/0/start", headers=HEADERS).json()["active"]["groups"][0]
    key = f"{group['id']}:response"
    text = "Dear colleague,\n\nCould we move the the appointment?"
    assert client.put(f"/api/sessions/{sid}/responses", json={"item_key": key, "value": text}, headers=HEADERS).is_success
    assert client.post(f"/api/sessions/{sid}/coaching", json={"item_key": key}, headers=HEADERS).status_code == 403
    assert client.post(f"/api/sessions/{sid}/parts/0/submit", headers=HEADERS).is_success
    result = client.post(f"/api/sessions/{sid}/coaching", json={"item_key": key}, headers=HEADERS).json()
    assert result["checklist"] == group["stimulus"]["requirements"]
    labels = [check["label"] for check in result["checks"]]
    assert labels == group["stimulus"]["requirements"] + ["Greeting", "Closing"]
    greeting = next(check for check in result["checks"] if check["label"] == "Greeting")
    assert greeting == {**greeting, "found": True, "quote": "Dear colleague,"}
    assert "the the" in [note["quote"] for note in result["notes"]]
    # every quote is an exact excerpt of what the learner submitted
    assert all(c["quote"] in text for c in result["checks"]) and all(n["quote"] in text for n in result["notes"])
    assert "score" not in result


def test_official_history_does_not_turn_practice_into_a_band(client):
    report = {"taken_on": "2026-01-21", "reading": 5, "listening": 5.5, "writing": 5, "speaking": 5.5}
    response = client.post("/api/scores/official", json=report, headers=HEADERS)
    assert response.is_success and response.json()["overall"] == 5.5
    history = client.get("/api/scores/official").json()
    assert any(row["taken_on"] == report["taken_on"] and row["overall"] == 5.5 for row in history)


def test_listen_and_repeat_uses_five_point_practice_rubric(client):
    sid = client.post("/api/sessions", json={"kind": "drill", "task": "listen_repeat"}, headers=HEADERS).json()["id"]
    group = client.post(f"/api/sessions/{sid}/parts/0/start", headers=HEADERS).json()["active"]["groups"][0]
    result = client.post(f"/api/sessions/{sid}/parts/0/submit", headers=HEADERS).json()
    assert result["feedback"]["groups"][0]["rubric"]["scale"] == 5
    key = f"{group['id']}:{group['items'][0]['id']}"
    mark = client.post(f"/api/sessions/{sid}/self-marks", json={"item_key": key, "score": 0}, headers=HEADERS)
    assert mark.is_success and mark.json()["max_score"] == 5


def test_unreviewed_diagnostic_is_visible_but_unreviewed_mock_is_blocked(client, monkeypatch):
    from app import content

    diagnostic = content.get_form("diagnostic-a")
    mock = {**diagnostic, "id": "draft-mock", "kind": "mock"}
    monkeypatch.setattr(content, "load_forms", lambda: [diagnostic, mock])
    forms = client.get("/api/tests").json()
    assert [(form["id"], form["reviewed"]) for form in forms] == [("diagnostic-a", False)]
    response = client.post("/api/sessions", json={"kind": "form", "form_id": mock["id"]}, headers=HEADERS)
    assert response.status_code == 409
    assert response.json()["detail"]["code"] == "form_unreviewed"


def test_writes_require_client_header(client):
    r = client.post("/api/sessions", json={"kind": "drill", "task": "daily_life"})
    assert r.status_code == 403
    r = client.post("/api/sessions", json={"kind": "drill", "task": "daily_life"},
                    headers={**HEADERS, "Origin": "https://evil.example"})
    assert r.status_code == 403


def test_foreign_host_is_refused(client):
    assert client.get("/api/health", headers={"Host": "attacker.example"}).status_code == 403


def test_guided_drill_marks_and_reveals_feedback(client):
    sid = client.post("/api/sessions", json={"kind": "drill", "task": "daily_life", "mode": "guided"},
                      headers=HEADERS).json()["id"]
    state = client.post(f"/api/sessions/{sid}/parts/0/start", headers=HEADERS).json()
    group = state["active"]["groups"][0]
    assert "answer" not in str(group["items"])
    first = group["items"][0]
    key = f"{group['id']}:{first['id']}"
    r = client.put(f"/api/sessions/{sid}/responses", json={"item_key": key, "value": first["options"][0]["id"],
                                                         "request_id": "r1", "seq": 1}, headers=HEADERS)
    assert r.json()["ok"]
    # an older write arriving late does not overwrite a newer one
    client.put(f"/api/sessions/{sid}/responses", json={"item_key": key, "value": "zzz", "request_id": "r0", "seq": 0},
               headers=HEADERS)
    res = client.post(f"/api/sessions/{sid}/parts/0/submit", headers=HEADERS).json()
    assert res["result"]["total"] == len(group["items"])
    fb = res["feedback"]["groups"][0]
    assert fb["responses"][first["id"]] == first["options"][0]["id"]
    assert "explanation" in fb["items"][0]
    # submitting again is idempotent
    again = client.post(f"/api/sessions/{sid}/parts/0/submit", headers=HEADERS).json()
    assert again["result"] == res["result"]
    # cannot write to a closed part
    r = client.put(f"/api/sessions/{sid}/responses", json={"item_key": key, "value": "a"}, headers=HEADERS)
    assert r.status_code == 409


def test_timed_review_is_locked_until_finished(client):
    sid = client.post("/api/sessions", json={"kind": "drill", "task": "build_sentence", "mode": "timed"},
                      headers=HEADERS).json()["id"]
    state = client.post(f"/api/sessions/{sid}/parts/0/start", headers=HEADERS).json()
    assert state["parts"][0]["deadline"] is not None
    assert client.get(f"/api/sessions/{sid}/review").status_code == 403
    client.post(f"/api/sessions/{sid}/parts/0/submit", headers=HEADERS)
    review = client.get(f"/api/sessions/{sid}/review").json()
    assert review["session"]["status"] == "submitted"
    assert review["summary"]["sections"][0]["section"] == "writing"


def _answer_part(client, sid, state, correct: bool):
    """Answer every choice/cloze item in the active part, either all right or all wrong."""
    for group in state["active"]["groups"]:
        for item in group["items"]:
            key = f"{group['id']}:{item['id']}"
            if item["kind"] == "choice":
                value = None
            elif item["kind"] == "blank":
                value = "zz"
            else:
                continue
            client.put(f"/api/sessions/{sid}/responses", json={"item_key": key, "value": value}, headers=HEADERS)
    if correct:
        # use the review data of a throwaway guided drill? Simpler: read keys directly from content.
        from app import content
        for pack in content.load_all_packs():
            for g in pack.groups:
                if g.id not in {x["id"] for x in state["active"]["groups"]}:
                    continue
                if g.task == "complete_words":
                    for b in content.parse_cloze(g.stimulus.text)[1]:
                        client.put(f"/api/sessions/{sid}/responses",
                                   json={"item_key": f"{g.id}:{b['id']}", "value": b["answers"][0]}, headers=HEADERS)
                else:
                    for it in g.items:
                        client.put(f"/api/sessions/{sid}/responses",
                                   json={"item_key": f"{g.id}:{it.id}", "value": it.answer}, headers=HEADERS)


def _run_routing(client, correct: bool) -> str:
    sid = client.post("/api/sessions", json={"kind": "form", "form_id": "diagnostic-a"}, headers=HEADERS).json()["id"]
    state = client.post(f"/api/sessions/{sid}/parts/0/start", headers=HEADERS).json()
    _answer_part(client, sid, state, correct)
    client.post(f"/api/sessions/{sid}/parts/0/submit", headers=HEADERS)
    state = client.post(f"/api/sessions/{sid}/parts/1/start", headers=HEADERS).json()
    return state["active"]["groups"][0]["id"]


def test_adaptive_routing_both_branches(client):
    assert _run_routing(client, correct=True) == "dx-rd-ac-02"    # upper module
    assert _run_routing(client, correct=False) == "dx-rd-ac-01"   # lower module


def test_reserved_groups_never_appear_in_drills(client):
    for _ in range(3):
        sid = client.post("/api/sessions", json={"kind": "drill", "task": "academic_passage", "mode": "guided"},
                          headers=HEADERS).json()["id"]
        state = client.post(f"/api/sessions/{sid}/parts/0/start", headers=HEADERS).json()
        assert not state["active"]["groups"][0]["id"].startswith("dx-")


def test_self_marking_open_task(client):
    sid = client.post("/api/sessions", json={"kind": "drill", "task": "email", "mode": "guided"},
                      headers=HEADERS).json()["id"]
    state = client.post(f"/api/sessions/{sid}/parts/0/start", headers=HEADERS).json()
    gid = state["active"]["groups"][0]["id"]
    client.put(f"/api/sessions/{sid}/responses", json={"item_key": f"{gid}:response", "value": "Dear Ms. Rivera, ..."},
               headers=HEADERS)
    # cannot self-mark before submitting
    early = client.post(f"/api/sessions/{sid}/self-marks", json={"item_key": f"{gid}:response", "score": 4},
                        headers=HEADERS)
    assert early.status_code == 409
    fb = client.post(f"/api/sessions/{sid}/parts/0/submit", headers=HEADERS).json()["feedback"]
    assert fb["groups"][0]["rubric"]["scale"] == 5
    r = client.post(f"/api/sessions/{sid}/self-marks", json={"item_key": f"{gid}:response", "score": 4,
                                                             "checks": {"0": True}, "note": "ok"}, headers=HEADERS)
    assert r.json()["score"] == 4
    bad = client.post(f"/api/sessions/{sid}/self-marks", json={"item_key": f"{gid}:response", "score": 9},
                      headers=HEADERS)
    assert bad.status_code == 422
    dash = client.get("/api/dashboard").json()
    email = next(t for t in dash["tasks"] if t["task"] == "email")
    assert email["self_count"] >= 1


def test_official_score_endpoint(client):
    r = client.post("/api/scores/overall", json={"reading": 5, "listening": 5.5, "writing": 5, "speaking": 5.5},
                    headers=HEADERS)
    assert r.json() == {"overall": 5.5, "cefr": "C1"}
