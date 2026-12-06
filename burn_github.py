"""Resolve GitHub burn targets → local clone + Issues / repo stacks (wraps gh/git)."""
from __future__ import annotations

import json
import re
import subprocess
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "data"
WORKTREES = DATA / "worktrees"

_GITHUB_RE = re.compile(
    r"^(?:https?://)?(?:www\.)?github\.com[/:](?P<owner>[^/\s]+)[/](?P<repo>[^/\s#?]+?)(?:\.git)?/?$",
    re.I,
)
_SSH_RE = re.compile(
    r"^git@github\.com:(?P<owner>[^/\s]+)/(?P<repo>[^/\s#?]+?)(?:\.git)?$",
    re.I,
)
_OWNER_REPO_RE = re.compile(r"^(?P<owner>[A-Za-z0-9_.-]+)/(?P<repo>[A-Za-z0-9_.-]+)$")
_OWNER_ONLY_RE = re.compile(
    r"^(?:https?://)?(?:www\.)?github\.com[/:]?(?P<owner>[A-Za-z0-9_.-]+)/?$",
    re.I,
)
_OWNER_BARE_RE = re.compile(r"^(?P<owner>[A-Za-z0-9_.-]+)$")


def parse_github_repo(raw: str) -> dict[str, str] | None:
    text = (raw or "").strip()
    if not text:
        return None
    for rx in (_GITHUB_RE, _SSH_RE, _OWNER_REPO_RE):
        m = rx.match(text)
        if m:
            repo = m.group("repo")
            if repo.endswith(".git"):
                repo = repo[:-4]
            return {
                "owner": m.group("owner"),
                "repo": repo,
                "slug": f"{m.group('owner')}/{repo}",
                "https": f"https://github.com/{m.group('owner')}/{repo}.git",
            }
    try:
        u = urlparse(text if "://" in text else f"https://{text}")
        if "github.com" in (u.netloc or "").lower():
            parts = [p for p in (u.path or "").split("/") if p]
            if len(parts) >= 2:
                repo = parts[1][:-4] if parts[1].endswith(".git") else parts[1]
                return {
                    "owner": parts[0],
                    "repo": repo,
                    "slug": f"{parts[0]}/{repo}",
                    "https": f"https://github.com/{parts[0]}/{repo}.git",
                }
    except Exception:
        return None
    return None


def parse_github_owner(raw: str) -> str | None:
    """User/org only — not a single repo, not a local path."""
    text = (raw or "").strip().rstrip("/")
    if not text or "\\" in text or (len(text) >= 2 and text[1] == ":"):
        return None
    if parse_github_repo(text):
        return None
    for rx in (_OWNER_ONLY_RE, _OWNER_BARE_RE):
        m = rx.match(text)
        if m:
            owner = m.group("owner")
            # Avoid treating random words with dots oddly; allow hyphens/underscores.
            if owner.lower() in {"http", "https", "www", "github.com"}:
                return None
            return owner
    return None


def parse_github_target(raw: str) -> dict[str, str] | None:
    return parse_github_repo(raw)


def is_github_target(raw: str) -> bool:
    return parse_github_repo(raw) is not None or parse_github_owner(raw) is not None


def _run(argv: list[str], cwd: Path | None = None) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        argv,
        cwd=str(cwd) if cwd else None,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
        shell=False,
    )


def ensure_clone(spec: dict[str, str]) -> dict[str, Any]:
    WORKTREES.mkdir(parents=True, exist_ok=True)
    dest = WORKTREES / f"{spec['owner']}__{spec['repo']}"
    if dest.is_dir() and (dest / ".git").exists():
        pull = _run(["git", "-C", str(dest), "pull", "--ff-only"])
        return {
            "ok": True,
            "path": str(dest),
            "slug": spec["slug"],
            "pulled": pull.returncode == 0,
            "pull_err": (pull.stderr or pull.stdout or "").strip()[:400],
        }
    clone = _run(["git", "clone", "--depth", "1", spec["https"], str(dest)])
    if clone.returncode != 0:
        return {
            "ok": False,
            "error": (clone.stderr or clone.stdout or "git clone failed").strip()[:600],
            "slug": spec["slug"],
        }
    return {"ok": True, "path": str(dest), "slug": spec["slug"], "pulled": False, "cloned": True}


