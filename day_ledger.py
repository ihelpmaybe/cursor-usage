"""Cycle-day ledger: 100/7 bars; week used eats from day 1; lefts sum to remain."""
from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "data"
LEDGER_PATH = DATA / "day-ledger.json"
DAY_MS = 86_400_000
BUCKET_COUNT = 7


def _load() -> dict[str, Any]:
    if not LEDGER_PATH.exists():
        return {"cycleStartMs": None, "samples": []}
    try:
        data = json.loads(LEDGER_PATH.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {"cycleStartMs": None, "samples": []}
    if not isinstance(data, dict):
        return {"cycleStartMs": None, "samples": []}
    data.setdefault("samples", [])
    return data


def _save(data: dict[str, Any]) -> None:
    DATA.mkdir(parents=True, exist_ok=True)
    LEDGER_PATH.write_text(json.dumps(data, indent=2), encoding="utf-8")


def record_sample(
    *,
    used_percent: float,
    cycle_start_ms: int,
    cycle_end_ms: int,
    at_ms: int | None = None,
) -> None:
    at = at_ms if at_ms is not None else int(datetime.now(timezone.utc).timestamp() * 1000)
    data = _load()
    if data.get("cycleStartMs") != cycle_start_ms:
        data = {
            "cycleStartMs": cycle_start_ms,
            "cycleEndMs": cycle_end_ms,
            "samples": [{"at": cycle_start_ms, "used": 0.0}],
        }
    samples: list[dict[str, Any]] = list(data.get("samples") or [])
    if not samples or int(samples[0].get("at") or 0) != cycle_start_ms:
        samples = [{"at": cycle_start_ms, "used": 0.0}, *samples]

    samples.sort(key=lambda s: int(s["at"]))
    last = samples[-1]
    if abs(float(last["used"]) - used_percent) < 0.05 and at - int(last["at"]) < 120_000:
        data["samples"] = samples
        data["cycleEndMs"] = cycle_end_ms
        _save(data)
        return

    samples.append({"at": at, "used": float(used_percent)})
    samples.sort(key=lambda s: int(s["at"]))
    if len(samples) > 2000:
        samples = [samples[0], *samples[-1999:]]
    data["samples"] = samples
    data["cycleEndMs"] = cycle_end_ms
    _save(data)


def _time_left_percent(start: int, end: int, now: int) -> float:
    span = max(1, end - start)
    if now < start:
        return 100.0
    if now >= end:
        return 0.0
    return round(max(0.0, min(100.0, (end - now) / span * 100.0)), 3)


def build_days(
    *,
    used_percent: float,
    cycle_start_ms: int,
    cycle_end_ms: int,
    now_ms: int | None = None,
) -> dict[str, Any]:
    """Seven equal bars (100/7). Used eats from week start. Sum of left = 100 − used."""
    now = now_ms if now_ms is not None else int(datetime.now(timezone.utc).timestamp() * 1000)
    record_sample(
        used_percent=used_percent,
        cycle_start_ms=cycle_start_ms,
        cycle_end_ms=cycle_end_ms,
        at_ms=now,
    )

    total_ms = max(1, cycle_end_ms - cycle_start_ms)
    week_days = total_ms / DAY_MS
    bucket_ms = total_ms / BUCKET_COUNT
    even = 100.0 / BUCKET_COUNT
    today_idx = int(min(BUCKET_COUNT - 1, max(0, (now - cycle_start_ms) // bucket_ms)))

    used = max(0.0, min(100.0, float(used_percent)))
    remain = 100.0 - used
    elapsed_ms = min(max(now - cycle_start_ms, 0), total_ms)
    expected = (elapsed_ms / total_ms) * 100.0
    bank = max(0.0, expected - used)

    to_eat = used
    days: list[dict[str, Any]] = []
    for i in range(BUCKET_COUNT):
        start = int(cycle_start_ms + i * bucket_ms)
        end = (
            int(cycle_start_ms + (i + 1) * bucket_ms)
            if i < BUCKET_COUNT - 1
            else cycle_end_ms
        )
        mid = datetime.fromtimestamp((start + end) / 2000).astimezone()
        if now < start:
            state = "future"
        elif now >= end:
            state = "past"
        else:
            state = "today"

        eaten = min(even, to_eat)
        to_eat -= eaten
        left = even - eaten

        days.append(
            {
                "index": i,
                "label": mid.strftime("%a"),
                "date": mid.strftime("%b %d"),
                "startMs": start,
                "endMs": end,
                "timeLeftPercent": _time_left_percent(start, end, now),
                "dayTargetPercent": round(even, 3),
                "dayEatenPercent": round(eaten, 3),
                "dayLeftPercent": round(left, 3),
                "dayBurnPercent": round(left, 3),
                "state": state,
                "known": True,
                "estimated": False,
                "mode": "frontload",
                "kind": "left",
            }
        )

    left_sum = sum(d["dayLeftPercent"] for d in days)
    data = _load()
    return {
        "ok": True,
        "bucketCount": BUCKET_COUNT,
        "weekDays": week_days,
        "evenPerDay": even,
        "todayIndex": today_idx,
        "usedPercent": used,
        "expectedPercent": round(expected, 3),
        "bankedPercent": round(bank, 3),
        "remainPercent": round(remain, 3),
        "leftSum": round(left_sum, 3),
        "measuredSum": round(used, 3),
        "untrackedPercent": 0.0,
        "estimated": False,
        "sampleCount": len(data.get("samples") or []),
        "days": days,
        "note": "100/7 each. Used eats from week start. Green lefts sum to unused %.",
    }
