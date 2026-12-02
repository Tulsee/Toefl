"""Build a relocatable Windows bundle from the locked, installed Bandwise environment."""

from __future__ import annotations

import argparse
import hashlib
import importlib.metadata as metadata
import json
import shutil
import subprocess
import sys
import tempfile
import tomllib
import zipfile
from pathlib import Path

from packaging.requirements import Requirement

ROOT = Path(__file__).resolve().parents[1]
SERVICE = ROOT / "services" / "local_api"
sys.path.insert(0, str(SERVICE))

from app import content  # noqa: E402


def copy_runtime(runtime: Path, include_transcription: bool) -> None:
    if sys.platform != "win32" or sys.version_info[:2] != (3, 12):
        raise ValueError("Run the bundle builder with Windows CPython 3.12.")
    base = Path(sys.base_prefix)
    runtime.mkdir()
    for file in [base / "python.exe", base / "LICENSE.txt", *base.glob("*.dll")]:
        shutil.copy2(file, runtime / file.name)
    shutil.copytree(base / "DLLs", runtime / "DLLs")
    shutil.copytree(base / "Lib", runtime / "Lib",
                    ignore=shutil.ignore_patterns("site-packages", "__pycache__", "test", "tests"))

    project = tomllib.loads((SERVICE / "pyproject.toml").read_text(encoding="utf-8"))
    locked = {package["name"].lower(): package["version"]
              for package in tomllib.loads((SERVICE / "uv.lock").read_text(encoding="utf-8"))["package"]}
    packages = runtime / "packages"
    checked = set()
    queue = [(item, True) for item in project["project"]["dependencies"]]
    if include_transcription:
        queue.append(("faster-whisper", False))
    while queue:
        item, pinned = queue.pop()
        requirement = Requirement(item)
        if requirement.marker and not requirement.marker.evaluate({"extra": ""}):
            continue
        dist = metadata.distribution(requirement.name)
        name = requirement.name.lower().replace("_", "-")
        if (pinned and locked.get(name) != dist.version) or not requirement.specifier.contains(dist.version):
            raise ValueError(f"{name} {dist.version} does not match the bundle requirements.")
        if name in checked:
            continue
        checked.add(name)
        queue.extend((dep, pinned) for dep in dist.requires or [])
        for entry in dist.files or []:
            path = Path(*entry.parts)
            if ".." in path.parts or "__pycache__" in path.parts or path.suffix == ".pyc":
                continue
            source = dist.locate_file(entry)
            if source.is_file():
                destination = packages / path
                destination.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(source, destination)
    (runtime / "python312._pth").write_text(
        ".\nDLLs\nLib\npackages\n../services/local_api\n", encoding="ascii",
    )


def verify_inputs(omit_unrendered_drafts: bool) -> set[str]:
    errors = content.validate_everything()
    if errors:
        raise ValueError("Content validation failed: " + "; ".join(errors[:5]))
    if not (ROOT / "apps" / "web" / "dist" / "index.html").is_file():
        raise ValueError("Build the web app first.")
    reserved = set().union(*(content.form_group_ids(form) for form in content.load_forms()))
    omitted: set[str] = set()
    for pack in content.load_all_packs():
        for group in pack.groups:
            names = []
            if isinstance(group, content.ListeningGroup):
                names = [group.id]
            if isinstance(group, (content.RepeatGroup, content.InterviewGroup)):
                names = [f"{group.id}__{item.id}" for item in group.items]
            for name in names:
                if not (pack.path / "audio" / f"{name}.wav").is_file():
                    if omit_unrendered_drafts and group.id not in reserved and group.review_state != "reviewed":
                        omitted.add(group.id)
                        break
                    raise ValueError(f"Audio missing for {name}. Run scripts/generate_audio.py before packaging.")
    return omitted


def build(destination: Path, include_transcription: bool, omit_unrendered_drafts: bool) -> None:
    omitted = verify_inputs(omit_unrendered_drafts)
    if destination.exists():
        raise ValueError(f"Bundle already exists: {destination}")
    destination.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=destination.parent) as folder:
        root = Path(folder) / "Bandwise"
        root.mkdir()
        for relative in ("services/local_api/app", "apps/web/dist", "content"):
            shutil.copytree(ROOT / relative, root / relative, ignore=shutil.ignore_patterns("__pycache__", "*.part"))
        if omitted:
            for manifest in (root / "content" / "packs").glob("*/manifest.json"):
                pack = json.loads(manifest.read_text(encoding="utf-8"))
                remaining = []
                for name in pack["files"]:
                    file = manifest.parent / name
                    previous = json.loads(file.read_text(encoding="utf-8"))
                    groups = [group for group in previous if group["id"] not in omitted]
                    if groups:
                        remaining.append(name)
                        if len(groups) != len(previous):
                            file.write_text(json.dumps(groups, ensure_ascii=False, indent=2), encoding="utf-8")
                    else:
                        file.unlink()
                if remaining:
                    pack["files"] = remaining
                    manifest.write_text(json.dumps(pack, ensure_ascii=False, indent=2), encoding="utf-8")
                else:
                    manifest.unlink()
        copy_runtime(root / "python", include_transcription)
        shutil.copy2(ROOT / "README.md", root / "README.md")
        for script in ("backup_data.py", "draft_content.py", "generate_audio.py", "tts_sapi.ps1", "validate_content.py",
                       "launch_bundle.py"):
            target = root / "scripts" / script
            target.parent.mkdir(exist_ok=True)
            shutil.copy2(ROOT / "scripts" / script, target)
        (root / "Start Bandwise.bat").write_text(
            '@echo off\ncd /d "%~dp0"\n'
            '"%~dp0python\\python.exe" "%~dp0scripts\\launch_bundle.py" %*\n'
            'if errorlevel 1 pause\n', encoding="ascii",
        )
        (root / "BUILD.json").write_text(
            json.dumps({"python": sys.version.split()[0], "profile": content.config.PROFILE_ID,
                        "optional_transcription_dependencies": include_transcription, "model_weights": False,
                        "omitted_unrendered_drafts": sorted(omitted)},
                       indent=2), encoding="utf-8",
        )
        smoke = (
            "from app.main import app; from app import content; "
            "import uvicorn, pydantic_core, sqlite3; "
            "assert content.load_all_packs() and not content.validate_everything()"
        )
        if include_transcription:
            smoke += "; import faster_whisper"
        subprocess.run([str(root / "python" / "python.exe"), "-c", smoke], cwd=root, check=True)
        archive = Path(folder) / "bundle.zip"
        with zipfile.ZipFile(archive, "w", compression=zipfile.ZIP_DEFLATED) as bundle:
            for path in root.rglob("*"):
                if path.is_file():
                    bundle.write(path, path.relative_to(root.parent).as_posix())
        with archive.open("rb") as payload:
            digest = hashlib.file_digest(payload, "sha256").hexdigest()
        with destination.open("xb") as target, archive.open("rb") as payload:
            shutil.copyfileobj(payload, target)
    print(f"{destination}\nSHA-256 {digest}")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("destination", type=Path)
    parser.add_argument("--include-transcription", action="store_true")
    parser.add_argument("--omit-unrendered-drafts", action="store_true",
                        help="Allow a starter bundle to omit unreserved drafts whose audio is missing.")
    args = parser.parse_args()
    try:
        build(args.destination.resolve(), args.include_transcription, args.omit_unrendered_drafts)
    except (OSError, ValueError, subprocess.CalledProcessError, metadata.PackageNotFoundError) as exc:
        print(f"Bundle failed: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
