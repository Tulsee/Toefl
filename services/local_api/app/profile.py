"""Versioned exam profile: section order, task catalogue, timing and simulator rules."""

from __future__ import annotations

import json
from functools import lru_cache
from typing import Any

from . import config


@lru_cache(maxsize=4)
def load_profile(profile_id: str = config.PROFILE_ID) -> dict[str, Any]:
    path = config.CONTENT_DIR / "profiles" / profile_id / "profile.json"
    return json.loads(path.read_text(encoding="utf-8"))


def task_info(task: str) -> dict[str, Any]:
    return load_profile()["tasks"][task]
