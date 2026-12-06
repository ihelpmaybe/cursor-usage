"""Fetch Cursor weekly period usage (read-only API)."""
from __future__ import annotations

import json
import threading
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from cursor_auth import resolve_token
from day_ledger import record_sample

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "data"
SNAPSHOT_PATH = DATA / "last-usage.json"

USAGE_URL = (
    "https://api2.cursor.sh/aiserver.v1.DashboardService/GetCurrentPeriodUsage"
)
PLAN_URL = "https://api2.cursor.sh/aiserver.v1.DashboardService/GetPlanInfo"

_cache_lock = threading.Lock()
_cache: dict[str, Any] = {"at": 0.0, "payload": None}
CACHE_SECONDS = 30


def _ms_to_iso(value: Any) -> str | None:
    if value is None:
        return None
    try:
        ms = int(str(value))
    except (TypeError, ValueError):
        return None
    return datetime.fromtimestamp(ms / 1000, tz=timezone.utc).isoformat()


def _post_json(url: str, token: str) -> dict[str, Any]:
    req = urllib.request.Request(
        url,
        data=b"{}",
        method="POST",
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
            "Connect-Protocol-Version": "1",
            "User-Agent": "cursor-usage-desk/1.0",
        },
    )
    with urllib.request.urlopen(req, timeout=20) as resp:
        body = resp.read().decode("utf-8")
    return json.loads(body) if body else {}


def fetch_usage() -> dict[str, Any]:
    now = time.time()
    with _cache_lock:
        if _cache["payload"] and now - float(_cache["at"]) < CACHE_SECONDS:
            return dict(_cache["payload"])

    token, meta = resolve_token()
    if not token:
        return {
            "ok": False,
            "error": meta.get("error", "no token"),
            "hint": meta,
            "fetchedAt": datetime.now(timezone.utc).isoformat(),
        }

    try:
        period = _post_json(USAGE_URL, token)
    except urllib.error.HTTPError as exc:
        return {
            "ok": False,
            "error": f"usage HTTP {exc.code}",
            "hint": {"source": meta.get("source")},
            "fetchedAt": datetime.now(timezone.utc).isoformat(),
        }
    except Exception as exc:  # noqa: BLE001
        return {
            "ok": False,
            "error": f"usage request failed: {type(exc).__name__}",
            "fetchedAt": datetime.now(timezone.utc).isoformat(),
        }

    plan: dict[str, Any] = {}
    try:
        plan = _post_json(PLAN_URL, token)
    except Exception:
        plan = {}

    plan_usage = period.get("planUsage") or {}
    total = plan_usage.get("totalPercentUsed")
    auto = plan_usage.get("autoPercentUsed")
    api = plan_usage.get("apiPercentUsed")
    start = period.get("billingCycleStart")
    end = period.get("billingCycleEnd")
    plan_info = plan.get("planInfo") or {}
    resets_at = plan_info.get("includedUsageResetsAt") or end

    start_ms = int(str(start)) if start is not None else None
    end_ms = (
        int(str(resets_at if resets_at is not None else end))
        if (resets_at or end)
        else None
    )

    # No email / account identifiers in desk payloads (ship-safe).
    payload = {
        "ok": True,
        "fetchedAt": datetime.now(timezone.utc).isoformat(),
        "source": meta.get("source"),
        "planName": plan_info.get("planName"),
        "includedUsagePeriod": plan_info.get("includedUsagePeriod"),
        "usedPercent": float(total) if total is not None else None,
        "autoPercent": float(auto) if auto is not None else None,
        "apiPercent": float(api) if api is not None else None,
        "cycleStart": _ms_to_iso(start),
        "cycleEnd": _ms_to_iso(end_ms),
        "cycleStartMs": start_ms,
        "cycleEndMs": end_ms,
        "rawKeys": sorted(period.keys()),
    }

    try:
        DATA.mkdir(parents=True, exist_ok=True)
        SNAPSHOT_PATH.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    except OSError:
        pass

    if (
        payload.get("usedPercent") is not None
        and start_ms is not None
        and end_ms is not None
    ):
        try:
            record_sample(
                used_percent=float(payload["usedPercent"]),
                cycle_start_ms=int(start_ms),
                cycle_end_ms=int(end_ms),
            )
        except Exception:
            pass

    with _cache_lock:
        _cache["at"] = now
        _cache["payload"] = payload
    return payload
