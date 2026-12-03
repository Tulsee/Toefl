"""Generate fresh sentence-building questions from reviewed grammar patterns."""

from __future__ import annotations

import hashlib
import itertools
import json
import random
import sqlite3

from fastapi import HTTPException

from . import content, db

PLACES = (
    "the campus bookstore", "the library kiosk", "the help desk", "the print station",
    "the writing center", "the tutoring service", "the equipment counter", "the study center",
)
QUESTIONS = (
    ("I need to check its hours.", "when", "opens"),
    ("I need to check its closing time.", "when", "closes"),
    ("I need to find it.", "where", "is located"),
    ("I'm trying to find out if it is operating today.", "whether", "is open today"),
)
OPENINGS = (
    ("Could you", "tell me"), ("Would you", "tell me"),
    ("Could you", "check"), ("Would you", "check"),
)


def sentence_drill(conn: sqlite3.Connection, count: int = 5,
                   rng: random.Random | None = None) -> list[list[str | int]]:
    rng = rng or random.Random()
    existing = {
        row["id"] for row in conn.execute("SELECT id FROM task_group WHERE pack_id=?", (content.LOCAL_DRAFT_PACK,))
    }
    # Different polite openings for the same subject and question share a family.
    families = list(itertools.product(PLACES, QUESTIONS))
    rng.shuffle(families)
    groups: list[list[str | int]] = []
    for subject, (context, connector, predicate) in families:
        identity = f"sentence-v1:{subject}:{connector}:{predicate}"
        group_id = "local-sentence-" + hashlib.sha256(identity.encode()).hexdigest()[:16]
        if group_id in existing:
            continue
        opening, verb = rng.choice(OPENINGS)
        words = [opening, verb, connector, subject, predicate]
        chunks = [{"id": f"c{i}", "text": text} for i, text in enumerate(words, start=1)]
        group = content.GroupAdapter.validate_python({
            "id": group_id,
            "task": "build_sentence",
            "title": f"An indirect question about {subject}",
            "topic": "Campus services",
            "level": "B1",
            "subskills": ["questions", "word_order"],
            "review_state": "checked",
            "provenance": {"origin": "template", "author": "Bandwise local sentence template v1",
                           "created": db.utcnow().date().isoformat()},
            "stimulus": {"speaker": "You", "context": context},
            "items": [{
                "id": "s1", "chunks": chunks, "answers": [[chunk["id"] for chunk in chunks]], "end": "?",
                "explanation": f"Start with the polite request. After '{connector}', use the subject before the verb: "
                               f"'{subject} {predicate}'.",
            }],
        })
        errors = content.check_group(group)
        if errors:
            raise ValueError("; ".join(errors))
        data = json.dumps(group.model_dump(mode="json"), ensure_ascii=False, sort_keys=True)
        conn.execute(
            """INSERT INTO task_group(id, revision, pack_id, task, section, level, topic,
                   reserved, active, review_state, data, data_hash)
               VALUES (?, ?, ?, ?, 'writing', ?, ?, 0, 1, ?, ?, ?)""",
            (group.id, group.revision, content.LOCAL_DRAFT_PACK, group.task, group.level, group.topic,
             group.review_state, data, hashlib.sha256(data.encode("utf-8")).hexdigest()),
        )
        groups.append([group.id, group.revision])
        if len(groups) == count:
            break
    if not groups:
        raise HTTPException(409, {"code": "generation_exhausted",
                                  "message": "You've used every variation in this sentence template."})
    return groups
