"""Content packs: schemas, validation, import into SQLite, and the views sent to the browser.

The *public* view is what the browser receives during an attempt: no answer keys,
explanations, evidence or (when recorded audio exists) transcripts. The *review* view
is the complete record and is only released after the relevant part is submitted.
"""

from __future__ import annotations

import hashlib
import json
import logging
import math
import random
import re
import sqlite3
from dataclasses import dataclass, field
from datetime import date
from functools import lru_cache
from itertools import groupby
from pathlib import Path
from typing import Annotated, Any, Literal, Union

from pydantic import BaseModel, Field, TypeAdapter, ValidationError

from . import config, db, study
from .profile import load_profile

log = logging.getLogger("bandwise.content")
LOCAL_DRAFT_PACK = "local-generated-drafts"

Level = Literal["B1", "B2", "C1", "C2"]
ReviewState = Literal["draft", "checked", "reviewed"]
Voice = Literal["female", "male"]


# --------------------------------------------------------------------------- schemas
class Provenance(BaseModel):
    origin: Literal["original", "adapted", "template", "generated"] = "original"
    author: str
    created: str
    sources: list[str] = []
    license: str = "original"


class Option(BaseModel):
    id: str
    text: str


class ChoiceItem(BaseModel):
    id: str
    prompt: str
    options: list[Option]
    answer: str
    explanation: str
    option_notes: dict[str, str] = {}
    evidence: list[str] = []
    subskill: str | None = None


class Sample(BaseModel):
    level: int = Field(ge=0, le=5)
    text: str
    commentary: str
    item_id: str | None = None


class ReviewRecord(BaseModel):
    """One editorial decision. A group is 'reviewed' only with an approval for its current revision."""

    reviewer: Annotated[str, Field(min_length=1, pattern=r"\S")]
    date: date
    revision: int = Field(ge=1)
    decision: Literal["approved", "changes_requested", "rejected"]
    attempted_before_key: bool = False
    notes: str = ""


class GroupBase(BaseModel):
    id: str = Field(pattern=r"^[a-z0-9][a-z0-9-]*$")
    revision: int = Field(default=1, ge=1)
    title: str
    topic: str
    level: Level
    subskills: list[str] = []
    review_state: ReviewState = "checked"
    provenance: Provenance
    # Stimulus family: groups that share a source text, scenario or near-identical script.
    # A benchmark form may not share a family with another form or with the practice pool.
    family: str | None = Field(default=None, pattern=r"^[a-z0-9][a-z0-9-]*$")
    reviews: list[ReviewRecord] = []


class CompleteWordsStimulus(BaseModel):
    text: str


class CompleteWordsGroup(GroupBase):
    task: Literal["complete_words"]
    stimulus: CompleteWordsStimulus
    explanations: list[str] = []


class ReadingStimulus(BaseModel):
    format: str
    heading: str | None = None
    text: str


class ReadingGroup(GroupBase):
    task: Literal["daily_life", "academic_passage"]
    stimulus: ReadingStimulus
    items: list[ChoiceItem]


class Line(BaseModel):
    speaker: str
    voice: Voice
    text: str


class ListeningStimulus(BaseModel):
    setting: str
    lines: list[Line]


class ListeningGroup(GroupBase):
    task: Literal["choose_response", "conversation", "announcement", "academic_talk"]
    stimulus: ListeningStimulus
    items: list[ChoiceItem]


class Chunk(BaseModel):
    id: str
    text: str


class SentenceItem(BaseModel):
    id: str
    chunks: list[Chunk]
    answers: list[list[str]]
    end: str = "."
    explanation: str


class BuildSentenceStimulus(BaseModel):
    speaker: str
    context: str
    respondent: str = "You"


class BuildSentenceGroup(GroupBase):
    task: Literal["build_sentence"]
    stimulus: BuildSentenceStimulus
    items: list[SentenceItem]


class EmailStimulus(BaseModel):
    scenario: str
    recipient: str
    subject: str | None = None
    requirements: list[str]


class EmailGroup(GroupBase):
    task: Literal["email"]
    stimulus: EmailStimulus
    samples: list[Sample]


class Post(BaseModel):
    name: str
    text: str


class DiscussionStimulus(BaseModel):
    course: str
    professor: Post
    posts: list[Post]


class DiscussionGroup(GroupBase):
    task: Literal["academic_discussion"]
    stimulus: DiscussionStimulus
    samples: list[Sample]


class SpokenItem(BaseModel):
    id: str
    text: str
    seconds: int
    tip: str | None = None


class SpeakingStimulus(BaseModel):
    scenario: str
    voice: Voice
    intro: str


class RepeatGroup(GroupBase):
    task: Literal["listen_repeat"]
    stimulus: SpeakingStimulus
    items: list[SpokenItem]


class InterviewGroup(GroupBase):
    task: Literal["interview"]
    stimulus: SpeakingStimulus
    items: list[SpokenItem]
    samples: list[Sample] = []