def list_open_issues(slug: str, limit: int = 20) -> dict[str, Any]:
    proc = _run(
        [
            "gh",
            "issue",
            "list",
            "--repo",
            slug,
            "--state",
            "open",
            "--limit",
            str(max(1, min(limit, 50))),
            "--json",
            "number,title,url,labels",
        ]
    )
    if proc.returncode != 0:
        return {
            "ok": False,
            "error": (proc.stderr or proc.stdout or "gh issue list failed").strip()[:600],
            "issues": [],
        }
    try:
        issues = json.loads(proc.stdout or "[]")
    except json.JSONDecodeError:
        return {"ok": False, "error": "gh returned non-JSON", "issues": []}
    clean = []
    for item in issues if isinstance(issues, list) else []:
        if not isinstance(item, dict):
            continue
        labels = item.get("labels") or []
        label_names = [str(x.get("name") or "") for x in labels if isinstance(x, dict)]
        clean.append(
            {
                "number": int(item.get("number") or 0),
                "title": str(item.get("title") or "").strip()[:200],
                "url": str(item.get("url") or ""),
                "labels": label_names,
            }
        )
    return {"ok": True, "issues": clean, "count": len(clean)}


def list_owner_repos(owner: str, limit: int = 60) -> dict[str, Any]:
    proc = _run(
        [
            "gh",
            "repo",
            "list",
            owner,
            "--limit",
            str(max(1, min(limit, 100))),
            "--json",
            "name,nameWithOwner,description,isPrivate,isArchived,updatedAt,url",
        ]
    )
    if proc.returncode != 0:
        return {
            "ok": False,
            "error": (proc.stderr or proc.stdout or "gh repo list failed").strip()[:600],
            "repos": [],
        }
    try:
        rows = json.loads(proc.stdout or "[]")
    except json.JSONDecodeError:
        return {"ok": False, "error": "gh returned non-JSON", "repos": []}
    repos = []
    for row in rows if isinstance(rows, list) else []:
        if not isinstance(row, dict):
            continue
        if row.get("isArchived"):
            continue
        slug = str(row.get("nameWithOwner") or f"{owner}/{row.get('name') or ''}").strip()
        if "/" not in slug:
            continue
        repos.append(
            {
                "slug": slug,
                "name": str(row.get("name") or slug.split("/")[-1]),
                "description": str(row.get("description") or "")[:160],
                "private": bool(row.get("isPrivate")),
                "url": str(row.get("url") or ""),
                "updatedAt": str(row.get("updatedAt") or ""),
            }
        )
    return {"ok": True, "repos": repos, "count": len(repos)}


def merge_priority(
    discovered: list[dict[str, Any]],
    saved: list[Any] | None,
) -> list[dict[str, Any]]:
    """Keep saved order/on flags; append new repos at the end (on by default)."""
    by_slug = {r["slug"]: dict(r) for r in discovered}
    out: list[dict[str, Any]] = []
    seen: set[str] = set()
    for item in saved or []:
        if isinstance(item, str):
            slug, on = item, True
        elif isinstance(item, dict):
            slug = str(item.get("slug") or "").strip()
            on = bool(item.get("on", True))
        else:
            continue
        if not slug or slug in seen:
            continue
        base = by_slug.get(slug) or {"slug": slug, "name": slug.split("/")[-1], "description": ""}
        row = dict(base)
        row["on"] = on
        out.append(row)
        seen.add(slug)
    for repo in discovered:
        slug = repo["slug"]
        if slug in seen:
            continue
        row = dict(repo)
        row["on"] = True
        out.append(row)
        seen.add(slug)
    return out


