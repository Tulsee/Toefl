"""Evidence-based open-response coaching without automatic marks."""

from __future__ import annotations

import os
import re
from difflib import SequenceMatcher
from functools import lru_cache
from pathlib import Path
from threading import Lock

from fastapi import HTTPException

from . import config

_TRANSCRIPTION_LOCK = Lock()
WORDS = re.compile(r"[A-Za-z]+(?:['’][A-Za-z]+)?")


def writing(group: object, text: str, task: str) -> dict:
    matches = list(WORDS.finditer(text))
    paragraphs = [p for p in re.split(r"\n\s*\n", text) if p.strip()]
    notes = []
    if task == "email":
        lines = [line.strip() for line in text.splitlines() if line.strip()]
        if lines and re.match(r"(?:dear|hi|hello|good morning|good afternoon)\b", lines[0], re.I):
            notes.append({"quote": lines[0], "tip": "Check that the greeting fits your relationship with the recipient."})
        checklist = group["requirements"]
    else:
        checklist = ["State your contribution to the discussion.", "Support it with a specific reason or example.",
                     "Explain how your point responds to the question or an earlier post."]
        if len(paragraphs) == 1:
            notes.append({"quote": "", "tip": "Read the opening and underline your position, reason, and example."})
    for first, second in zip(matches, matches[1:]):
        if first[0].casefold() == second[0].casefold() and text[first.end():second.start()].isspace():
            notes.append({"quote": text[first.start():second.end()],
                          "tip": "Check whether the adjacent repetition was intentional."})
            break
    return {"kind": "writing", "word_count": len(matches), "paragraph_count": len(paragraphs),
            "checklist": checklist, "notes": notes}


@lru_cache(maxsize=1)
def _speech_engine(model_dir: str):
    from faster_whisper import WhisperModel

    return WhisperModel(model_dir, device="cpu", compute_type="int8", local_files_only=True)


def speech(recording_path: str, reference: str | None) -> dict:
    model = os.environ.get("BANDWISE_WHISPER_MODEL_DIR")
    path = (config.DATA_DIR / recording_path).resolve()
    if config.recordings_dir().resolve() not in path.parents or not path.is_file():
        raise HTTPException(404, "The recording file could not be opened.")
    if not model or not Path(model).is_dir():
        raise HTTPException(503, "Set BANDWISE_WHISPER_MODEL_DIR to an installed local Faster Whisper model.")
    if not _TRANSCRIPTION_LOCK.acquire(blocking=False):
        raise HTTPException(409, "A recording is already being transcribed. Try again when it finishes.")
    try:
        engine = _speech_engine(str(Path(model).resolve()))
        results, _ = engine.transcribe(str(path), language="en", vad_filter=True,
                                       condition_on_previous_text=False, beam_size=3)
        segments = [{"start": round(segment.start, 2), "end": round(segment.end, 2),
                     "text": segment.text.strip(),
                     "uncertain": segment.avg_logprob < -1 or segment.no_speech_prob > 0.35}
                    for segment in results if segment.text.strip()]
    except (ImportError, OSError, TypeError, ValueError, RuntimeError) as exc:
        raise HTTPException(503, "Local transcription is unavailable. Check the model and audio dependencies.") from exc
    finally:
        _TRANSCRIPTION_LOCK.release()
    differences = []
    reliable = segments and not any(segment["uncertain"] for segment in segments)
    if reference and reliable:
        actual = WORDS.findall(" ".join(segment["text"] for segment in segments).casefold())
        expected = WORDS.findall(reference.casefold())
        matcher = SequenceMatcher(None, expected, actual, autojunk=False)
        differences = [{"expected": " ".join(expected[a:b]), "heard": " ".join(actual[c:d])}
                       for tag, a, b, c, d in matcher.get_opcodes() if tag != "equal"]
    return {"kind": "speech", "segments": segments, "differences": differences}
