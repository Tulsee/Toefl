import json
import sqlite3
from pathlib import Path
from runpy import run_path
from types import SimpleNamespace

import pytest

from app import coaching, content, db, marking, scoring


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