def resolve_target(raw: str, saved_priority: list[Any] | None = None) -> dict[str, Any]:
    """Local path, single GitHub repo, or GitHub user/org → repo priority stack."""
    text = (raw or "").strip()
    if not text:
        return {"ok": False, "error": "empty target"}

    # Local folder wins if it exists on disk.
    path = Path(text)
    if path.exists() and path.is_dir():
        return {
            "ok": True,
            "kind": "local",
            "path": str(path.resolve()),
            "slug": None,
            "issues": [],
            "repos": [],
        }

    owner = parse_github_owner(text)
    if owner:
        listed = list_owner_repos(owner)
        if not listed.get("ok"):
            return {
                "ok": False,
                "kind": "github-owner",
                "owner": owner,
                "error": listed.get("error") or "could not list repos",
                "repos": [],
            }
        stack = merge_priority(listed.get("repos") or [], saved_priority)
        on_count = sum(1 for r in stack if r.get("on"))
        return {
            "ok": True,
            "kind": "github-owner",
            "owner": owner,
            "path": None,
            "slug": None,
            "repos": stack,
            "repo_count": len(stack),
            "enabled_count": on_count,
            "issues": [],
            "issue_count": 0,
        }

    spec = parse_github_repo(text)
    if not spec:
        return {"ok": False, "error": "target is not a local folder, GitHub repo, or GitHub user/org"}

    cloned = ensure_clone(spec)
    if not cloned.get("ok"):
        return {**cloned, "kind": "github"}
    issues = list_open_issues(spec["slug"])
    return {
        "ok": True,
        "kind": "github",
        "path": cloned["path"],
        "slug": spec["slug"],
        "issues": issues.get("issues") or [],
        "issue_count": len(issues.get("issues") or []),
        "issues_ok": bool(issues.get("ok")),
        "issues_error": issues.get("error"),
        "pulled": cloned.get("pulled"),
        "cloned": cloned.get("cloned"),
        "repos": [
            {
                "slug": spec["slug"],
                "name": spec["repo"],
                "description": "",
                "on": True,
            }
        ],
    }


_OPEN_BOX = re.compile(r"^\s*-\s*\[\s*\]\s+")


def queue_has_open_items(path: Path) -> bool:
    if not path.is_file():
        return False
    try:
        text = path.read_text(encoding="utf-8")
    except OSError:
        return False
    return any(_OPEN_BOX.match(line) for line in text.splitlines())


def resolve_queue_path(local_path: str | Path) -> Path:
    """Prefer `.cursor-usage/BURN-QUEUE.md`, then root `BURN-QUEUE.md`."""
    root = Path(local_path)
    preferred = root / ".cursor-usage" / "BURN-QUEUE.md"
    legacy = root / "BURN-QUEUE.md"
    if queue_has_open_items(preferred):
        return preferred
    if queue_has_open_items(legacy):
        return legacy
    if preferred.is_file():
        return preferred
    if legacy.is_file():
        return legacy
    return preferred


def write_queue(local_path: str, issues: list[dict[str, Any]], slug: str | None) -> Path:
    """Ensure burn queue exists. Never overwrite a hand-authored open queue."""
    root = Path(local_path)
    out = resolve_queue_path(root)
    if queue_has_open_items(out):
        return out

    out.parent.mkdir(parents=True, exist_ok=True)
    lines = [
        f"# Burn queue — {slug or root.name}",
        "",
        "Required soak todo list under `.cursor-usage/`. Unchecked `- [ ]` lines are work — top-down, one per pass.",
        "When a slice is done: check the box `- [x]`, commit, push before the stop line.",
        "See BURN-QUEUE.example.md in cursor-usage for the contract.",
        "",
    ]
    if not issues:
        lines.append(
            "- [ ] Add the first real soak task for this repo (path + one sentence)"
        )
    else:
        for item in issues:
            labels = ", ".join(item.get("labels") or []) or "none"
            lines.append(
                f"- [ ] #{item['number']} — {item['title']} (labels: {labels})"
            )
            if item.get("url"):
                lines.append(f"  - {item['url']}")
    out.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return out


def write_priority_file(stack: list[dict[str, Any]]) -> Path:
    DATA.mkdir(parents=True, exist_ok=True)
    path = DATA / "burn-priority.json"
    enabled = [r["slug"] for r in stack if r.get("on") and r.get("slug")]
    path.write_text(json.dumps({"repos": enabled}, indent=2), encoding="utf-8")
    return path
