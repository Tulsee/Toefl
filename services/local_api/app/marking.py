"""Deterministic marking for objective items. Open responses are marked by rubric (self-marking)."""

from __future__ import annotations

import re
from typing import Any

from .content import BuildSentenceGroup, CompleteWordsGroup, ListeningGroup, ReadingGroup, parse_cloze

MARKING_VERSION = "objective-1"


def normalize_letters(value: Any) -> str:
    """Case-insensitive; ignores spaces and stray punctuation, keeps letters, apostrophes and hyphens."""
    return re.sub(r"[^a-z'-]", "", str(value or "").casefold())


def _result(correct: bool, given: Any, **extra: Any) -> dict[str, Any]:
    skipped = given in (None, "", []) or (isinstance(given, str) and not given.strip())
    return {
        "correct": correct,
        "score": 1.0 if correct else 0.0,
        "max_score": 1.0,
        "detail": {"given": given, "skipped": skipped, "marking": MARKING_VERSION, **extra},
    }


def mark_group(group: Any, responses: dict[str, Any]) -> dict[str, dict[str, Any]]:
    """Return {item_id: result} for every objectively marked item in the group."""
    marks: dict[str, dict[str, Any]] = {}
    if isinstance(group, CompleteWordsGroup):
        _, blanks = parse_cloze(group.stimulus.text)
        for blank in blanks:
            given = responses.get(blank["id"])
            value = normalize_letters(given)
            accepted = {normalize_letters(a) for a in blank["answers"]}
            accepted |= {normalize_letters(blank["prefix"] + a) for a in blank["answers"]}
            marks[blank["id"]] = _result(bool(value) and value in accepted, given, word=blank["word"])
    elif isinstance(group, (ReadingGroup, ListeningGroup)):
        for item in group.items:
            given = responses.get(item.id)
            marks[item.id] = _result(given == item.answer, given)
    elif isinstance(group, BuildSentenceGroup):
        for item in group.items:
            given = responses.get(item.id)
            ok = isinstance(given, list) and given in item.answers
            marks[item.id] = _result(ok, given)
    return marks
