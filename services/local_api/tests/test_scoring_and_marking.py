import json
import hashlib
import sqlite3
from pathlib import Path
from random import Random
from runpy import run_path
from types import SimpleNamespace

import pytest

from app import coaching, content, db, marking, scoring, sessions


@pytest.mark.parametrize(
    "bands, expected",
    [
        ((5.0, 5.5, 5.0, 5.5), 5.5),   # ETS example: mean 5.25 rounds up
        ((5.0, 5.0, 5.0, 5.5), 5.0),   # mean 5.125
        ((5.0, 5.5, 5.5, 5.5), 5.5),   # mean 5.375
        ((5.5, 5.5, 5.5, 6.0), 5.5),   # mean 5.625
        ((5.5, 5.5, 6.0, 6.0), 6.0),   # mean 5.75 rounds up
        ((1.0, 1.0, 1.0, 1.0), 1.0),
        ((6.0, 6.0, 6.0, 6.0), 6.0),
    ],
)
def test_overall_band(bands, expected):
    assert scoring.overall_band(*bands) == expected


@pytest.mark.parametrize("bad", [(0.5, 5, 5, 5), (5.25, 5, 5, 5), (6.5, 5, 5, 5)])
def test_overall_band_rejects_invalid(bad):
    with pytest.raises(ValueError):
        scoring.overall_band(*bad)


def test_cefr_labels():
    assert scoring.cefr_for(5.5) == "C1"
    assert scoring.cefr_for(4.5) == "B2"
    assert scoring.cefr_for(6.0) == "C2"


def test_parse_cloze_with_alternatives():
    segments, blanks = content.parse_cloze("First sentence. The neigh[borhoods|bourhoods] are tem[perature].")
    assert [b["word"] for b in blanks] == ["neighborhoods", "temperature"]
    assert blanks[0]["answers"] == ["borhoods", "bourhoods"]
    assert [s["type"] for s in segments].count("blank") == 2
    assert segments[1] == {"type": "blank", "id": "b1", "prefix": "neigh", "length": 8}


def _group(task_payload):
    return content.GroupAdapter.validate_python(task_payload)


PROV = {"origin": "original", "author": "test", "created": "2026-12-02"}


def test_cloze_marking_normalization():
    g = _group({"id": "t-cw", "task": "complete_words", "title": "t", "topic": "t", "level": "B2",
                "provenance": PROV, "stimulus": {"text": "Intro sentence. A neigh[borhood|bourhood] is kno[wn]."}})
    marks = marking.mark_group(g, {"b1": " Bourhood ", "b2": "known"})
    assert marks["b1"]["correct"] is True          # alternative spelling, case and spaces ignored
    assert marks["b2"]["correct"] is True          # full word typed is accepted
    marks = marking.mark_group(g, {"b1": "borhod"})
    assert marks["b1"]["correct"] is False
    assert marks["b2"]["detail"]["skipped"] is True


def test_sentence_marking_accepts_alternatives():
    g = _group({"id": "t-bs", "task": "build_sentence", "title": "t", "topic": "t", "level": "B2", "provenance": PROV,
                "stimulus": {"speaker": "A", "context": "?"},
                "items": [{"id": "s1", "chunks": [{"id": "a", "text": "x"}, {"id": "b", "text": "y"}, {"id": "c", "text": "z"}],
                           "answers": [["a", "b", "c"], ["a", "c", "b"]], "explanation": "e"}]})
    assert marking.mark_group(g, {"s1": ["a", "c", "b"]})["s1"]["correct"] is True
    assert marking.mark_group(g, {"s1": ["b", "a", "c"]})["s1"]["correct"] is False
    assert marking.mark_group(g, {})["s1"]["correct"] is False


def test_all_shipped_content_is_valid():
    assert content.validate_everything() == []


def test_fresh_selection_counts_families_and_avoids_reserved_variants():
    with sqlite3.connect(":memory:", isolation_level=None) as conn:
        conn.row_factory = sqlite3.Row
        db.migrate(conn)
        conn.executemany(
            """INSERT INTO task_group(id, revision, pack_id, task, section, level, topic,
                                      reserved, active, review_state, data, data_hash)
               VALUES (?, 1, 'test', 'daily_life', 'reading', 'B2', 'Test', ?, 1, 'checked', ?, '')""",
            [(gid, reserved, json.dumps({"family": family})) for gid, reserved, family in [
                ("one", 0, "same"), ("two", 0, "same"), ("three", 0, "other"),
                ("reserved", 1, "benchmark"), ("variant", 0, "benchmark"),
            ]],
        )
        first = sessions.pick_groups(conn, "daily_life", 4, Random(1), unseen_only=True)
        assert len(first) == 2 and "three" in {group[0] for group in first}
        conn.execute("INSERT INTO exposure VALUES ('one', 'old-session', '2026-12-03', 1)")
        assert sessions.pick_groups(conn, "daily_life", 4, Random(1), unseen_only=True) == [["three", 1]]


