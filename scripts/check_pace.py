#!/usr/bin/env python3
"""Assert pace identities against live /api/usage (or synthetic)."""
from __future__ import annotations

import json
import math
import sys
import urllib.request
from datetime import datetime, timezone


def check(used: float, start_ms: int, end_ms: int, now_ms: float) -> list[str]:
    errs: list[str] = []
    total = end_ms - start_ms
    assert total > 0
    elapsed = min(max(now_ms - start_ms, 0), total)
    remain_ms = max(end_ms - now_ms, 0)
    days_left = remain_ms / 86400000
    week_days = total / 86400000
    expected = (elapsed / total) * 100
    delta = used - expected
    remain = max(0.0, 100.0 - used)
    even_per_day = 100.0 / week_days
    needed_per_day = remain / days_left if days_left > 0 else remain
    catch_up = max(0.0, -delta)

    # Identity (under/on only): neededPerDay == evenPerDay + catchUp/daysLeft
    # When over, catchUp=0 so RHS is evenPerDay while neededPerDay is lower — different story.
    if days_left > 0 and delta <= 1e-9:
        rhs = even_per_day + catch_up / days_left
        if abs(needed_per_day - rhs) > 1e-6:
            errs.append(
                f"identity fail: needed={needed_per_day:.8f} vs even+catch/d={rhs:.8f}"
            )
    if days_left > 0 and delta > 0 and needed_per_day >= even_per_day - 1e-9:
        errs.append("over-pace should imply neededPerDay < evenPerDay")

    # Double-count bug: needed + catch/d would be even + 2*catch/d
    bogus = needed_per_day + catch_up / max(days_left, 1 / 24)
    if catch_up > 1 and days_left > 0.5:
        expected_bogus = even_per_day + 2 * (catch_up / days_left)
        if abs(bogus - expected_bogus) > 0.05:
            errs.append("bogus double-count shape unexpected")
        correct = needed_per_day
        if abs(bogus - correct) < 0.5:
            errs.append("double-count not distinguishable — test weak")

    # Cycle should be ~7d for weekly Cursor
    if abs(week_days - 7) > 0.01 and abs(week_days - round(week_days)) > 0.01:
        # warn only if far from an integer day length
        pass
    if abs(week_days - 7) > 0.05:
        errs.append(f"unexpected cycle length {week_days:.4f}d (want ~7)")

    # Sanity: elapsed + remain = total
    if abs(elapsed + remain_ms - total) > 1:
        errs.append("elapsed+remain != total")

    print(
        json.dumps(
            {
                "used": used,
                "expected": expected,
                "delta": delta,
                "days_left": days_left,
                "week_days": week_days,
                "even_per_day": even_per_day,
                "needed_per_day": needed_per_day,
                "catch_up": catch_up,
                "correct_today_target": min(remain, needed_per_day),
                "buggy_double_count": min(remain, bogus),
                "identity_ok": abs(needed_per_day - (even_per_day + catch_up / days_left))
                < 1e-6
                if days_left
                else None,
            },
            indent=2,
        )
    )
    return errs


def main() -> int:
    import os

    host = os.environ.get("CURSOR_USAGE_HOST", "127.0.0.1")
    port = os.environ.get("CURSOR_USAGE_PORT", "8787")
    now = datetime.now(timezone.utc).timestamp() * 1000
    # Default: synthetic 7-day cycle (CI / desk-down). Live desk when reachable.
    start = int(now - 3.5 * 86400000)
    end = int(now + 3.5 * 86400000)
    used = 40.0
    live = False
    try:
        u = json.load(
            urllib.request.urlopen(f"http://{host}:{port}/api/usage", timeout=3)
        )
        if u.get("ok"):
            start = int(u["cycleStartMs"])
            end = int(u["cycleEndMs"])
            used = float(u["usedPercent"])
            live = True
    except Exception as exc:  # noqa: BLE001
        print("desk unreachable — synthetic week:", exc, file=sys.stderr)

    errs = check(used, start, end, now)
    mid = start + (end - start) * 0.5
    errs += check(20.0, start, end, mid)  # 50% time, 20% used → under
    errs += check(70.0, start, end, mid)  # 50% time, 70% used → over
    if errs:
        print("FAIL:", *errs, sep="\n  ", file=sys.stderr)
        return 1
    print("PASS pace identities" + (" (live desk)" if live else " (synthetic)"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
