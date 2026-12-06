# Cursor weekly usage

Local desk for Cursor’s included weekly usage: sync percent and reset time, pace the week, and arm an end-of-cycle burn so leftover allowance does not expire unused.

**Not financial advice. Not affiliated with Cursor / Anysphere.** Runs on your machine only. Your Cursor session stays local.

## Requirements

- Windows (token read uses the Cursor desktop auth store)
- Python 3.10+
- Cursor desktop signed in (for Sync)

## Quick start

```powershell
cd cursor-usage
python -m pip install -r requirements.txt
powershell -NoProfile -ExecutionPolicy Bypass -File .\start.ps1
```

Open the URL printed by `start.ps1` in a normal dark browser tab (do not use Cursor Simple Browser if white flashes bother you).

Defaults bind to `127.0.0.1` and port `8787`. Override anytime:

```powershell
$env:CURSOR_USAGE_HOST = "127.0.0.1"
$env:CURSOR_USAGE_PORT = "9000"
powershell -File .\start.ps1
```

## What it does

1. **Sync** — reads weekly used % and cycle end from Cursor’s local/API path (no credentials leave this PC in API responses).
2. **Pace** — even-week target vs actual; day wheels for the billing week.
3. **Point a burn target** — local folder, one `owner/repo`, **or a whole GitHub user/org** (e.g. `ihelpmaybe`).
4. **User/org targets** — lists repos into a **priority stack** (toggle + ↑↓). Soak walks enabled repos top-down.
5. **Single-repo / stack soaks** — clones into `data/worktrees/`. **Required todo folder/file:** `.cursor-usage/BURN-QUEUE.md` (unchecked `- [ ]` lines; root `BURN-QUEUE.md` still honored). See `BURN-QUEUE.example.md`. Seed all org repos with `scripts/seed-org-burn-queues.py`. If missing, soak seeds once from open Issues; after that the file is the source of truth (not overwritten). Works top-down, checks boxes, **commits + pushes** before the stop %. Needs `gh` auth + push rights.
6. **Arm end burn** — cruise the week; Sync already knows cycle end; soak window sizes to leftover %. **Burn now** skips the wait.
7. **Burn tasks** — optional checklist only; GitHub soak is driven by the stack / Issues.

Reset time comes from Sync. Manual reset override lives under Call → Manual calibration only if Sync fails.

**Agent chain:** GitHub soak tries **Codex** (`codex exec`) first, then falls back to **Cursor Agent CLI** (`agent -p --force`) when Codex hits a usage/rate limit or exits non-zero. Cursor Ultra weekly % only moves on the Cursor leg. Install the Agent CLI (`agent` on PATH / `~/.local/bin`) so the fallback can fire. Override primary with a custom burn command, or pass `-NoCursorFallback`.

## Manual mode

If Sync fails (encrypted token, etc.), enter **Used %** and **Reset (local)** under Call → Manual calibration / face reset field. The desk still paces and arms burns.

## Privacy

- Loopback by default.
- Usage API responses strip account email.
- `data/` snapshots, tasks, ledger, and burn-config are gitignored — do not commit them.
- Optional burn script is a path you configure; never paste tokens into that field.
- The shared ihelpmaybe footer (tip jar · Hub · Surveys · Socials · X) loads from `ihelpmaybe.github.io` when you’re online and records a visit under site slug `cursor-usage`.

## Health

`GET /api/health` → `{ "ok": true, "service": "cursor-usage", "port": <bound> }`

## Teach

See [teach/COURSE.md](teach/COURSE.md).

## License

MIT — see [LICENSE](LICENSE).
