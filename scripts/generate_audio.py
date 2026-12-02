"""Render listening and speaking prompts to WAV, fully offline.

Engine: Windows built-in voices (System.Speech). Each listening group becomes one WAV with a
timing file (line start/end in ms) used for time-aligned transcripts in review. Each Listen and
Repeat sentence and interview question becomes its own clip. Clips are skipped when the script
text has not changed. Other engines (Kokoro, Piper) can be added behind the same job format.

Usage:  uv run --project services/local_api python scripts/generate_audio.py [--force]
"""

from __future__ import annotations

import argparse
import hashlib
import json
import platform
import shutil
import subprocess
import sys
import tempfile
import wave
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "services" / "local_api"))

from app import content  # noqa: E402

VOICES = {"female": ("Microsoft Zira Desktop", 0), "male": ("Microsoft David Desktop", 0)}
LEAD_MS = 300
GAP_MS = {"conversation": 500, "announcement": 600, "academic_talk": 700, "choose_response": 0}
ENGINE = "windows-sapi-1"


def clips_for(group):
    """Yield (clip_name, [(voice, text)], gap_ms)."""
    if isinstance(group, content.ListeningGroup):
        yield group.id, [(l.voice, l.text) for l in group.stimulus.lines], GAP_MS.get(group.task, 500)
    elif isinstance(group, (content.RepeatGroup, content.InterviewGroup)):
        for item in group.items:
            yield f"{group.id}__{item.id}", [(group.stimulus.voice, item.text)], 0


def concat(parts: list[Path], out: Path, gap_ms: int) -> tuple[int, list[dict]]:
    segments = []
    with wave.open(str(parts[0]), "rb") as first:
        params = first.getparams()
    rate, width, channels = params.framerate, params.sampwidth, params.nchannels

    def silence(ms: int) -> bytes:
        return b"\x00" * (int(rate * ms / 1000) * width * channels)

    position = LEAD_MS
    with wave.open(str(out), "wb") as dst:
        dst.setnchannels(channels)
        dst.setsampwidth(width)
        dst.setframerate(rate)
        dst.writeframes(silence(LEAD_MS))
        for index, part in enumerate(parts):
            with wave.open(str(part), "rb") as src:
                frames = src.readframes(src.getnframes())
                length_ms = int(src.getnframes() * 1000 / rate)
            if index:
                dst.writeframes(silence(gap_ms))
                position += gap_ms
            dst.writeframes(frames)
            segments.append({"line": index, "start_ms": position, "end_ms": position + length_ms})
            position += length_ms
        dst.writeframes(silence(250))
    return position + 250, segments


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--force", action="store_true", help="re-render every clip")
    args = parser.parse_args()

    if platform.system() != "Windows" or not shutil.which("powershell"):
        print("Audio generation currently uses the Windows built-in voices. Skipping; the app will use the "
              "browser's voice instead.")
        return 0

    tmp = Path(tempfile.mkdtemp(prefix="bandwise-tts-"))
    jobs, plans = [], []
    for pack in content.load_all_packs():
        out_dir = pack.path / "audio"
        out_dir.mkdir(exist_ok=True)
        for group in pack.groups:
            for name, lines, gap in clips_for(group):
                source_hash = hashlib.sha256(json.dumps([ENGINE, lines, gap]).encode()).hexdigest()
                timing_path = out_dir / f"{name}.timing.json"
                wav_path = out_dir / f"{name}.wav"
                if not args.force and wav_path.exists() and timing_path.exists():
                    try:
                        if json.loads(timing_path.read_text(encoding="utf-8")).get("source_hash") == source_hash:
                            continue
                    except ValueError:
                        pass
                parts = []
                for i, (voice, text) in enumerate(lines):
                    voice_name, rate = VOICES[voice]
                    part = tmp / f"{name}__{i}.wav"
                    jobs.append({"out": str(part), "voice": voice_name, "rate": rate, "text": text})
                    parts.append(part)
                plans.append((wav_path, timing_path, parts, gap, source_hash))

    if not jobs:
        print("Audio is up to date.")
        return 0

    job_file = tmp / "jobs.json"
    job_file.write_text(json.dumps(jobs, ensure_ascii=False), encoding="utf-8")
    print(f"Rendering {len(jobs)} line(s) into {len(plans)} clip(s)...")
    result = subprocess.run(
        ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File",
         str(ROOT / "scripts" / "tts_sapi.ps1"), "-JobFile", str(job_file)],
        capture_output=True, text=True,
    )
    if result.returncode != 0:
        print(result.stdout, result.stderr)
        print("Audio generation failed. The app will fall back to the browser's voice.")
        return 1

    for wav_path, timing_path, parts, gap, source_hash in plans:
        duration, segments = concat(parts, wav_path, gap)
        timing_path.write_text(json.dumps({"engine": ENGINE, "source_hash": source_hash, "duration_ms": duration,
                                           "segments": segments}, indent=1), encoding="utf-8")
    shutil.rmtree(tmp, ignore_errors=True)
    print(f"Done. {len(plans)} clip(s) written.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
