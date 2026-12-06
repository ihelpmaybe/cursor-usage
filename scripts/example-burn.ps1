# Example end-of-week soak runner. The desk passes -Target = the app folder you pointed at.
# Replace the body with your real AFK / agent burn loop for that repo.
param(
  [Parameter(Mandatory = $true)]
  [string]$Target
)

$ErrorActionPreference = "Stop"
if (-not (Test-Path -LiteralPath $Target)) {
  Write-Error "Burn target missing: $Target"
  exit 1
}

Write-Host "Soak start on: $Target"
Write-Host "Wire your burn loop here (Codex/Cursor AFK on this folder until usage nears the stop line)."
# Example only — does not spend usage by itself.
exit 0
