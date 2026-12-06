#!/usr/bin/env python3
"""Seed .cursor-usage/BURN-QUEUE.md on every active ihelpmaybe repo (skip sealed).

Uses GitHub Contents API — no full clones. Idempotent: skips if folder queue
already has open checkbox items.
"""
from __future__ import annotations

import base64
import json
import re
import subprocess
import sys
import urllib.error
import urllib.request

OWNER = "ihelpmaybe"
QUEUE_PATH = ".cursor-usage/BURN-QUEUE.md"
# Sealed — do not touch until operator reopens by name.
SKIP = {
    "washer-stamping-jig",
    "mhex",  # BLSX / BOE
}
OPEN_BOX = re.compile(r"^\s*-\s*\[\s*\]\s+")


def gh_json(args: list[str]) -> object:
    out = subprocess.check_output(["gh", *args], text=True)
    return json.loads(out) if out.strip() else None


def gh_api(method: str, path: str, body: dict | None = None) -> tuple[int, object]:
    cmd = ["gh", "api", "-X", method, path]
    if body is not None:
        cmd.extend(["--input", "-"])
        proc = subprocess.run(
            cmd,
            input=json.dumps(body),
            text=True,
            capture_output=True,
        )
    else:
        proc = subprocess.run(cmd, text=True, capture_output=True)
    raw = proc.stdout.strip()
    data: object = None
    if raw:
        try:
            data = json.loads(raw)
        except json.JSONDecodeError:
            data = raw
    return proc.returncode, data


def has_open_items(text: str) -> bool:
    return any(OPEN_BOX.match(line) for line in text.splitlines())


def get_file(repo: str, path: str) -> tuple[str | None, str | None]:
    """Return (content, sha) or (None, None) if missing."""
    code, data = gh_api("GET", f"repos/{OWNER}/{repo}/contents/{path}")
    if code != 0 or not isinstance(data, dict) or data.get("message") == "Not Found":
        return None, None
    content_b64 = data.get("content") or ""
    text = base64.b64decode(content_b64.replace("\n", "")).decode("utf-8")
    return text, data.get("sha")


def list_issues(repo: str, limit: int = 40) -> list[dict]:
    try:
        rows = gh_json(
            [
                "issue",
                "list",
                "--repo",
                f"{OWNER}/{repo}",
                "--state",
                "open",
                "--limit",
                str(limit),
                "--json",
                "number,title,url",
            ]
        )
    except subprocess.CalledProcessError:
        return []
    return list(rows or [])


def build_queue(repo: str) -> str:
    lines = [
        "# Burn queue",
        "",
        f"Repo: `{OWNER}/{repo}`",
        "",
        "Required by **cursor-usage** soak. Unchecked `- [ ]` lines are open work — top-down, one per pass.",
        "When done: check the box `- [x]`, commit, push. Optional `#123` closes that Issue.",
        "",
    ]
    issues = list_issues(repo)
    if issues:
        for item in issues:
            lines.append(f"- [ ] #{item['number']} — {item['title']}")
            if item.get("url"):
                lines.append(f"  - {item['url']}")
    else:
        lines.append(
            "- [ ] Add the first real soak task for this repo "
            "(path + one sentence)"
        )
    return "\n".join(lines) + "\n"


def put_file(repo: str, path: str, content: str, sha: str | None, message: str) -> bool:
    body: dict = {
        "message": message,
        "content": base64.b64encode(content.encode("utf-8")).decode("ascii"),
        "branch": None,  # filled below
    }
    # resolve default branch
    code, meta = gh_api("GET", f"repos/{OWNER}/{repo}")
    if code != 0 or not isinstance(meta, dict):
        print(f"FAIL {repo}: cannot read repo meta", file=sys.stderr)
        return False
    branch = (meta.get("default_branch") or "main")
    body["branch"] = branch
    if sha:
        body["sha"] = sha
    code, data = gh_api("PUT", f"repos/{OWNER}/{repo}/contents/{path}", body)
    if code != 0:
        print(f"FAIL {repo}: put {path} -> {data}", file=sys.stderr)
        return False
    return True


def main() -> int:
    rows = gh_json(
        [
            "repo",
            "list",
            OWNER,
            "--limit",
            "200",
            "--json",
            "name,isArchived,isFork",
        ]
    )
    assert isinstance(rows, list)
    ok = skip = fail = 0
    for r in rows:
        name = r["name"]
        if r.get("isArchived") or r.get("isFork"):
            continue
        if name in SKIP:
            print(f"SKIP sealed {name}")
            skip += 1
            continue

        existing, sha = get_file(name, QUEUE_PATH)
        if existing and has_open_items(existing):
            print(f"KEEP {name} (open items already)")
            skip += 1
            continue

        # Prefer not to clobber a finished-only queue unless empty of open items —
        # still refresh stub if no open boxes.
        content = build_queue(name)
        msg = (
            f"Add {QUEUE_PATH} for cursor-usage soak."
            if not existing
            else f"Refresh {QUEUE_PATH} open soak items."
        )
        if put_file(name, QUEUE_PATH, content, sha, msg):
            print(f"OK {name}")
            ok += 1
        else:
            fail += 1

    print(f"done ok={ok} skip={skip} fail={fail}")
    return 1 if fail else 0


if __name__ == "__main__":
    raise SystemExit(main())
