#!/usr/bin/env python3
"""Local Cursor weekly-usage desk — HTTP shell only."""
from __future__ import annotations

import json
import os
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlparse

from burn_github import resolve_target
from burn_runner import load_config, run_configured, save_config
from day_ledger import build_days
from tasks_store import ensure_seed, load_tasks, save_tasks
from usage_fetch import SNAPSHOT_PATH, fetch_usage

ROOT = Path(__file__).resolve().parent
PUBLIC = ROOT / "public"
DATA = ROOT / "data"
VERSION = "1.0.0"
HOST = os.environ.get("CURSOR_USAGE_HOST", "127.0.0.1").strip() or "127.0.0.1"
try:
    PORT = int(os.environ.get("CURSOR_USAGE_PORT", "8787"))
except ValueError:
    PORT = 8787


def _public_usage(payload: dict[str, Any]) -> dict[str, Any]:
    """Strip account identifiers before they leave the API."""
    out = dict(payload)
    out.pop("email", None)
    return out


class Handler(SimpleHTTPRequestHandler):
    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, directory=str(PUBLIC), **kwargs)

    def log_message(self, fmt: str, *args: Any) -> None:
        print(f"[cursor-usage] {self.address_string()} {fmt % args}")

    def _send_json(self, code: int, obj: Any) -> None:
        body = json.dumps(obj).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _read_json(self) -> Any:
        length = int(self.headers.get("Content-Length") or 0)
        raw = self.rfile.read(length) if length else b"{}"
        return json.loads(raw.decode("utf-8") or "{}")

    def do_GET(self) -> None:  # noqa: N802
        path = urlparse(self.path).path
        if path == "/api/health":
            self._send_json(
                200,
                {
                    "ok": True,
                    "service": "cursor-usage",
                    "version": VERSION,
                    "host": HOST,
                    "port": PORT,
                },
            )
            return
        if path == "/api/usage":
            self._send_json(200, _public_usage(fetch_usage()))
            return
        if path == "/api/days":
            usage = fetch_usage()
            if not usage.get("ok"):
                self._send_json(200, {"ok": False, "error": usage.get("error"), "days": []})
                return
            if usage.get("cycleStartMs") is None or usage.get("cycleEndMs") is None:
                self._send_json(
                    200, {"ok": False, "error": "missing cycle bounds", "days": []}
                )
                return
            self._send_json(
                200,
                build_days(
                    used_percent=float(usage["usedPercent"] or 0),
                    cycle_start_ms=int(usage["cycleStartMs"]),
                    cycle_end_ms=int(usage["cycleEndMs"]),
                ),
            )
            return
        if path == "/api/tasks":
            self._send_json(200, {"tasks": load_tasks()})
            return
        if path == "/api/burn/config":
            cfg = load_config()
            self._send_json(200, {"ok": True, **cfg})
            return
        if path == "/api/burn/preview":
            qs = parse_qs(urlparse(self.path).query)
            target = (qs.get("target") or [""])[0].strip()
            if not target:
                self._send_json(400, {"ok": False, "error": "target required"})
                return
            cfg = load_config()
            self._send_json(200, resolve_target(target, cfg.get("priority")))
            return
        if path == "/api/snapshot":
            if SNAPSHOT_PATH.exists():
                try:
                    snap = json.loads(SNAPSHOT_PATH.read_text(encoding="utf-8"))
                    self._send_json(200, _public_usage(snap))
                    return
                except (OSError, json.JSONDecodeError):
                    pass
            self._send_json(404, {"ok": False, "error": "no snapshot yet"})
            return
        super().do_GET()

    def do_PUT(self) -> None:  # noqa: N802
        path = urlparse(self.path).path
        if path == "/api/burn/config":
            try:
                body = self._read_json()
                if not isinstance(body, dict):
                    raise ValueError("body must be an object")
                command = str(body.get("command") or "").strip()
                target = str(body.get("target") or "").strip()
                args = body.get("args") if isinstance(body.get("args"), list) else []
                stop_at = body.get("stopAt")
                priority = body.get("priority") if isinstance(body.get("priority"), list) else None
                try:
                    stop_val = float(stop_at) if stop_at is not None else None
                except (TypeError, ValueError):
                    stop_val = None
                cfg = save_config(
                    command, target, [str(a) for a in args], stop_val, priority
                )
                self._send_json(200, {"ok": True, **cfg})
            except Exception as exc:  # noqa: BLE001
                self._send_json(400, {"ok": False, "error": str(exc)})
            return
        if path != "/api/tasks":
            self._send_json(404, {"ok": False, "error": "not found"})
            return
        try:
            body = self._read_json()
            tasks = body.get("tasks") if isinstance(body, dict) else body
            if not isinstance(tasks, list):
                raise ValueError("tasks must be a list")
            clean: list[dict[str, Any]] = []
            for item in tasks:
                if not isinstance(item, dict):
                    continue
                clean.append(
                    {
                        "id": str(item.get("id") or ""),
                        "title": str(item.get("title") or "").strip()[:200],
                        "estPercent": float(item.get("estPercent") or 0),
                        "loop": bool(item.get("loop")),
                        "done": bool(item.get("done")),
                        "notes": str(item.get("notes") or "").strip()[:500],
                    }
                )
            save_tasks(clean)
            self._send_json(200, {"ok": True, "tasks": clean})
        except Exception as exc:  # noqa: BLE001
            self._send_json(400, {"ok": False, "error": str(exc)})

    def do_POST(self) -> None:  # noqa: N802
        path = urlparse(self.path).path
        if path != "/api/burn/run":
            self._send_json(404, {"ok": False, "error": "not found"})
            return
        try:
            body = self._read_json()
        except Exception:
            body = {}
        override = ""
        if isinstance(body, dict):
            override = str(body.get("target") or "").strip()
        self._send_json(200, run_configured(override or None))

    def do_OPTIONS(self) -> None:  # noqa: N802
        self.send_response(204)
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, PUT, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.end_headers()


def main() -> None:
    DATA.mkdir(parents=True, exist_ok=True)
    PUBLIC.mkdir(parents=True, exist_ok=True)
    ensure_seed()
    httpd = ThreadingHTTPServer((HOST, PORT), Handler)
    print(f"Cursor usage desk → http://{HOST}:{PORT}/")
    print("Sync uses local Cursor token only. Never open via IDE browser yank.")
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print("\nbye")


if __name__ == "__main__":
    main()