TaskGroup = Annotated[
    Union[
        CompleteWordsGroup,
        ReadingGroup,
        ListeningGroup,
        BuildSentenceGroup,
        EmailGroup,
        DiscussionGroup,
        RepeatGroup,
        InterviewGroup,
    ],
    Field(discriminator="task"),
]
GroupAdapter: TypeAdapter[Any] = TypeAdapter(TaskGroup)

TASK_SECTION = {
    "complete_words": "reading",
    "daily_life": "reading",
    "academic_passage": "reading",
    "choose_response": "listening",
    "conversation": "listening",
    "announcement": "listening",
    "academic_talk": "listening",
    "build_sentence": "writing",
    "email": "writing",
    "academic_discussion": "writing",
    "listen_repeat": "speaking",
    "interview": "speaking",
}
OPEN_TASKS = {"email", "academic_discussion", "listen_repeat", "interview"}
SELF_MARK_SCALE = {task: 5 for task in OPEN_TASKS}
RUBRIC_FOR = {
    "email": "email",
    "academic_discussion": "academic_discussion",
    "interview": "interview",
    "listen_repeat": "listen_repeat",
}


# --------------------------------------------------------------------------- helpers
BLANK_RE = re.compile(r"([A-Za-z'-]*)\[([^\]]+)\]")
CLOZE_SUFFIX_RE = re.compile(r"[A-Za-z'-]+")


