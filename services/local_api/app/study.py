"""Study library: the vocabulary word list and the grammar rule book.

Both are read-only reference content kept as JSON under content/study. The only learner
state is the set of words marked as known, stored in the meta table so that export,
backup and reset already cover it.
"""

from __future__ import annotations

import json
import re
import sqlite3
from pathlib import Path
from typing import Any, Literal

from pydantic import BaseModel, Field, ValidationError

from . import config, db
from .profile import load_profile

Level = Literal["B1", "B2", "C1", "C2"]
KNOWN_KEY = "study.known_words"


class Word(BaseModel):
    word: str = Field(min_length=1)
    pos: str = Field(min_length=1)
    level: Level
    meaning: str = Field(min_length=1)
    example: str = Field(min_length=1)
    synonyms: list[str] = []
    antonyms: list[str] = []
    forms: list[str] = []
    note: str | None = None


class Theme(BaseModel):
    id: str
    title: str
    description: str
    words: list[Word] = Field(min_length=1)


class Practice(BaseModel):
    task: str
    skill: str | None = None


class Rule(BaseModel):
    rule: str = Field(min_length=1)
    pattern: str | None = None
    examples: list[str] = Field(min_length=1)


class Confusion(BaseModel):
    wrong: str = Field(min_length=1)
    right: str = Field(min_length=1)
    why: str = Field(min_length=1)


class Topic(BaseModel):
    id: str
    title: str
    level: Level
    summary: str
    practice: Practice | None = None
    rules: list[Rule] = Field(min_length=2)
    confusions: list[Confusion] = Field(min_length=2)
    remember: str = Field(min_length=1)


class Category(BaseModel):
    id: str
    title: str
    description: str
    topics: list[Topic] = Field(min_length=1)


def word_id(word: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", word.casefold()).strip("-")


def word_pattern(word: str) -> re.Pattern[str]:
    """Match the word and its inflections (analyze → analyzed, account for → accounts for).

    The web app highlights examples with the same rule (lib/study.ts).
    """
    parts = [re.escape(part[: max(4, len(part) - 2)]) + r"\w*" for part in word.casefold().split()]
    return re.compile(r"\b" + r"\s+".join(parts), re.IGNORECASE)


def _read(folder: str) -> list[tuple[Path, Any]]:
    out = []
    for path in sorted((config.CONTENT_DIR / "study" / folder).glob("*.json")):
        out.append((path, json.loads(path.read_text(encoding="utf-8"))))
    return out


def load_vocabulary() -> list[Theme]:
    return [Theme.model_validate(data) for _, data in _read("vocabulary")]


def load_grammar() -> list[Category]:
    return [Category.model_validate(data) for _, data in _read("grammar")]


def vocabulary_view(conn: sqlite3.Connection) -> dict[str, Any]:
    themes = []
    for theme in load_vocabulary():
        words = [{"id": word_id(w.word), **w.model_dump(exclude_none=True)} for w in theme.words]
        themes.append({"id": theme.id, "title": theme.title, "description": theme.description, "words": words})
    return {"themes": themes, "known": known_words(conn)}


def grammar_view() -> dict[str, Any]:
    return {"categories": [category.model_dump(exclude_none=True) for category in load_grammar()]}


def known_words(conn: sqlite3.Connection) -> list[str]:
    row = conn.execute("SELECT value FROM meta WHERE key = ?", (KNOWN_KEY,)).fetchone()
    return json.loads(row["value"]) if row else []


def set_known(conn: sqlite3.Connection, word: str, known: bool) -> list[str]:
    valid = {word_id(w.word) for theme in load_vocabulary() for w in theme.words}
    if word not in valid:
        raise KeyError(word)
    with db.tx(conn):
        current = set(known_words(conn))
        if known:
            current.add(word)
        else:
            current.discard(word)
        conn.execute(
            "INSERT INTO meta(key, value) VALUES (?, ?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",
            (KNOWN_KEY, json.dumps(sorted(current))),
        )
    return sorted(current)


def forget_known(conn: sqlite3.Connection) -> None:
    conn.execute("DELETE FROM meta WHERE key = ?", (KNOWN_KEY,))


def validate(task_skills: dict[str, set[str]]) -> list[str]:
    """Structural checks for the study library. task_skills maps each task to the subskills
    its practice groups cover, so every Practise button starts a drill that has content."""
    errors: list[str] = []
    tasks = load_profile()["tasks"]

    seen_themes: set[str] = set()
    seen_words: dict[str, str] = {}
    for path, data in _read("vocabulary"):
        try:
            theme = Theme.model_validate(data)
        except ValidationError as exc:
            errors.append(f"[study/vocabulary/{path.name}] {exc.error_count()} schema error(s): {exc.errors()[0]['msg']}")
            continue
        if theme.id in seen_themes:
            errors.append(f"[study/vocabulary/{path.name}] duplicate theme id {theme.id}")
        seen_themes.add(theme.id)
        for word in theme.words:
            key = word_id(word.word)
            if key in seen_words:
                errors.append(f"[study] word '{word.word}' is in both {seen_words[key]} and {theme.id}")
            seen_words[key] = theme.id
            if not word_pattern(word.word).search(word.example):
                errors.append(f"[study/{theme.id}] the example for '{word.word}' does not use the word")

    seen_topics: set[str] = set()
    for path, data in _read("grammar"):
        try:
            category = Category.model_validate(data)
        except ValidationError as exc:
            errors.append(f"[study/grammar/{path.name}] {exc.error_count()} schema error(s): {exc.errors()[0]['msg']}")
            continue
        for topic in category.topics:
            if topic.id in seen_topics:
                errors.append(f"[study/grammar] duplicate topic id {topic.id}")
            seen_topics.add(topic.id)
            if topic.practice:
                task, skill = topic.practice.task, topic.practice.skill
                if task not in tasks:
                    errors.append(f"[study/{topic.id}] unknown practice task {task}")
                elif task not in task_skills:
                    errors.append(f"[study/{topic.id}] no practice content for {task}")
                elif skill and skill not in task_skills[task]:
                    errors.append(f"[study/{topic.id}] no {task} practice covers the skill {skill}")
            for confusion in topic.confusions:
                if confusion.wrong.strip() == confusion.right.strip():
                    errors.append(f"[study/{topic.id}] a confusion has the same wrong and right sentence")

    if not seen_words:
        errors.append("[study] the vocabulary list is empty")
    if not seen_topics:
        errors.append("[study] the grammar rule book is empty")
    return errors