def test_spoken_revision_keeps_its_own_audio(tmp_path, monkeypatch):
    group = next(g for p in content.load_all_packs() for g in p.groups if g.task == "conversation")
    older = group.model_copy(deep=True)
    older.revision = 1
    revised = older.model_copy(deep=True)
    revised.revision = 2
    revised.stimulus.lines[0].text = "A replacement introduction."
    monkeypatch.setattr(content.config, "CONTENT_DIR", tmp_path)
    audio_dir = tmp_path / "packs" / "test" / "audio"
    audio_dir.mkdir(parents=True)

    def write_clip(group, name):
        _, lines, gap = next(content.audio_clips(group))
        (audio_dir / f"{name}.wav").touch()
        (audio_dir / f"{name}.timing.json").write_text(
            json.dumps({"source_hash": content.clip_source_hash(lines, gap)}), encoding="utf-8"
        )

    write_clip(older, older.id)
    assert content.available_audio_name("test", older.id, older) == older.id
    assert content.available_audio_name("test", revised.id, revised) is None
    new_name = content.revision_audio_name(revised, revised.id)
    write_clip(revised, new_name)
    assert content.available_audio_name("test", revised.id, revised) == new_name
    assert content.available_audio_name("test", older.id, older) == older.id


def test_local_drafting_keeps_new_model_output_unreviewed_and_rejects_copies():
    script = Path(__file__).resolve().parents[3] / "scripts" / "draft_content.py"
    functions = run_path(str(script))
    assert functions["RULES"].keys() == content.TASK_SECTION.keys()
    sample = next(group for pack in content.load_all_packs() for group in pack.groups if group.task == "email")
    payload = sample.model_dump(mode="json")
    group, signature = functions["validate_draft"](payload, "email", "C1", "test-model", [])
    assert group.review_state == "draft" and group.provenance.origin == "generated"
    with pytest.raises(ValueError, match="near-duplicate"):
        functions["validate_draft"](payload, "email", "C1", "test-model", [signature])


def test_speech_diff_requires_recognizable_audio(tmp_path, monkeypatch):
    monkeypatch.setattr(coaching.config, "DATA_DIR", tmp_path)
    monkeypatch.setenv("BANDWISE_WHISPER_MODEL_DIR", str(tmp_path))
    folder = tmp_path / "recordings"
    folder.mkdir()
    (folder / "clip.wav").write_bytes(b"fixture")
    segment = SimpleNamespace(start=0, end=2, text="Please bring notebook",
                              avg_logprob=-0.5, no_speech_prob=0.1)
    engine = SimpleNamespace(transcribe=lambda *a, **kw: (iter([segment]), None))
    monkeypatch.setattr(coaching, "_speech_engine", lambda _: engine)
    monkeypatch.setattr(coaching, "_decode", lambda _: [0.0] * 16000)
    result = coaching.speech("recordings/clip.wav", "Please bring your notebook")
    assert result["differences"] == [{"expected": "your", "heard": ""}]
    assert "score" not in result
    segment.avg_logprob = -2
    assert coaching.speech("recordings/clip.wav", "Please bring your notebook")["differences"] == []


def test_mock_layout_requires_both_branches_and_unique_groups():
    form = content.get_form("diagnostic-a")
    assert content.mock_layout_errors(form) == []
    form["parts"][1]["candidates"] = {"lower": form["parts"][0]["groups"], "upper": []}
    errors = content.mock_layout_errors(form)
    assert any("nonempty lower and upper" in error for error in errors)
    assert any("reuses group" in error for error in errors)


def test_editorial_checks_reject_malformed_generated_content():
    cloze = _group({"id": "test-cloze", "task": "complete_words", "title": "Cloze", "topic": "Test",
                    "level": "B2", "provenance": PROV, "stimulus": {"text": "First sentence. kno[|] []"}})
    assert any("nonempty letter suffixes" in error for error in content.check_group(cloze))
    assert any("malformed cloze brackets" in error for error in content.check_group(cloze))

    choice = _group({"id": "test-choice", "task": "daily_life", "title": "Choice", "topic": "Test",
                     "level": "B2", "provenance": PROV, "review_state": "reviewed",
                     "stimulus": {"format": "notice", "text": "The library opens at noon."},
                     "items": [{"id": "q1", "prompt": "When does it open?", "answer": "a",
                                "options": [{"id": "a", "text": "At noon"}, {"id": "b", "text": " at NOON "},
                                            {"id": "c", "text": "In the evening"}],
                                "evidence": [""], "explanation": "The notice states the opening time."}]})
    errors = content.check_group(choice)
    assert any("nonempty and distinct" in error for error in errors)
    assert any("evidence not found" in error for error in errors)
    assert any("note for every distractor" in error for error in errors)


