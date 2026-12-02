"""Validate every content pack and test form. Exit code 1 if anything is wrong.

Usage:  uv run --project services/local_api python scripts/validate_content.py
"""

from __future__ import annotations

import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "services" / "local_api"))

from app import content  # noqa: E402


def main() -> int:
    errors = content.validate_everything()
    packs = content.load_all_packs()
    by_task: Counter[str] = Counter()
    by_review: Counter[str] = Counter()
    items = 0
    missing_distractor_notes = 0
    for pack in packs:
        for group in pack.groups:
            by_task[group.task] += 1
            by_review[group.review_state] += 1
            items += len(content.item_ids(group))
            if isinstance(group, (content.ReadingGroup, content.ListeningGroup)):
                missing_distractor_notes += sum(
                    not item.option_notes.get(option.id, "").strip()
                    for item in group.items
                    for option in item.options
                    if option.id != item.answer
                )
    reserved = set()
    forms = content.load_forms()
    for form in forms:
        reserved |= content.form_group_ids(form)

    print(f"Packs: {len(packs)}   Groups: {sum(by_task.values())}   Scored interactions: {items}   Reserved: {len(reserved)}")
    for task in content.TASK_SECTION:
        print(f"  {task:<22}{by_task.get(task, 0):>4}")
    print(f"Reviewed groups: {by_review['reviewed']} of {sum(by_review.values())}")
    print(f"Full mock manifests: {sum(form.get('kind', 'mock') == 'mock' for form in forms)}")
    print(f"Distractors missing explanations: {missing_distractor_notes}")
    if errors:
        print(f"\n{len(errors)} problem(s):")
        for err in errors:
            print(f"  - {err}")
        return 1
    print("\nContent passed structural validation. Editorial review is tracked separately.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
