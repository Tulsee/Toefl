"""Content inventory, benchmark capacity and release gates.

Used by scripts/validate_content.py. Everything here reads content files only, never learner data.
"""

from __future__ import annotations

from collections import Counter, defaultdict
from itertools import groupby
from typing import Any

from . import config, content
from .profile import load_profile

Bank = dict[str, tuple[Any, str]]


def load_bank() -> tuple[Bank, dict[str, str], list[dict[str, Any]]]:
    """All valid groups by id, the form that reserves each benchmark group, and the forms."""
    groups: Bank = {}
    for pack in content.load_all_packs():
        for group in pack.groups:
            groups[group.id] = (group, pack.pack_id)
    forms = content.load_forms()
    reserved_by = {gid: form["id"] for form in forms for gid in content.form_group_ids(form)}
    return groups, reserved_by, forms


def approved(group: Any) -> bool:
    return group.review_state == "reviewed" and not content.review_errors(group)


def interactions(group: Any) -> int:
    return len(content.item_ids(group))


def inventory_rows(groups: Bank, reserved_by: dict[str, str]) -> list[dict[str, Any]]:
    rows = []
    for gid, (group, pack_id) in groups.items():
        rows.append({
            "pack": pack_id, "id": gid, "task": group.task, "section": content.TASK_SECTION[group.task],
            "level": group.level, "family": group.family or gid, "review_state": group.review_state,
            "revision": group.revision, "interactions": interactions(group),
            "subskills": sorted(content.group_skills(group)), "owner": reserved_by.get(gid, "practice"),
            "origin": group.provenance.origin,
        })
    order = list(content.TASK_SECTION)
    return sorted(rows, key=lambda r: (r["pack"], order.index(r["task"]), r["id"]))


def _counts(ids: list[str], groups: Bank) -> dict[str, int]:
    counts: Counter[str] = Counter()
    for gid in ids:
        if gid in groups:
            counts[groups[gid][0].task] += interactions(groups[gid][0])
    return dict(counts)


def form_capacity(form: dict[str, Any], groups: Bank) -> list[dict[str, Any]]:
    """Interactions per task on every route through a form: routing + each branch, and fixed sections."""
    paths = []
    for section, block in groupby(form.get("parts", []), key=lambda part: part.get("section")):
        parts = list(block)
        stage2 = next((p for p in parts if p.get("module") == "stage2"), None)
        fixed = [gid for p in parts if p.get("module") != "stage2" for gid in p.get("groups", [])]
        branches = (stage2.get("candidates") or {}) if stage2 else {"fixed": []}
        for branch, extra in branches.items():
            ids = fixed + list(extra)
            counts = _counts(ids, groups)
            limits = [p.get("time_limit_s") for p in parts]
            seconds = sum(t[branch] if isinstance(t, dict) else (t or 0) for t in limits)
            paths.append({
                "section": section, "branch": branch, "groups": len(ids), "tasks": counts,
                "interactions": sum(counts.values()), "seconds": seconds,
                "reviewed": sum(1 for gid in ids if gid in groups and approved(groups[gid][0])),
                "missing": [gid for gid in ids if gid not in groups],
            })
    return paths


def practice_pool(groups: Bank, reserved_by: dict[str, str]) -> dict[str, dict[str, int]]:
    pool: dict[str, dict[str, int]] = {
        task: {"groups": 0, "interactions": 0, "reviewed": 0} for task in content.TASK_SECTION
    }
    for gid, (group, _) in groups.items():
        if gid in reserved_by:
            continue
        entry = pool[group.task]
        entry["groups"] += 1
        entry["interactions"] += interactions(group)
        entry["reviewed"] += approved(group)
    return pool


def subskill_coverage(groups: Bank, reserved_by: dict[str, str]) -> dict[str, dict[str, dict[str, Any]]]:
    """For every subskill in the profile: practice groups that train it and whether the lesson covers it."""
    profile = load_profile()
    practice: dict[str, Counter[str]] = defaultdict(Counter)
    for gid, (group, _) in groups.items():
        if gid not in reserved_by:
            for skill in content.group_skills(group):
                practice[group.task][skill] += 1
    coverage: dict[str, dict[str, dict[str, Any]]] = {}
    for task, info in profile["tasks"].items():
        lesson = config.CONTENT_DIR / "lessons" / f"{task}.md"
        text = lesson.read_text(encoding="utf-8").casefold() if lesson.exists() else ""
        coverage[task] = {
            slug: {
                "label": label,
                "practice_groups": practice[task][slug],
                # Heuristic: the lesson names the subskill (label or its key words).
                "lesson": bool(text) and (label.casefold() in text
                                          or all(word in text for word in label.casefold().split()
                                                 if len(word) > 3)),
            }
            for slug, label in info.get("subskills", {}).items()
        }
    return coverage


def gate_errors(target: str, groups: Bank, reserved_by: dict[str, str], forms: list[dict[str, Any]]) -> list[str]:
    """Release gates on top of structural validation. 'starter' has none."""
    if target == "starter":
        return []
    errors: list[str] = []
    mocks = [form for form in forms if form.get("kind", "mock") == "mock"]
    ready = []
    for form in mocks:
        ids = sorted(content.form_group_ids(form))
        waiting = [gid for gid in ids if gid not in groups or not approved(groups[gid][0])]
        if waiting:
            errors.append(f"mock {form['id']}: {len(waiting)} of {len(ids)} groups await an approved review")
        else:
            ready.append(form["id"])
    required = 3 if target == "pilot" else 12
    if len(ready) < required:
        errors.append(f"{target} target needs {required} reviewed full mocks (ready: {len(ready)} of {len(mocks)})")
    pool = practice_pool(groups, reserved_by)
    thin = [task for task, entry in pool.items() if entry["reviewed"] == 0]
    if thin:
        errors.append(f"reviewed practice is missing for: {', '.join(thin)}")
    if target == "public":
        reviewed = [g for g, _ in groups.values() if approved(g)]
        if len(reviewed) < 1024:
            errors.append(f"public target needs 1,024 reviewed groups (found {len(reviewed)})")
        reviewed_items = sum(interactions(g) for g in reviewed)
        if reviewed_items < 2200:
            errors.append(f"public target needs 2,200 reviewed interactions (found {reviewed_items})")
    return errors
