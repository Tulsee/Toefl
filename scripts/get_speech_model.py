"""Download a Faster Whisper model once, for offline transcription of Speaking recordings.

Usage:  uv run --project services/local_api python scripts/get_speech_model.py [--size base.en]

This is the only step that goes online. It needs the asr extra (setup.bat installs it). start.bat
then finds models/faster-whisper-<size> by itself. Larger sizes (small.en) are more accurate but slower
on a CPU.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--size", default="base.en", choices=["tiny.en", "base.en", "small.en"])
    args = parser.parse_args()
    try:
        from faster_whisper import download_model
    except ImportError:
        print("Faster Whisper is not installed. Run:  uv sync --project services/local_api --extra asr")
        return 1
    target = ROOT / "models" / f"faster-whisper-{args.size}"
    if (target / "model.bin").exists():
        print(f"Already downloaded: {target}")
        return 0
    target.mkdir(parents=True, exist_ok=True)
    print(f"Downloading Whisper {args.size} to {target} ...")
    download_model(args.size, output_dir=str(target))
    print("Done. start.bat will use it automatically.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
