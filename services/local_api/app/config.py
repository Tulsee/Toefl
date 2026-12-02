"""Paths and constants. Every path can be overridden with an environment variable."""

from __future__ import annotations

import os
from pathlib import Path

APP_NAME = "Bandwise"
APP_VERSION = "0.1.0"
PROFILE_ID = "2026-01-21"

ROOT = Path(os.environ.get("BANDWISE_ROOT", Path(__file__).resolve().parents[3]))
CONTENT_DIR = Path(os.environ.get("BANDWISE_CONTENT_DIR", ROOT / "content"))
DATA_DIR = Path(os.environ.get("BANDWISE_DATA_DIR", ROOT / "data"))
WEB_DIST = Path(os.environ.get("BANDWISE_WEB_DIST", ROOT / "apps" / "web" / "dist"))

# Only these Host names may talk to the service (blocks DNS-rebinding style access).
ALLOWED_HOSTS = {"127.0.0.1", "localhost"} | {
    h.strip() for h in os.environ.get("BANDWISE_EXTRA_HOSTS", "").split(",") if h.strip()
}

MAX_RECORDING_BYTES = 15 * 1024 * 1024


def db_path() -> Path:
    return DATA_DIR / "app.db"


def recordings_dir() -> Path:
    return DATA_DIR / "recordings"
