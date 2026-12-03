"""Run the local drafting CLI once per task type and summarise the logged attempts.

Usage:
  uv run --project services/local_api python scripts/draft_batch.py --run [--model qwen3.5:4b] [--tasks email interview] [--label v2]
  uv run --project services/local_api python scripts/draft_batch.py          # summary only

Each task is staged as its own pack under data/draft-packs/. Nothing is imported into the app:
accepted drafts still need editorial review before they are copied to content/packs/.
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from collections import Counter, defaultdict
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LOG = ROOT / "data" / "draft-packs" / "attempts.jsonl"

PLAN = {
    "complete_words": ("How coral reefs recover after bleaching", "B2"),
    "daily_life": ("Changes to the campus shuttle timetable", "B2"),
    "academic_passage": ("Why some languages have no words for left and right", "C1"),
    "choose_response": ("Borrowing lecture notes from a classmate", "B2"),
    "conversation": ("Asking a lab manager about safety training", "B2"),
    "announcement": ("A temporary closure of the science library", "B2"),
    "academic_talk": ("How bees communicate the location of food", "C1"),
    "build_sentence": ("Planning a group presentation", "B2"),
    "email": ("Asking a professor for a deadline extension after an illness", "B2"),
    "academic_discussion": ("Should universities require community service?", "C1"),
    "listen_repeat": ("A tour of the university art museum", "B2"),
    "interview": ("Working in teams at university", "C1"),
}


def run(model: str, tasks: list[str], label: str, timeout: int) -> None:
    stamp = date.today().strftime("%Y%m%d")
    for task in tasks:
        topic, level = PLAN[task]
        pack = f"batch-{stamp}-{label + '-' if label else ''}{task.replace('_', '-')}"
        if (ROOT / "data" / "draft-packs" / pack).exists():
            print(f"{task}: already staged as {pack}, skipping")
            continue
        print(f"{task}: drafting '{topic}' at {level} ...", flush=True)
        result = subprocess.run(
            [sys.executable, str(ROOT / "scripts" / "draft_content.py"), task, pack,
             "--model", model, "--level", level, "--topic", topic, "--count", "1", "--timeout", str(timeout)],
            cwd=ROOT, capture_output=True, text=True,
        )
        # on success the last useful line is on stdout; on failure, on stderr
        tail = (result.stdout if result.returncode == 0 else result.stderr + result.stdout).strip().splitlines()
        print(f"  exit {result.returncode}: {tail[-1] if tail else ''}", flush=True)


def summary() -> None:
    if not LOG.exists():
        print("No attempts logged yet.")
        return
    records = [json.loads(line) for line in LOG.read_text(encoding="utf-8").splitlines() if line.strip()]
    versions = sorted({record.get("prompt_version", 1) for record in records})
    for version in versions:
        chosen = [r for r in records if r.get("prompt_version", 1) == version]
        by_task: dict[str, Counter[str]] = defaultdict(Counter)
        seconds: dict[str, list[float]] = defaultdict(list)
        reasons: Counter[str] = Counter()
        for record in chosen:
            by_task[record["task"]][record["outcome"]] += 1
            seconds[record["task"]].append(record.get("seconds", 0))
            if record["outcome"] == "rejected":
                for reason in record["reason"].split("; "):
                    reasons[reason.split(":")[-1].strip()[:90]] += 1
        models = ", ".join(sorted({r["model"] for r in chosen}))
        print(f"\nPrompt version {version} ({len(chosen)} attempts, {models})")
        print(f"{'task':<22}{'accepted':>9}{'rejected':>9}{'unavail.':>9}{'avg s':>8}")
        for task in sorted(by_task):
            counts = by_task[task]
            avg = sum(seconds[task]) / len(seconds[task])
            print(f"{task:<22}{counts['accepted']:>9}{counts['rejected']:>9}{counts['unavailable']:>9}{avg:>8.0f}")
        total = Counter(r["outcome"] for r in chosen)
        tasks_ok = sum(1 for counts in by_task.values() if counts["accepted"])
        print(f"{'total':<22}{total['accepted']:>9}{total['rejected']:>9}{total['unavailable']:>9}"
              f"   tasks with a draft: {tasks_ok} of {len(by_task)}")
        if reasons:
            print("Most common rejection reasons:")
            for reason, n in reasons.most_common(8):
                print(f"  {n:>3}  {reason}")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--run", action="store_true", help="Draft one group for each task before summarising.")
    parser.add_argument("--model", default="qwen3.5:4b")
    parser.add_argument("--tasks", nargs="+", choices=list(PLAN), default=list(PLAN))
    parser.add_argument("--label", default="", help="Extra pack-name label so a rerun on the same day is kept apart.")
    parser.add_argument("--timeout", type=int, default=420)
    args = parser.parse_args()
    if args.run:
        run(args.model, args.tasks, args.label, args.timeout)
    summary()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
