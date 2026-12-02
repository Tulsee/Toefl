from conftest import HEADERS


def test_health_and_bootstrap(client):
    assert client.get("/api/health").json()["ok"] is True
    boot = client.get("/api/bootstrap").json()
    assert len(boot["profile"]["tasks"]) == 12
    assert boot["content"]["groups"] > 20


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
