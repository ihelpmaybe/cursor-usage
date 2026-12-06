"""Optional local burn-script config + one-shot launch (loopback desk only)."""
from __future__ import annotations

import json
import os
import subprocess
from pathlib import Path
from typing import Any

from burn_github import (
    ensure_clone,
    list_open_issues,
    parse_github_repo,
    resolve_target,
    write_priority_file,
    write_queue,
)

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "data"
CONFIG_PATH = DATA / "burn-config.json"
DEFAULT_GITHUB_SOAK = ROOT / "scripts" / "github-soak.ps1"
DEFAULT_STACK_SOAK = ROOT / "scripts" / "github-stack-soak.ps1"

_DEFAULT: dict[str, Any] = {
    "command": "",
    "target": "",
    "args": [],
    "stopAt": 99.5,
    "priority": [],
}


def load_config() -> dict[str, Any]:
    if not CONFIG_PATH.exists():
        return dict(_DEFAULT)
    try:
        data = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return dict(_DEFAULT)
    if not isinstance(data, dict):
        return dict(_DEFAULT)
    cmd = str(data.get("command") or "").strip()
    target = str(data.get("target") or "").strip()
    args = data.get("args") if isinstance(data.get("args"), list) else []
    clean_args = [str(a) for a in args][:20]
    priority = data.get("priority") if isinstance(data.get("priority"), list) else []
    try:
        stop_at = float(data.get("stopAt") if data.get("stopAt") is not None else 99.5)
    except (TypeError, ValueError):
        stop_at = 99.5
    return {
        "command": cmd,
        "target": target,
        "args": clean_args,
        "stopAt": max(50.0, min(100.0, stop_at)),
        "priority": priority,
    }


def save_config(
    command: str,
    target: str = "",
    args: list[str] | None = None,
    stop_at: float | None = None,
    priority: list[Any] | None = None,
) -> dict[str, Any]:
    DATA.mkdir(parents=True, exist_ok=True)
    prev = load_config()
    payload = {
        "command": str(command or "").strip(),
        "target": str(target or "").strip(),
        "args": [str(a) for a in (args or [])][:20],
        "stopAt": float(stop_at if stop_at is not None else prev.get("stopAt") or 99.5),
        "priority": priority if priority is not None else prev.get("priority") or [],
    }
    CONFIG_PATH.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    return payload


def _launch_ps1(script: Path, argv_tail: list[str], cwd: str) -> dict[str, Any]:
    argv = [
        "powershell",
        "-NoProfile",
        "-ExecutionPolicy",
        "Bypass",
        "-File",
        str(script),
        *argv_tail,
    ]
    try:
        proc = subprocess.Popen(  # noqa: S603
            argv,
            cwd=cwd,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            shell=False,
        )
    except OSError as exc:
        return {"ok": False, "error": str(exc), "command": str(script)}
    return {
        "ok": True,
        "skipped": False,
        "pid": proc.pid,
        "command": str(script),
    }


