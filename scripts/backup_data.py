"""Back up a stopped Bandwise instance or restore to a new data directory."""

from __future__ import annotations

import argparse
import re
import shutil
import sqlite3
import sys
import tempfile
import zipfile
from contextlib import closing
from pathlib import Path, PurePosixPath

DATABASE = "app.db"
RECORDING_PATH = re.compile(r"recordings/[A-Za-z0-9_-]+/[A-Za-z0-9_-]+\.[A-Za-z0-9]+")


def recordings(database: Path) -> dict[str, int]:
    with closing(sqlite3.connect(database.as_uri() + "?mode=ro", uri=True)) as conn:
        conn.execute("PRAGMA trusted_schema=OFF")
        if conn.execute("PRAGMA integrity_check").fetchone() != ("ok",):
            raise ValueError("The database did not pass its integrity check.")
        paths = {}
        for stored, size in conn.execute("SELECT path, bytes FROM recording"):
            path = stored.replace("\\", "/")
            if not RECORDING_PATH.fullmatch(path):
                raise ValueError(f"Invalid recording path: {path}")
            paths[path] = size
        return paths


def backup(source: Path, archive: Path) -> None:
    database = source / DATABASE
    if not database.is_file():
        raise ValueError(f"No database in {source}")
    if archive.exists():
        raise ValueError(f"Backup already exists: {archive}")
    with tempfile.TemporaryDirectory(dir=archive.parent) as folder:
        snapshot = Path(folder) / DATABASE
        with closing(sqlite3.connect(database.as_uri() + "?mode=ro", uri=True)) as src:
            with closing(sqlite3.connect(snapshot)) as dst:
                src.backup(dst)
        staged = Path(folder) / "backup.zip"
        with zipfile.ZipFile(staged, "w", compression=zipfile.ZIP_DEFLATED) as bundle:
            bundle.write(snapshot, DATABASE)
            for name, size in recordings(snapshot).items():
                path = (source / name).resolve()
                if source not in path.parents or not path.is_file() or path.stat().st_size != size:
                    raise ValueError(f"Recording missing or changed during backup: {name}")
                bundle.write(path, name)
        # Reserve the destination name without overwriting someone else's backup.
        with archive.open("xb") as target, staged.open("rb") as payload:
            shutil.copyfileobj(payload, target)


def restore(archive: Path, target: Path) -> None:
    if target.exists():
        raise ValueError(f"Restore requires a new directory: {target}")
    with tempfile.TemporaryDirectory(dir=target.parent) as folder:
        stage = Path(folder) / "restored"
        stage.mkdir()
        with zipfile.ZipFile(archive) as bundle:
            names = bundle.namelist()
            if len(names) != len(set(names)) or DATABASE not in names:
                raise ValueError("The archive must contain one database and unique recording paths.")
            with bundle.open(DATABASE) as payload, (stage / DATABASE).open("xb") as out:
                shutil.copyfileobj(payload, out)
            expected = recordings(stage / DATABASE)
            if set(names) != {DATABASE, *expected}:
                raise ValueError("Archive entries do not match the database recordings.")
            for name, size in expected.items():
                if bundle.getinfo(name).file_size != size:
                    raise ValueError(f"Recording size does not match the database: {name}")
                destination = stage.joinpath(*PurePosixPath(name).parts)
                destination.parent.mkdir(parents=True, exist_ok=True)
                with bundle.open(name) as payload, destination.open("xb") as out:
                    shutil.copyfileobj(payload, out)
        stage.rename(target)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("operation", choices=["backup", "restore"])
    parser.add_argument("source", type=Path)
    parser.add_argument("destination", type=Path)
    args = parser.parse_args()
    operation = backup if args.operation == "backup" else restore
    try:
        operation(args.source.resolve(), args.destination.resolve())
    except (OSError, sqlite3.Error, ValueError, zipfile.BadZipFile) as exc:
        print(exc, file=sys.stderr)
        return 1
    print(f"{args.operation.capitalize()} complete: {args.destination}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
