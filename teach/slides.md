# Cursor weekly usage

## What it is
A local desk for Cursor’s weekly included usage — pace the week, then soak what’s left before reset.

## Start
Clone → `pip install -r requirements.txt` → `.\start.ps1` → open the printed URL in a dark browser tab.

## Sync
Sync pulls used % and reset time. If Sync fails, type Used % and Reset yourself.

## Pace
Even pace = 100 ÷ week days. The desk shows whether you’re under, on, or over that mark.

## Burn tasks
List work with an estimated % cost. Mark **loop** for repeatable soak work; **once** for one-offs.

## Arm end burn
Set Stop at % (default 99). **Arm end burn** waits for the last Burn-window hours, then plans a soak task. **Burn now** starts immediately.

## Optional script
Path to your own `.ps1` / exe. Runs once when soak starts. Leave blank for plan-only.

## Privacy
Loopback by default. No email in API payloads. Don’t commit `data/` snapshots.
