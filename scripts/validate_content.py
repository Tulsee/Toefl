"""Validate every content pack and test form. Exit code 1 if anything is wrong.

Usage:
  uv run --project services/local_api python scripts/validate_content.py                 # structure
  uv run --project services/local_api python scripts/validate_content.py --report        # + inventory and capacity
  uv run --project services/local_api python scripts/validate_content.py --target pilot  # + pilot release gate
  uv run --project services/local_api python scripts/validate_content.py --csv data/inventory.csv
"""

from __future__ import annotations

import argparse
import csv
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "services" / "local_api"))

from app import content, inventory  # noqa: E402


def print_report(groups, reserved_by, forms) -> None:
    print("\nBenchmark capacity (interactions per route)")
    for form in forms:
        kind = form.get("kind", "mock")
        print(f"  {form['id']} ({kind})")
        for path in inventory.form_capacity(form, groups):
            tasks = ", ".join(f"{task} {n}" for task, n in path["tasks"].items())
            missing = f"  MISSING {path['missing']}" if path["missing"] else ""
            print(f"    {path['section']:<10}{path['branch']:<7}{path['interactions']:>4} items "
                  f"{path['seconds'] // 60:>3} min  reviewed {path['reviewed']}/{path['groups']}  [{tasks}]{missing}")

    print("\nPractice pool after reserving benchmark groups")
    print(f"  {'task':<22}{'groups':>7}{'items':>7}{'reviewed':>10}")
    for task, entry in inventory.practice_pool(groups, reserved_by).items():
        print(f"  {task:<22}{entry['groups']:>7}{entry['interactions']:>7}{entry['reviewed']:>10}")

    print("\nSubskill coverage (practice groups / lesson mentions it)")
    gaps = []
    for task, skills in inventory.subskill_coverage(groups, reserved_by).items():
        cells = []
        for slug, info in skills.items():
            mark = "" if info["lesson"] else " no-lesson"
            cells.append(f"{slug} {info['practice_groups']}{mark}")
            if not info["practice_groups"] or not info["lesson"]:
                gaps.append(f"{task}.{slug}")
        print(f"  {task:<22}{'; '.join(cells)}")
    if gaps:
        print(f"  Gaps ({len(gaps)}): {', '.join(gaps)}")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--target", choices=["starter", "pilot", "public"], default="starter",
                        help="Starter validates structure. Pilot and public also enforce reviewed inventory.")
    parser.add_argument("--report", action="store_true", help="Print benchmark capacity, practice pool and subskill coverage.")
    parser.add_argument("--csv", type=Path, help="Write one row per group (task, subskills, level, family, review state, owner).")
    args = parser.parse_args()

    errors = content.validate_everything()
    groups, reserved_by, forms = inventory.load_bank()
    packs = content.load_all_packs()
    by_task: Counter[str] = Counter()
    by_review: Counter[str] = Counter()
    items = 0
    missing_distractor_notes = 0
    for group, _ in groups.values():
        by_task[group.task] += 1
        by_review[group.review_state] += 1
        items += inventory.interactions(group)
        if isinstance(group, (content.ReadingGroup, content.ListeningGroup)):
            missing_distractor_notes += sum(
                not item.option_notes.get(option.id, "").strip()
                for item in group.items
                for option in item.options
                if option.id != item.answer
            )

    print(f"Packs: {len(packs)}   Groups: {len(groups)}   Scored interactions: {items}   Reserved: {len(reserved_by)}")
    for task in content.TASK_SECTION:
        print(f"  {task:<22}{by_task.get(task, 0):>4}")
    states = ", ".join(f"{n} {state}" for state, n in sorted(by_review.items()))
    print(f"Review states: {states}")
    print(f"Approved (reviewed) groups: {sum(inventory.approved(g) for g, _ in groups.values())} of {len(groups)}")
    mocks = [form for form in forms if form.get("kind", "mock") == "mock"]
    print(f"Full mock manifests: {len(mocks)}")
    print(f"Distractors missing explanations: {missing_distractor_notes}")

    if args.report:
        print_report(groups, reserved_by, forms)
    if args.csv:
        rows = inventory.inventory_rows(groups, reserved_by)
        args.csv.parent.mkdir(parents=True, exist_ok=True)
        with args.csv.open("w", newline="", encoding="utf-8") as handle:
            writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
            writer.writeheader()
            writer.writerows({**row, "subskills": " ".join(row["subskills"])} for row in rows)
        print(f"\nWrote {len(rows)} rows to {args.csv}")

    gate = inventory.gate_errors(args.target, groups, reserved_by, forms)
    if errors or gate:
        if errors:
            print(f"\n{len(errors)} structural problem(s):")
            for err in errors:
                print(f"  - {err}")
        if gate:
            print(f"\n{args.target} gate: {len(gate)} requirement(s) not met:")
            for err in gate:
                print(f"  - {err}")
        return 1
    print("\nContent passed structural validation." + (
        f" The {args.target} gate is met." if args.target != "starter" else " Editorial review is tracked separately."))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
