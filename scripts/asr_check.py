"""Check local transcription against synthetic recordings: clean, noisy, fast, silent, short and damaged.

Usage:
  set BANDWISE_WHISPER_MODEL_DIR=models\\faster-whisper-base.en
  uv run --project services/local_api --extra asr python scripts/asr_check.py [--out data/asr-check]

Speech is rendered with the Windows voices (scripts/tts_sapi.ps1), then mixed with noise or damaged
in Python. Every clip goes through app.coaching.speech, the same code the review page calls. The
result is a table and a JSON file. Synthetic voices are cleaner than real microphones, so this checks
the plumbing and failure handling; it does not replace tests with real recordings.
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import wave
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REFERENCE = "If a chemical spills on your skin, rinse it with water for at least fifteen minutes."
LEARNER = "If a chemical spills on your skin, rinse it with water for fifteen minutes."  # "at least" dropped


def synthesize(tmp: Path) -> dict[str, Path]:
    jobs = {
        "clean-female": ("Microsoft Zira Desktop", 0, REFERENCE),
        "clean-male": ("Microsoft David Desktop", 0, REFERENCE),
        "fast-male": ("Microsoft David Desktop", 4, REFERENCE),
        "learner-omits-words": ("Microsoft Zira Desktop", 0, LEARNER),
    }
    spec = [{"out": str(tmp / f"{name}.wav"), "voice": voice, "rate": rate, "text": text}
            for name, (voice, rate, text) in jobs.items()]
    job_file = tmp / "jobs.json"
    job_file.write_text(json.dumps(spec), encoding="utf-8")
    subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File",
                    str(ROOT / "scripts" / "tts_sapi.ps1"), "-JobFile", str(job_file)], check=True,
                   capture_output=True)
    return {name: tmp / f"{name}.wav" for name in jobs}


def read_wav(path: Path):
    import numpy as np

    with wave.open(str(path), "rb") as handle:
        params = handle.getparams()
        data = np.frombuffer(handle.readframes(params.nframes), dtype=np.int16).astype(np.float32)
    return params, data


def write_wav(path: Path, params, data) -> None:
    import numpy as np

    with wave.open(str(path), "wb") as handle:
        handle.setnchannels(params.nchannels)
        handle.setsampwidth(params.sampwidth)
        handle.setframerate(params.framerate)
        handle.writeframes(np.clip(data, -32768, 32767).astype(np.int16).tobytes())


def derived(clean: Path, tmp: Path) -> dict[str, Path]:
    import numpy as np

    rng = np.random.default_rng(20261203)  # fixed seed: the same noise on every run
    params, speech = read_wav(clean)
    power = float(np.mean(speech ** 2))
    out = {}
    for snr in (10, 0):
        noise = rng.normal(0, np.sqrt(power / 10 ** (snr / 10)), speech.shape)
        out[f"noise-{snr}db"] = tmp / f"noise-{snr}db.wav"
        write_wav(out[f"noise-{snr}db"], params, speech + noise)
    hum = 0.3 * np.sqrt(2 * power) * np.sin(2 * np.pi * 50 * np.arange(len(speech)) / params.framerate)
    out["mains-hum"] = tmp / "mains-hum.wav"
    write_wav(out["mains-hum"], params, speech + hum)
    out["quiet-mic"] = tmp / "quiet-mic.wav"
    write_wav(out["quiet-mic"], params, speech * 0.03)
    out["silence"] = tmp / "silence.wav"
    write_wav(out["silence"], params, np.zeros(params.framerate * 3))
    out["room-noise-only"] = tmp / "room-noise-only.wav"
    write_wav(out["room-noise-only"], params, rng.normal(0, 300, params.framerate * 3))
    out["very-short"] = tmp / "very-short.wav"
    write_wav(out["very-short"], params, speech[: params.framerate // 5])
    raw = clean.read_bytes()
    out["truncated-file"] = tmp / "truncated-file.wav"
    out["truncated-file"].write_bytes(raw[:60])
    out["random-bytes"] = tmp / "random-bytes.wav"
    out["random-bytes"].write_bytes(rng.integers(0, 256, 4000, dtype=np.uint8).tobytes())
    out["empty-file"] = tmp / "empty-file.wav"
    out["empty-file"].write_bytes(b"")
    try:
        out["browser-webm-opus"] = webm(clean, tmp / "browser-webm-opus.webm")
    except Exception as exc:  # PyAV build without libopus
        print(f"(skipping WebM/Opus: {exc})")
    return out


def webm(source: Path, target: Path) -> Path:
    """Re-encode like a browser MediaRecorder would (Opus in WebM, 48 kHz)."""
    import av

    with av.open(str(source)) as inp, av.open(str(target), "w", format="webm") as dst:
        stream = dst.add_stream("libopus", rate=48000)
        resampler = av.AudioResampler(format="s16", layout="mono", rate=48000)
        for frame in inp.decode(audio=0):
            for chunk in resampler.resample(frame):
                for packet in stream.encode(chunk):
                    dst.mux(packet)
        for packet in stream.encode(None):
            dst.mux(packet)
    return target


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--out", default=str(ROOT / "data" / "asr-check"))
    args = parser.parse_args()
    model = os.environ.get("BANDWISE_WHISPER_MODEL_DIR")
    if not model:
        installed = next(iter(sorted((ROOT / "models").glob("faster-whisper-*/model.bin"))), None)
        if installed is None:
            print("Set BANDWISE_WHISPER_MODEL_DIR to a local Faster Whisper model folder first.")
            return 2
        model = str(installed.parent)
    os.environ["BANDWISE_WHISPER_MODEL_DIR"] = str((ROOT / model).resolve() if not Path(model).is_absolute() else model)
    data_dir = Path(tempfile.mkdtemp(prefix="bandwise-asr-"))
    os.environ["BANDWISE_DATA_DIR"] = str(data_dir)  # recordings must sit under the data folder
    sys.path.insert(0, str(ROOT / "services" / "local_api"))
    from fastapi import HTTPException

    from app import coaching, config

    tmp = Path(tempfile.mkdtemp(prefix="bandwise-asr-src-"))
    try:
        clips = synthesize(tmp)
    except subprocess.CalledProcessError as exc:
        print("Windows could not render the test fixtures.", file=sys.stderr)
        print(exc.stderr.decode(errors="replace"), file=sys.stderr)
        shutil.rmtree(tmp, ignore_errors=True)
        shutil.rmtree(data_dir, ignore_errors=True)
        return 1
    clips.update(derived(clips["clean-female"], tmp))
    recordings = config.recordings_dir()
    recordings.mkdir(parents=True, exist_ok=True)
    rows = []
    for name, path in clips.items():
        shutil.copy(path, recordings / path.name)
        reference = REFERENCE
        started = time.monotonic()
        try:
            result = coaching.speech(f"recordings/{path.name}", reference)
            outcome = {"status": 200, "text": " ".join(s["text"] for s in result["segments"]),
                       "uncertain": any(s["uncertain"] for s in result["segments"]),
                       "segments": len(result["segments"]), "differences": result["differences"]}
        except HTTPException as exc:
            outcome = {"status": exc.status_code, "detail": exc.detail}
        outcome["seconds"] = round(time.monotonic() - started, 2)
        rows.append({"clip": name, **outcome})
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    (out / "results.json").write_text(json.dumps(rows, indent=1, ensure_ascii=False), encoding="utf-8")
    print(f"{'clip':<22}{'http':>5}{'sec':>7}  result")
    for row in rows:
        if row["status"] != 200:
            summary = f"error: {row['detail']}"
        elif not row["segments"]:
            summary = "no speech detected"
        else:
            diffs = "; ".join(f"{d['expected'] or '-'} -> {d['heard'] or '-'}" for d in row["differences"])
            flag = " [uncertain: differences withheld]" if row["uncertain"] else ""
            summary = f"'{row['text'][:70]}'{flag}" + (f"  diffs: {diffs}" if diffs else "  diffs: none")
        print(f"{row['clip']:<22}{row['status']:>5}{row['seconds']:>7}  {summary}")
    shutil.rmtree(tmp, ignore_errors=True)
    shutil.rmtree(data_dir, ignore_errors=True)
    print(f"\nSaved {out / 'results.json'}")
    invalid = []
    for row in rows:
        name = row["clip"]
        if name in {"random-bytes", "empty-file"}:
            passed = row["status"] == 422
        elif name in {"silence", "room-noise-only", "truncated-file"}:
            passed = row["status"] == 200 and row["segments"] == 0
        else:
            passed = row["status"] == 200 and row["segments"] > 0
        if not passed:
            invalid.append(name)
    if invalid:
        print("Transcription checks failed for: " + ", ".join(invalid), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
