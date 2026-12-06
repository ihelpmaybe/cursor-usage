#!/usr/bin/env python3
"""CLI: prepare one GitHub slug for soak (clone + BURN-QUEUE)."""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from burn_runner import prepare_repo_slug  # noqa: E402


def main() -> int:
    if len(sys.argv) < 2:
        print(json.dumps({"ok": False, "error": "usage: prepare_repo.py owner/repo"}))
        return 2
    print(json.dumps(prepare_repo_slug(sys.argv[1])))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
