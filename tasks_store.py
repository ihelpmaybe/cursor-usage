"""Persist burn-task list for the local usage desk."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "data"
TASKS_PATH = DATA / "tasks.json"


def load_tasks() -> list[dict[str, Any]]:
    if not TASKS_PATH.exists():
        return []
    try:
        data = json.loads(TASKS_PATH.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return []
    if isinstance(data, list):
        return data
    if isinstance(data, dict) and isinstance(data.get("tasks"), list):
        return data["tasks"]
    return []


def save_tasks(tasks: list[dict[str, Any]]) -> None:
    DATA.mkdir(parents=True, exist_ok=True)
    TASKS_PATH.write_text(json.dumps({"tasks": tasks}, indent=2), encoding="utf-8")


def ensure_seed() -> None:
    """Create an empty task file on first run — no personal defaults."""
    if not TASKS_PATH.exists():
        save_tasks([])
