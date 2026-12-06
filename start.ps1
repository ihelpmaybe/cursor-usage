# Cursor weekly usage desk — local bind (defaults 127.0.0.1:8787; override via env).
# Does not open a browser. Curl or use an already-open dark tab.
param(
  [switch]$NoStart
)

$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $Root

if (-not $env:CURSOR_USAGE_HOST) { $env:CURSOR_USAGE_HOST = "127.0.0.1" }
if (-not $env:CURSOR_USAGE_PORT) { $env:CURSOR_USAGE_PORT = "8787" }
$HostName = $env:CURSOR_USAGE_HOST
$Port = [int]$env:CURSOR_USAGE_PORT
$Base = "http://${HostName}:${Port}"

$listening = Get-NetTCPConnection -LocalPort $Port -State Listen -ErrorAction SilentlyContinue
if (-not $listening) {
  Start-Process -WindowStyle Minimized -FilePath "python" -ArgumentList @("`"$Root\server.py`"") -WorkingDirectory $Root
  Start-Sleep -Seconds 1
}

try {
  $health = Invoke-RestMethod -Uri "$Base/api/health" -TimeoutSec 3
  Write-Host "OK $($health.service) v$($health.version) on ${HostName}:$Port — open $Base/ yourself (dark tab)."
} catch {
  Write-Host "Server may still be starting. Target: $Base/"
}

if (-not $NoStart) {
  try {
    $u = Invoke-RestMethod -Uri "$Base/api/usage" -TimeoutSec 25
    if ($u.ok) {
      Write-Host ("usage={0:N1}% reset={1}" -f $u.usedPercent, $u.cycleEnd)
    } else {
      Write-Host "usage sync: $($u.error)"
    }
  } catch {
    Write-Host "usage sync request failed (UI still works with manual entry)."
  }
}
