#!/usr/bin/env python3
"""Smoke the local usage desk APIs (server must already be running)."""
from __future__ import annotations

import json
import os
import sys
import urllib.error
import urllib.request

HOST = os.environ.get("CURSOR_USAGE_HOST", "127.0.0.1")
PORT = os.environ.get("CURSOR_USAGE_PORT", "8787")
BASE = f"http://{HOST}:{PORT}"


def get(path: str) -> dict:
    with urllib.request.urlopen(f"{BASE}{path}", timeout=25) as resp:
        return json.loads(resp.read().decode("utf-8"))


def main() -> int:
    try:
        health = get("/api/health")
    except (urllib.error.URLError, TimeoutError) as exc:
        print(f"FAIL health: {exc}")
        return 1
    if not health.get("ok"):
        print("FAIL health not ok")
        return 1
    if "email" in health:
        print("FAIL health leaked email")
        return 1

    usage = get("/api/usage")
    if "email" in usage:
        print("FAIL usage leaked email")
        return 1

    days = get("/api/days")
    tasks = get("/api/tasks")
    cfg = get("/api/burn/config")
    if not cfg.get("ok"):
        print("FAIL burn config")
        return 1

    print(
        "OK",
        f"version={health.get('version')}",
        f"usage_ok={usage.get('ok')}",
        f"days_ok={days.get('ok')}",
        f"tasks={len(tasks.get('tasks') or [])}",
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