def parse_cloze(text: str) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Split 'tem[perature]' style text into display segments and keyed blanks."""
    segments: list[dict[str, Any]] = []
    blanks: list[dict[str, Any]] = []
    pos = 0
    for match in BLANK_RE.finditer(text):
        prefix = match.group(1)
        answers = [a.strip() for a in match.group(2).split("|") if a.strip()]
        if not answers:
            continue
        if match.start() > pos:
            segments.append({"type": "text", "text": text[pos:match.start()]})
        blank_id = f"b{len(blanks) + 1}"
        segments.append({"type": "blank", "id": blank_id, "prefix": prefix, "length": len(answers[0])})
        blanks.append({"id": blank_id, "prefix": prefix, "answers": answers, "word": prefix + answers[0]})
        pos = match.end()
    if pos < len(text):
        segments.append({"type": "text", "text": text[pos:]})
    return segments, blanks


def cloze_plain_text(text: str) -> str:
    return BLANK_RE.sub(lambda m: m.group(1) + m.group(2).split("|")[0], text)


def _norm(value: str) -> str:
    return re.sub(r"\s+", " ", value).strip().casefold()


def item_ids(group: Any) -> list[str]:
    if isinstance(group, CompleteWordsGroup):
        return [b["id"] for b in parse_cloze(group.stimulus.text)[1]]
    if isinstance(group, (EmailGroup, DiscussionGroup)):
        return ["response"]
    return [item.id for item in group.items]


def group_skills(group: Any) -> set[str]:
    skills = set(group.subskills)
    if isinstance(group, (ReadingGroup, ListeningGroup)):
        skills.update(item.subskill for item in group.items if item.subskill)
    return skills


def source_text(group: Any) -> str | None:
    if isinstance(group, ReadingGroup):
        return group.stimulus.text
    if isinstance(group, ListeningGroup):
        return "\n".join(line.text for line in group.stimulus.lines)
    return None


def word_count(text: str) -> int:
    return len(re.findall(r"[A-Za-z0-9'’-]+", text))


def stimulus_signature(group: Any) -> str:
    """Lower-case word stream of everything a test taker reads or hears before the questions."""
    if isinstance(group, CompleteWordsGroup):
        text = cloze_plain_text(group.stimulus.text)
    elif isinstance(group, (RepeatGroup, InterviewGroup)):
        text = " ".join(item.text for item in group.items)
    elif isinstance(group, BuildSentenceGroup):
        text = group.stimulus.context + " " + " ".join(
            " ".join(chunk.text for chunk in item.chunks) for item in group.items)
    elif isinstance(group, EmailGroup):
        text = group.stimulus.scenario + " " + " ".join(group.stimulus.requirements)
    elif isinstance(group, DiscussionGroup):
        text = " ".join([group.stimulus.professor.text, *(post.text for post in group.stimulus.posts)])
    else:
        text = source_text(group) or ""
    return " ".join(re.findall(r"[a-z0-9]+", text.casefold()))


def _shingles(signature: str, size: int = 3) -> set[str]:
    words = signature.split()
    if len(words) < size:
        return {signature} if signature else set()
    return {" ".join(words[i:i + size]) for i in range(len(words) - size + 1)}


def similarity(a: str, b: str) -> float:
    """Jaccard overlap of word trigrams: 1.0 for identical stimuli, near 0 for unrelated ones."""
    sa, sb = _shingles(a), _shingles(b)
    return len(sa & sb) / len(sa | sb) if sa and sb else 0.0


NEAR_DUPLICATE = 0.35


def review_errors(group: Any) -> list[str]:
    errors = [f"review by {r.reviewer} refers to future revision {r.revision}"
              for r in group.reviews if r.revision > group.revision]
    if group.review_state == "reviewed" and not any(
        r.decision == "approved" and r.revision == group.revision and r.attempted_before_key for r in group.reviews
    ):
        errors.append("reviewed groups need a current approval that confirms the reviewer attempted the questions before seeing the key")
    return errors


def _seeded(key: str) -> random.Random:
    return random.Random(int(hashlib.sha256(key.encode("utf-8")).hexdigest()[:12], 16))


# --------------------------------------------------------------------------- validation
def check_group(group: Any) -> list[str]:
    """Editorial checks beyond the schema. Returns human-readable problems."""
    errors: list[str] = review_errors(group)
    ids = item_ids(group)
    reviewed = group.review_state == "reviewed"
    vocabulary = load_profile()["tasks"][group.task].get("subskills")
    if vocabulary is not None:
        unknown = sorted(group_skills(group) - set(vocabulary))
        if unknown:
            errors.append(f"unknown subskill(s) for {group.task}: {', '.join(unknown)}")
    if len(ids) != len(set(ids)):
        errors.append("item ids must be unique")

    if isinstance(group, CompleteWordsGroup):
        raw = group.stimulus.text
        matches = list(BLANK_RE.finditer(raw))
        remaining = BLANK_RE.sub("", raw)
        if "[" in remaining or "]" in remaining:
            errors.append("malformed cloze brackets")
        for number, match in enumerate(matches, start=1):
            suffixes = [value.strip() for value in match.group(2).split("|")]
            if not match.group(1) or any(not CLOZE_SUFFIX_RE.fullmatch(value) for value in suffixes):
                errors.append(f"blank {number}: use a visible word prefix and nonempty letter suffixes")
        _, blanks = parse_cloze(group.stimulus.text)
        if not 5 <= len(blanks) <= 12:
            errors.append(f"expected 5-12 blanks, found {len(blanks)}")
        first_sentence = re.split(r"(?<=[.!?])\s", group.stimulus.text, maxsplit=1)[0]
        if "[" in first_sentence:
            errors.append("the first sentence must be left intact")
        if group.explanations and len(group.explanations) != len(blanks):
            errors.append("explanations must match the number of blanks")
        if reviewed and (len(group.explanations) != len(blanks) or any(not e.strip() for e in group.explanations)):
            errors.append("reviewed cloze groups need an explanation for each blank")

    if isinstance(group, (ReadingGroup, ListeningGroup)):
        haystack = _norm(source_text(group) or "")
        if not group.items:
            errors.append("at least one choice item is required")
        for item in group.items:
            option_ids = [o.id for o in item.options]
            option_texts = [_norm(o.text) for o in item.options]
            if len(option_ids) != len(set(option_ids)) or len(option_ids) < 3:
                errors.append(f"{item.id}: needs at least 3 unique options")
            if "" in option_texts or len(option_texts) != len(set(option_texts)):
                errors.append(f"{item.id}: option texts must be nonempty and distinct")
            if not item.prompt.strip() or not item.explanation.strip():
                errors.append(f"{item.id}: prompt and explanation are required")
            if item.answer not in option_ids:
                errors.append(f"{item.id}: answer '{item.answer}' is not an option")
            for key in item.option_notes:
                if key not in option_ids:
                    errors.append(f"{item.id}: note for unknown option '{key}'")
            if reviewed and any(
                not item.option_notes.get(key, "").strip() for key in option_ids if key != item.answer
            ):
                errors.append(f"{item.id}: reviewed choice items need a note for every distractor")
            if not item.evidence:
                errors.append(f"{item.id}: evidence is required")
            for quote in item.evidence:
                if not _norm(quote) or _norm(quote) not in haystack:
                    errors.append(f"{item.id}: evidence not found in stimulus: {quote[:60]!r}")

    if isinstance(group, BuildSentenceGroup):
        if not group.items:
            errors.append("at least one sentence item is required")
        for item in group.items:
            chunk_ids = [c.id for c in item.chunks]
            if not 3 <= len(chunk_ids) <= 8:
                errors.append(f"{item.id}: use 3-8 chunks")
            if len(chunk_ids) != len(set(chunk_ids)) or any(not c.text.strip() for c in item.chunks):
                errors.append(f"{item.id}: chunks need unique IDs and nonempty text")
            if not item.answers:
                errors.append(f"{item.id}: at least one accepted order is required")
            for answer in item.answers:
                if sorted(answer) != sorted(chunk_ids):
                    errors.append(f"{item.id}: accepted order must use every chunk exactly once")

    if isinstance(group, EmailGroup) and not 2 <= len(group.stimulus.requirements) <= 4:
        errors.append("email needs 2-4 requirements")
    if isinstance(group, DiscussionGroup) and len(group.stimulus.posts) < 2:
        errors.append("discussion needs at least two student posts")
    if isinstance(group, (EmailGroup, DiscussionGroup)):
        if len({s.level for s in group.samples}) < 2:
            errors.append("provide samples at two or more levels")

    if isinstance(group, RepeatGroup):
        if not 4 <= len(group.items) <= 7:
            errors.append("listen and repeat needs 4-7 sentences")
        for item in group.items:
            if not 8 <= item.seconds <= 12:
                errors.append(f"{item.id}: response window must be 8-12 seconds")
    if isinstance(group, InterviewGroup):
        if not 2 <= len(group.items) <= 4:
            errors.append("interview needs 2-4 questions")
        for item in group.items:
            if item.seconds != 45:
                errors.append(f"{item.id}: interview responses are 45 seconds")
        item_set = set(ids)
        for sample in group.samples:
            if sample.item_id not in item_set:
                errors.append(f"sample refers to unknown question '{sample.item_id}'")
    return errors


# --------------------------------------------------------------------------- loading
@dataclass
class PackLoad:
    pack_id: str
    path: Path
    manifest: dict[str, Any]
    groups: list[Any] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)
    checksum: str = ""


def load_pack(manifest_path: Path) -> PackLoad:
    pack_dir = manifest_path.parent
    pack = PackLoad(pack_id=pack_dir.name, path=pack_dir, manifest={})
    if pack.pack_id == LOCAL_DRAFT_PACK:
        pack.errors.append("pack id is reserved for locally generated questions")
        return pack
    digest = hashlib.sha256()
    try:
        raw = manifest_path.read_bytes()
        digest.update(raw)
        manifest = json.loads(raw.decode("utf-8"))
        if not isinstance(manifest, dict):
            raise ValueError("expected an object")
        pack.manifest = manifest
    except Exception as exc:  # noqa: BLE001
        pack.errors.append(f"manifest.json: {exc}")
        return pack
    if pack.manifest.get("id") != pack_dir.name:
        pack.errors.append("manifest id must match the folder name")
    files = pack.manifest.get("files")
    if not isinstance(files, list) or not files or any(not isinstance(rel, str) or not rel for rel in files):
        pack.errors.append("manifest files must be a nonempty list of paths")
        return pack
    for rel in files:
        try:
            file_path = (pack_dir / rel).resolve()
            if pack_dir.resolve() not in file_path.parents:
                pack.errors.append(f"{rel}: path escapes the pack folder")
                continue
            raw = file_path.read_bytes()
            digest.update(raw)
            entries = json.loads(raw.decode("utf-8"))
            if not isinstance(entries, list):
                raise ValueError("expected a list of groups")
        except Exception as exc:  # noqa: BLE001
            pack.errors.append(f"{rel}: {exc}")
            continue
        for index, entry in enumerate(entries):
            try:
                group = GroupAdapter.validate_python(entry)
            except ValidationError as exc:
                first = exc.errors()[0]
                where = ".".join(str(p) for p in first.get("loc", ()))
                pack.errors.append(f"{rel}[{index}]: {where}: {first.get('msg')}")
                continue
            pack.errors.extend(f"{group.id}: {msg}" for msg in check_group(group))
            pack.groups.append(group)
    if not pack.groups and not pack.errors:
        pack.errors.append("pack needs at least one group")
    seen: set[str] = set()
    for group in pack.groups:
        if group.id in seen:
            pack.errors.append(f"duplicate group id {group.id}")
        seen.add(group.id)
    pack.checksum = digest.hexdigest()
    return pack


def load_all_packs() -> list[PackLoad]:
    return [load_pack(p) for p in sorted((config.CONTENT_DIR / "packs").glob("*/manifest.json"))]


def load_forms() -> list[dict[str, Any]]:
    folder = config.CONTENT_DIR / "benchmarks"
    return [json.loads(p.read_text(encoding="utf-8")) for p in sorted(folder.glob("*.json"))]


def get_form(form_id: str) -> dict[str, Any] | None:
    return next((f for f in load_forms() if f.get("id") == form_id), None)


def form_group_ids(form: dict[str, Any]) -> set[str]:
    ids: set[str] = set()
    for part in form.get("parts", []):
        ids.update(part.get("groups", []))
        for branch in (part.get("candidates") or {}).values():
            ids.update(branch)
    return ids


def form_is_reviewed(conn: sqlite3.Connection, form: dict[str, Any]) -> bool:
    ids = form_group_ids(form)
    if not ids:
        return False
    reviewed = conn.execute(
        "SELECT id FROM task_group WHERE active=1 AND review_state='reviewed'"
    )
    return ids.issubset(row["id"] for row in reviewed)


def mock_layout_errors(form: dict[str, Any]) -> list[str]:
    """Reject incomplete layouts before describing a manifest as a full mock."""
    errors: list[str] = []
    parts = form.get("parts", [])
    sections = [(section, list(block)) for section, block in groupby(parts, key=lambda part: part.get("section"))]
    section_order = [section for section, _ in sections]
    if section_order != load_profile()["section_order"]:
        errors.append("mock must include all four sections in exam order")
    used: set[str] = set()
    for section, block in sections:
        modules = [part.get("module") for part in block]
        if section in ("reading", "listening"):
            if modules != ["routing", "stage2"]:
                errors.append(f"{section} needs one routing module and one adaptive second module")
        elif any(module != "linear" for module in modules):
            errors.append(f"{section} needs linear parts")
    for part in parts:
        candidates = part.get("candidates") or {}
        groups = part.get("groups") or []
        if part.get("module") == "stage2":
            if groups or set(candidates) != {"lower", "upper"} or not all(candidates.values()):
                errors.append("adaptive second module needs nonempty lower and upper branches")
            groups = [gid for branch in candidates.values() for gid in branch]
        elif not groups or candidates:
            errors.append("each routing or linear part needs groups and no branch candidates")
        for gid in groups:
            if gid in used:
                errors.append(f"mock reuses group {gid}")
            used.add(gid)
    return errors


def mock_content_errors(form: dict[str, Any], groups: dict[str, tuple[Any, str]]) -> list[str]:
    """Check both adaptive paths and the fixed productive tasks for a full simulator form."""
    errors = mock_layout_errors(form)
    if errors or not form_group_ids(form).issubset(groups):
        return errors or ["mock references unavailable groups"]
    profile = load_profile()

    def task_counts(ids: list[str]) -> dict[str, int]:
        counts: dict[str, int] = {}
        for gid in ids:
            group, _ = groups[gid]
            counts[group.task] = counts.get(group.task, 0) + len(item_ids(group))
        return counts

    def coverage(section: str, counts: dict[str, int], label: str) -> None:
        expected = {task for task, value in profile["tasks"].items() if value["section"] == section}
        if set(counts) != expected:
            errors.append(f"{label} needs all {section} task types")

    for section, block in groupby(form["parts"], key=lambda part: part["section"]):
        parts = list(block)
        if section in ("reading", "listening"):
            for branch, candidates in parts[1]["candidates"].items():
                counts = task_counts(parts[0]["groups"] + candidates)
                label = f"{section} {branch}"
                coverage(section, counts, label)
                if not 35 <= sum(counts.values()) <= profile["sections"][section]["max_items"]:
                    errors.append(f"{label} needs at least 35 interactions within the profile maximum")
        else:
            counts = task_counts([gid for part in parts for gid in part["groups"]])
            expected = ({"build_sentence": 10, "email": 1, "academic_discussion": 1} if section == "writing"
                        else {"listen_repeat": 7, "interview": 4})
            if counts != expected:
                errors.append(f"{section} task counts must be {expected}")
    for gid in sorted(form_group_ids(form)):
        group, pack_id = groups[gid]
        names = []
        if isinstance(group, ListeningGroup):
            names.append(gid)
        elif isinstance(group, (RepeatGroup, InterviewGroup)):
            names.extend(f"{gid}__{item.id}" for item in group.items)
        if any(audio_ref(pack_id, name, group) is None for name in names):
            errors.append(f"mock group {gid} needs local audio for every prompt")
    return errors


def live_mock_errors(conn: sqlite3.Connection, form: dict[str, Any], *, reviewed_only: bool = True) -> list[str]:
    ids = form_group_ids(form)
    groups = {
        row["id"]: get_group(conn, row["id"], row["revision"])
        for row in conn.execute("SELECT id, revision, review_state FROM task_group WHERE active=1")
        if row["id"] in ids and (not reviewed_only or row["review_state"] == "reviewed")
    }
    return mock_content_errors(form, groups)


def validate_everything() -> list[str]:
    """Full offline check used by scripts/validate_content.py and the test suite."""
    errors: list[str] = []
    owner: dict[str, str] = {}
    tasks: dict[str, str] = {}
    groups: dict[str, tuple[Any, str]] = {}
    for pack in load_all_packs():
        errors.extend(f"[{pack.pack_id}] {e}" for e in pack.errors)
        for group in pack.groups:
            if group.id in owner and owner[group.id] != pack.pack_id:
                errors.append(f"group {group.id} appears in {owner[group.id]} and {pack.pack_id}")
            owner[group.id] = pack.pack_id
            tasks[group.id] = group.task
            groups[group.id] = (group, pack.pack_id)
    reserved_by: dict[str, str] = {}
    for form in load_forms():
        fid = form.get("id", "?")
        if form.get("kind", "mock") == "mock":
            errors.extend(f"[form {fid}] {error}" for error in mock_content_errors(form, groups))
        for part in form.get("parts", []):
            module = part.get("module")
            if module == "stage2":
                if set((part.get("candidates") or {}).keys()) != {"lower", "upper"}:
                    errors.append(f"[form {fid}] stage2 parts need lower and upper candidates")
            elif not part.get("groups"):
                errors.append(f"[form {fid}] part '{part.get('label')}' has no groups")
            for gid in list(part.get("groups", [])) + [g for b in (part.get("candidates") or {}).values() for g in b]:
                if gid not in owner:
                    errors.append(f"[form {fid}] unknown group {gid}")
                elif TASK_SECTION[tasks[gid]] != part.get("section"):
                    errors.append(f"[form {fid}] {gid} is not a {part.get('section')} task")
        for gid in form_group_ids(form):
            if gid in reserved_by and reserved_by[gid] != fid:
                errors.append(f"group {gid} is reserved by both {reserved_by[gid]} and {fid}")
            reserved_by[gid] = fid
    errors.extend(family_errors(groups, reserved_by))
    task_skills: dict[str, set[str]] = {}
    for gid, (group, _) in groups.items():
        if gid not in reserved_by:
            task_skills.setdefault(group.task, set()).update(group_skills(group))
    errors.extend(study.validate(task_skills))
    # Editorial review is a release gate, not a structural error: see inventory.gate_errors().
    return errors


def family_errors(groups: dict[str, tuple[Any, str]], reserved_by: dict[str, str]) -> list[str]:
    """Benchmark groups may not share a stimulus family or near-duplicate text with other owners.

    The owner of a group is the form that reserves it, or "practice". Practice groups may share
    families with each other. Editorial review still owns the final call on topic overlap.
    """
    errors: list[str] = []
    owners: dict[str, set[str]] = {}
    for gid, (group, _) in groups.items():
        owners.setdefault(group.family or gid, set()).add(reserved_by.get(gid, "practice"))
    for family, found in sorted(owners.items()):
        if len(found) > 1 and found - {"practice"}:
            errors.append(f"stimulus family {family} is shared by {', '.join(sorted(found))}")
    shingles = {gid: _shingles(stimulus_signature(group)) for gid, (group, _) in groups.items()}
    ids = sorted(groups)
    for i, gid in enumerate(ids):
        for other in ids[i + 1:]:
            mine, theirs = reserved_by.get(gid, "practice"), reserved_by.get(other, "practice")
            if mine == theirs or groups[gid][0].task != groups[other][0].task:
                continue
            a, b = shingles[gid], shingles[other]
            if a and b and len(a & b) / len(a | b) >= NEAR_DUPLICATE:
                errors.append(f"{gid} ({mine}) is a near-duplicate of {other} ({theirs})")
    return errors


def sync_content(conn: sqlite3.Connection) -> dict[str, Any]:
    """Import valid packs atomically. A pack with errors keeps its previous version active."""
    forms = load_forms()
    reserved: set[str] = set()
    for form in forms:
        reserved |= form_group_ids(form)
    imported, skipped = [], []
    now = db.iso(db.utcnow())
    with db.tx(conn):
        packs = {pack.pack_id: pack for pack in load_all_packs()}
        draft_jobs = conn.execute("SELECT id, status FROM draft_job WHERE status IN ('running', 'ready') ORDER BY id")
        ready_drafts = set()
        for job in draft_jobs:
            pack_id = job["id"]
            if job["status"] == "ready":
                # Imported drafts live in the database and survive restoring a data backup.
                ready_drafts.add(pack_id)
            manifest = config.DATA_DIR / "draft-packs" / pack_id / "manifest.json"
            if pack_id not in packs and manifest.is_file():
                packs[pack_id] = load_pack(manifest)
        present_packs = packs.keys() | ready_drafts
        stored_packs = conn.execute("SELECT id FROM content_pack").fetchall()
        for row in stored_packs:
            if row["id"] not in present_packs:
                conn.execute("UPDATE task_group SET active = 0 WHERE pack_id = ?", (row["id"],))
        for pack in packs.values():
            revised_groups = []
            if not pack.errors:
                for group in pack.groups:
                    current = group.model_dump(mode="json")
                    data = json.dumps(current, ensure_ascii=False, sort_keys=True)
                    data_hash = hashlib.sha256(data.encode("utf-8")).hexdigest()
                    rows = conn.execute(
                        "SELECT revision, pack_id, data_hash, data FROM task_group WHERE id=?", (group.id,)
                    ).fetchall()
                    if any(row["pack_id"] != pack.pack_id for row in rows):
                        pack.errors.append(f"{group.id}: group id belongs to another pack")
                    else:
                        previous = next((row for row in rows if row["revision"] == group.revision), None)
                        if previous and previous["data_hash"] != data_hash:
                            # Older databases omit fields added with defaults. Compare their
                            # meaning under the current schema before treating a change as an edit.
                            try:
                                unchanged = GroupAdapter.validate_json(previous["data"]).model_dump(mode="json") == current
                            except ValidationError:
                                unchanged = False
                            if not unchanged:
                                pack.errors.append(f"{group.id}: content changed without a revision bump")
                    revised_groups.append((group, data, data_hash))
            if pack.errors:
                skipped.append({"id": pack.pack_id, "errors": pack.errors[:25]})
                log.warning("Pack %s skipped: %d problem(s)", pack.pack_id, len(pack.errors))
                continue
            conn.execute("UPDATE task_group SET active = 0 WHERE pack_id = ?", (pack.pack_id,))
            m = pack.manifest
            conn.execute(
                """INSERT INTO content_pack(id, version, title, profile, checksum, imported_at, manifest)
                   VALUES (?,?,?,?,?,?,?)
                   ON CONFLICT(id) DO UPDATE SET version=excluded.version, title=excluded.title,
                     profile=excluded.profile, checksum=excluded.checksum,
                     imported_at=excluded.imported_at, manifest=excluded.manifest""",
                (pack.pack_id, m.get("version", "0"), m.get("title", pack.pack_id),
                 m.get("profile", config.PROFILE_ID), pack.checksum, now, json.dumps(m)),
            )
            for group, data, data_hash in revised_groups:
                conn.execute(
                    """INSERT INTO task_group(id, revision, pack_id, task, section, level, topic, reserved,
                         active, review_state, data, data_hash)
                       VALUES (?,?,?,?,?,?,?,?,1,?,?,?)
                       ON CONFLICT(id, revision) DO UPDATE SET reserved=excluded.reserved, active=1,
                         data=excluded.data, data_hash=excluded.data_hash""",
                    (group.id, group.revision, pack.pack_id, group.task, TASK_SECTION[group.task],
                     group.level, group.topic, int(group.id in reserved), group.review_state, data, data_hash),
                )
            imported.append(pack.pack_id)
    _group_cache.clear()
    total = conn.execute("SELECT COUNT(*) FROM task_group WHERE active=1").fetchone()[0]
    return {"imported": imported, "skipped": skipped, "active_groups": total}


_group_cache: dict[tuple[str, int], tuple[Any, str]] = {}


def get_group(conn: sqlite3.Connection, group_id: str, revision: int) -> tuple[Any, str]:
    key = (group_id, int(revision))
    if key not in _group_cache:
        row = conn.execute(
            "SELECT data, pack_id FROM task_group WHERE id=? AND revision=?", key
        ).fetchone()
        if row is None:
            raise KeyError(f"group {group_id} rev {revision} not found")
        _group_cache[key] = (GroupAdapter.validate_json(row["data"]), row["pack_id"])
    return _group_cache[key]


@lru_cache(maxsize=16)
def load_rubric(rubric_id: str) -> dict[str, Any]:
    path = config.CONTENT_DIR / "rubrics" / f"{rubric_id}.json"
    return json.loads(path.read_text(encoding="utf-8"))


# --------------------------------------------------------------------------- audio
AUDIO_ENGINE = "windows-sapi-1"
AUDIO_GAPS = {"conversation": 500, "announcement": 600, "academic_talk": 700, "choose_response": 0}


def audio_clips(group: Any):
    if isinstance(group, ListeningGroup):
        yield group.id, [(line.voice, line.text) for line in group.stimulus.lines], AUDIO_GAPS[group.task]
    elif isinstance(group, (RepeatGroup, InterviewGroup)):
        for item in group.items:
            yield f"{group.id}__{item.id}", [(group.stimulus.voice, item.text)], 0


def clip_source_hash(lines: list[tuple[str, str]], gap: int) -> str:
    return hashlib.sha256(json.dumps([AUDIO_ENGINE, lines, gap]).encode()).hexdigest()


def revision_audio_name(group: Any, name: str) -> str:
    return f"{name}--r{group.revision}"


def _audio_dir(pack_id: str) -> Path:
    return config.CONTENT_DIR / "packs" / pack_id / "audio"


def _timing(pack_id: str, name: str) -> dict[str, Any] | None:
    path = _audio_dir(pack_id) / f"{name}.timing.json"
    if not path.exists():
        return None
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def available_audio_name(pack_id: str, name: str, group: Any) -> str | None:
    folder = _audio_dir(pack_id)
    versioned = revision_audio_name(group, name)
    source_hash = next((clip_source_hash(lines, gap) for clip, lines, gap in audio_clips(group) if clip == name), None)
    for candidate in (versioned, name):
        if not (folder / f"{candidate}.wav").is_file():
            continue
        recorded_hash = (_timing(pack_id, candidate) or {}).get("source_hash")
        if recorded_hash is None:
            if candidate == versioned or group.revision == 1:
                return candidate
        elif recorded_hash == source_hash:
            return candidate
    return None


def audio_ref(pack_id: str, name: str, group: Any) -> dict[str, Any] | None:
    name = available_audio_name(pack_id, name, group)
    if name is None:
        return None
    ref: dict[str, Any] = {"url": f"/api/media/{pack_id}/{name}.wav"}
    timing = _timing(pack_id, name)
    if timing:
        ref["duration_ms"] = timing.get("duration_ms")
    return ref


def audio_seconds(group: Any, pack_id: str) -> float:
    audio = audio_ref(pack_id, group.id, group)
    if audio and audio.get("duration_ms"):
        return audio["duration_ms"] / 1000
    words = sum(word_count(line.text) for line in group.stimulus.lines)
    return words / 2.5 + 0.6 * len(group.stimulus.lines)


def group_seconds(group: Any, pack_id: str) -> int:
    """Simulator time allowance for one group, from the exam profile."""
    timing = load_profile()["tasks"][group.task]["timing"]
    seconds = float(timing.get("per_group", 0)) + float(timing.get("per_item", 0)) * len(item_ids(group))
    if isinstance(group, ListeningGroup):
        seconds += audio_seconds(group, pack_id)
    if isinstance(group, (RepeatGroup, InterviewGroup)):
        seconds += sum(item.seconds + float(timing.get("overhead_per_item", 10)) for item in group.items)
    return int(math.ceil(seconds))


# --------------------------------------------------------------------------- views
def _base(group: Any) -> dict[str, Any]:
    return {
        "id": group.id,
        "revision": group.revision,
        "task": group.task,
        "section": TASK_SECTION[group.task],
        "title": group.title,
        "topic": group.topic,
        "level": group.level,
        "subskills": group.subskills,
        "review_state": group.review_state,
        "origin": group.provenance.origin,
    }


def _public_choice(item: ChoiceItem) -> dict[str, Any]:
    return {
        "id": item.id,
        "kind": "choice",
        "prompt": item.prompt,
        "options": [o.model_dump() for o in item.options],
    }


def _shuffled_chunks(group_id: str, item: SentenceItem) -> list[dict[str, str]]:
    chunks = list(item.chunks)
    rng = _seeded(f"{group_id}:{item.id}")
    for _ in range(12):
        rng.shuffle(chunks)
        if [c.id for c in chunks] not in item.answers:
            break
    return [c.model_dump() for c in chunks]


def public_view(group: Any, pack_id: str) -> dict[str, Any]:
    view = _base(group)
    if isinstance(group, CompleteWordsGroup):
        segments, _ = parse_cloze(group.stimulus.text)
        view["stimulus"] = {"segments": segments}
        view["items"] = [{"id": s["id"], "kind": "blank"} for s in segments if s["type"] == "blank"]
    elif isinstance(group, ReadingGroup):
        view["stimulus"] = group.stimulus.model_dump()
        view["items"] = [_public_choice(i) for i in group.items]
    elif isinstance(group, ListeningGroup):
        audio = audio_ref(pack_id, group.id, group)
        speakers: list[dict[str, str]] = []
        for line in group.stimulus.lines:
            if line.speaker not in [s["name"] for s in speakers]:
                speakers.append({"name": line.speaker, "voice": line.voice})
        view["stimulus"] = {
            "setting": group.stimulus.setting,
            "speakers": speakers,
            "audio": audio,
            # Fallback for development when audio has not been generated yet.
            "tts": None if audio else [l.model_dump() for l in group.stimulus.lines],
        }
        view["items"] = [_public_choice(i) for i in group.items]
    elif isinstance(group, BuildSentenceGroup):
        view["stimulus"] = group.stimulus.model_dump()
        view["items"] = [
            {"id": i.id, "kind": "order", "chunks": _shuffled_chunks(group.id, i), "end": i.end}
            for i in group.items
        ]
    elif isinstance(group, (EmailGroup, DiscussionGroup)):
        view["stimulus"] = group.stimulus.model_dump()
        view["items"] = [{"id": "response", "kind": "essay"}]
    elif isinstance(group, (RepeatGroup, InterviewGroup)):
        view["stimulus"] = group.stimulus.model_dump()
        items = []
        for item in group.items:
            audio = audio_ref(pack_id, f"{group.id}__{item.id}", group)
            entry: dict[str, Any] = {
                "id": item.id,
                "kind": "speech",
                "seconds": item.seconds,
                "audio": audio,
                "tts": None if audio else item.text,
            }
            if isinstance(group, InterviewGroup):
                entry["text"] = item.text  # a question, not an answer
                entry["tip"] = item.tip
            items.append(entry)
        view["items"] = items
    return view


def review_view(group: Any, pack_id: str) -> dict[str, Any]:
    view = group.model_dump(mode="json")
    view["section"] = TASK_SECTION[group.task]
    view["pack_id"] = pack_id
    view["item_ids"] = item_ids(group)
    if isinstance(group, CompleteWordsGroup):
        segments, blanks = parse_cloze(group.stimulus.text)
        view["segments"] = segments
        view["blanks"] = blanks
    if isinstance(group, BuildSentenceGroup):
        for item, public in zip(view["items"], group.items):
            item["display_chunks"] = _shuffled_chunks(group.id, public)
    if isinstance(group, ListeningGroup):
        view["audio"] = audio_ref(pack_id, group.id, group)
        name = available_audio_name(pack_id, group.id, group)
        timing = _timing(pack_id, name) if name is not None else None
        view["timing"] = timing.get("segments") if timing else None
    if isinstance(group, (RepeatGroup, InterviewGroup)):
        view["item_audio"] = {i.id: audio_ref(pack_id, f"{group.id}__{i.id}", group) for i in group.items}
    if group.task in RUBRIC_FOR:
        view["rubric"] = load_rubric(RUBRIC_FOR[group.task])
    return view
