# Thin wrapper — real decrypt + sync lives in server.py
# Usage: ensure desk is up, then this just prints /api/usage
$ErrorActionPreference = "Stop"
if (-not $env:CURSOR_USAGE_HOST) { $env:CURSOR_USAGE_HOST = "127.0.0.1" }
if (-not $env:CURSOR_USAGE_PORT) { $env:CURSOR_USAGE_PORT = "8787" }
$Base = "http://$($env:CURSOR_USAGE_HOST):$($env:CURSOR_USAGE_PORT)"
try {
  Invoke-RestMethod -Uri "$Base/api/usage" -TimeoutSec 30 | ConvertTo-Json -Depth 6
} catch {
  Write-Host "Start the desk first: powershell -File .\start.ps1"
  throw
}