def test_invalid_pack_update_preserves_active_revision_and_history(tmp_path, monkeypatch):
    original = next(
        group.model_dump(mode="json")
        for pack in content.load_all_packs()
        for group in pack.groups
        if group.id == "rd-dl-001"
    )
    monkeypatch.setattr(content.config, "CONTENT_DIR", tmp_path)
    pack_dir = tmp_path / "packs" / "test"
    pack_dir.mkdir(parents=True)
    (pack_dir / "manifest.json").write_text(
        json.dumps({"id": "test", "files": ["groups.json"]}), encoding="utf-8"
    )
    groups_path = pack_dir / "groups.json"
    groups_path.write_text(json.dumps([original]), encoding="utf-8")
    with sqlite3.connect(":memory:", isolation_level=None) as conn:
        conn.row_factory = sqlite3.Row
        db.migrate(conn)
        assert content.sync_content(conn)["imported"] == ["test"]

        legacy = json.dumps({key: value for key, value in original.items() if key not in {"family", "reviews"}},
                            ensure_ascii=False, sort_keys=True)
        conn.execute("UPDATE task_group SET data=?, data_hash=?", (legacy, hashlib.sha256(legacy.encode()).hexdigest()))
        assert content.sync_content(conn)["imported"] == ["test"]
        assert json.loads(conn.execute("SELECT data FROM task_group").fetchone()["data"]) == original

        changed = {**original, "title": "Edited question"}
        groups_path.write_text(json.dumps([changed]), encoding="utf-8")
        assert "without a revision bump" in content.sync_content(conn)["skipped"][0]["errors"][0]

        previous_revision = original["revision"]
        groups_path.write_text(json.dumps([{**changed, "revision": previous_revision + 1}]), encoding="utf-8")
        assert content.sync_content(conn)["imported"] == ["test"]

        groups_path.write_text("[123]", encoding="utf-8")
        assert content.sync_content(conn)["skipped"]
        rows = conn.execute("SELECT revision, active, data FROM task_group ORDER BY revision").fetchall()
        assert [(row["revision"], row["active"]) for row in rows] == [(previous_revision, 0), (previous_revision + 1, 1)]
        assert json.loads(rows[0]["data"])["title"] == original["title"]


def test_public_view_hides_keys():
    def keys(value):
        if isinstance(value, dict):
            yield from value
            for nested in value.values():
                yield from keys(nested)
        elif isinstance(value, list):
            for nested in value:
                yield from keys(nested)

    private = {"answer", "answers", "explanation", "evidence", "option_notes", "samples"}
    for pack in content.load_all_packs():
        for group in pack.groups:
            assert private.isdisjoint(keys(content.public_view(group, pack.pack_id)))


def _coach(group_id: str, text: str) -> dict:
    group = next(g for p in content.load_all_packs() for g in p.groups if g.id == group_id)
    return coaching.writing(content.review_view(group, "test")["stimulus"], text, group.task)


def test_writing_coaching_quotes_learner_text_and_separates_strong_from_weak_samples():
    group = next(g for p in content.load_all_packs() for g in p.groups if g.id == "mc-wr-ad")
    strong, weak = sorted(group.samples, key=lambda s: -s.level)
    good, poor = _coach("mc-wr-ad", strong.text), _coach("mc-wr-ad", weak.text)
    found = lambda result: {c["label"] for c in result["checks"] if c["found"]}  # noqa: E731
    assert {"Your position", "Responds to Hannah", "Responds to Diego", "A reason", "A specific example",
            "Linking words"} <= found(good)
    assert {"A specific example", "Linking words"}.isdisjoint(found(poor))
    for result, text in ((good, strong.text), (poor, weak.text)):
        assert all(c["quote"] in text for c in result["checks"])
        assert "score" not in result and "band" not in result


def test_email_coaching_flags_register_and_missing_parts():
    text = "hey ms ortiz\n\ni dropped the projector, sorry!! what should i do\n\nlina"
    result = _coach("mc-wr-em", text)
    checks = {c["label"]: c for c in result["checks"]}
    assert checks["Greeting"]["quote"] == "hey ms ortiz" and "casual" in checks["Greeting"]["tip"]
    assert not checks["Closing"]["found"]
    tips = " ".join(n["tip"] for n in result["notes"])
    assert "informal" in tips and "capital" in tips and "short" in tips
    # "Ms." and "a.m." do not end sentences, but "p.m. We" does
    spans = coaching._sentences("Dear Ms. Ortiz, see you at 9 a.m. tomorrow. It ends at 5 p.m. We can stay.")
    assert len(spans) == 3


def test_spoken_numbers_compare_equal_to_digits():
    assert coaching._spoken_tokens("Rinse for at least fifteen minutes") == coaching._spoken_tokens(
        "Rinse for at least 15 minutes")
    assert coaching._spoken_tokens("twenty-five students") == ["25", "students"]


def test_damaged_recordings_get_a_clear_message(tmp_path, monkeypatch):
    pytest.importorskip("av")
    from fastapi import HTTPException

    monkeypatch.setattr(coaching.config, "DATA_DIR", tmp_path)
    monkeypatch.setenv("BANDWISE_WHISPER_MODEL_DIR", str(tmp_path))
    folder = tmp_path / "recordings"
    folder.mkdir()
    for name, data in (("empty.webm", b""), ("noise.webm", bytes(range(256)) * 8)):
        (folder / name).write_bytes(data)
        with pytest.raises(HTTPException) as caught:
            coaching.speech(f"recordings/{name}", "Hello")
        assert caught.value.status_code == 422