def run_configured(target_override: str | None = None) -> dict[str, Any]:
    cfg = load_config()
    raw_target = (target_override or cfg.get("target") or "").strip()
    if not raw_target:
        return {"ok": False, "error": "set a burn target folder, repo, or GitHub user/org first"}

    stop_at = float(cfg.get("stopAt") or 99.5)
    resolved = resolve_target(raw_target, cfg.get("priority"))
    if not resolved.get("ok"):
        return {
            "ok": False,
            "error": resolved.get("error") or "could not resolve target",
            "target": raw_target,
        }

    kind = resolved.get("kind") or "local"
    cmd = (cfg.get("command") or "").strip()
    desk_host = os.environ.get("CURSOR_USAGE_HOST", "127.0.0.1")
    desk_port = os.environ.get("CURSOR_USAGE_PORT", "8787")

    if kind == "github-owner":
        stack = [r for r in (resolved.get("repos") or []) if r.get("on")]
        if not stack:
            return {
                "ok": False,
                "error": "no repos enabled in the priority stack",
                "target": raw_target,
                "kind": kind,
            }
        pfile = write_priority_file(stack)
        if not cmd and DEFAULT_STACK_SOAK.exists():
            launched = _launch_ps1(
                DEFAULT_STACK_SOAK,
                [
                    "-PriorityFile",
                    str(pfile),
                    "-StopAt",
                    str(stop_at),
                    "-DeskHost",
                    desk_host,
                    "-DeskPort",
                    desk_port,
                ],
                str(ROOT),
            )
            launched.update(
                {
                    "target": raw_target,
                    "kind": kind,
                    "owner": resolved.get("owner"),
                    "repoCount": len(stack),
                    "mode": "github-stack-soak",
                    "priorityFile": str(pfile),
                }
            )
            return launched
        return {
            "ok": True,
            "skipped": True,
            "reason": "no command configured for owner stack",
            "target": raw_target,
            "kind": kind,
            "repoCount": len(stack),
            "priorityFile": str(pfile),
        }

    local_path = str(resolved.get("path") or "")
    issues = resolved.get("issues") or []
    slug = resolved.get("slug")

    if kind == "github":
        queue = write_queue(local_path, issues, slug)
    else:
        queue = None

    if not cmd and kind == "github" and DEFAULT_GITHUB_SOAK.exists():
        launched = _launch_ps1(
            DEFAULT_GITHUB_SOAK,
            [
                "-Target",
                local_path,
                "-Repo",
                str(slug or ""),
                "-StopAt",
                str(stop_at),
                "-DeskHost",
                desk_host,
                "-DeskPort",
                desk_port,
                "-MaxIssues",
                "50",
            ],
            local_path,
        )
        launched.update(
            {
                "target": raw_target,
                "localPath": local_path,
                "kind": kind,
                "slug": slug,
                "issueCount": len(issues),
                "queue": str(queue) if queue else None,
                "mode": "github-soak",
            }
        )
        return launched

    if not cmd:
        return {
            "ok": True,
            "skipped": True,
            "reason": "no command configured",
            "target": raw_target,
            "localPath": local_path,
            "kind": kind,
            "slug": slug,
            "issueCount": len(issues),
            "queue": str(queue) if queue else None,
        }

    path = Path(cmd)
    extra = [str(a) for a in cfg.get("args") or []]
    if path.suffix.lower() == ".ps1":
        argv_tail = [
            "-Target",
            local_path,
            "-StopAt",
            str(stop_at),
            *([ "-Repo", str(slug) ] if slug else []),
            *extra,
        ]
        launched = _launch_ps1(path, argv_tail, local_path or str(ROOT))
    elif path.exists():
        argv = [str(path), local_path, *extra]
        try:
            proc = subprocess.Popen(  # noqa: S603
                argv,
                cwd=local_path or str(ROOT),
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                shell=False,
            )
        except OSError as exc:
            return {"ok": False, "error": str(exc), "command": cmd, "target": raw_target}
        launched = {"ok": True, "skipped": False, "pid": proc.pid, "command": cmd}
    else:
        return {
            "ok": False,
            "error": "command path does not exist",
            "command": cmd,
            "target": raw_target,
        }

    launched.update(
        {
            "target": raw_target,
            "localPath": local_path,
            "kind": kind,
            "slug": slug,
            "issueCount": len(issues),
            "queue": str(queue) if queue else None,
        }
    )
    return launched


def prepare_repo_slug(slug: str) -> dict[str, Any]:
    """Clone + issue queue for one slug (used by stack soak)."""
    spec = parse_github_repo(slug)
    if not spec:
        return {"ok": False, "error": f"bad slug {slug}"}
    cloned = ensure_clone(spec)
    if not cloned.get("ok"):
        return cloned
    issues = list_open_issues(spec["slug"])
    queue = write_queue(cloned["path"], issues.get("issues") or [], spec["slug"])
    return {
        "ok": True,
        "path": cloned["path"],
        "slug": spec["slug"],
        "issues": issues.get("issues") or [],
        "queue": str(queue),
    }
