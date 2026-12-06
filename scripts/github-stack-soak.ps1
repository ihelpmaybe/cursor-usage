# Walk a priority stack of GitHub repos; for each, soak open Issues then push.
# Desk writes data/burn-priority.json and launches this when target is a user/org.
param(
  [Parameter(Mandatory = $true)]
  [string]$PriorityFile,
  [double]$StopAt = 99.5,
  [string]$DeskHost = "127.0.0.1",
  [string]$DeskPort = "8787",
  [string]$AgentCmd = "codex",
  [int]$MaxIssues = 8
)

$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent (Split-Path -Parent $MyInvocation.MyCommand.Path)
$Soak = Join-Path $Root "scripts\github-soak.ps1"
$Prepare = Join-Path $Root "scripts\prepare_repo.py"

if (-not (Test-Path -LiteralPath $PriorityFile)) {
  Write-Error "Priority file missing: $PriorityFile"
  exit 1
}
if (-not (Test-Path -LiteralPath $Soak)) {
  Write-Error "Missing github-soak.ps1"
  exit 1
}
if (-not (Test-Path -LiteralPath $Prepare)) {
  Write-Error "Missing prepare_repo.py"
  exit 1
}

$desk = "http://${DeskHost}:${DeskPort}"
function Get-CursorUsed {
  try {
    $u = Invoke-RestMethod -Uri "$desk/api/usage" -TimeoutSec 20
    if ($u.ok -and $null -ne $u.usedPercent) { return [double]$u.usedPercent }
  } catch { }
  return $null
}

$doc = Get-Content -LiteralPath $PriorityFile -Raw | ConvertFrom-Json
$repos = @($doc.repos)
if (-not $repos -or $repos.Count -eq 0) {
  Write-Error "Priority stack empty"
  exit 1
}

Write-Host ("Stack soak: {0} repos, stopAt={1}" -f $repos.Count, $StopAt)

$i = 0
foreach ($slug in $repos) {
  $i++
  $used = Get-CursorUsed
  if ($used -ne $null -and $used -ge $StopAt) {
    Write-Host ("Stop line at {0}% before {1} — done." -f $used, $slug)
    exit 0
  }

  Write-Host ("[{0}/{1}] Preparing {2}" -f $i, $repos.Count, $slug)
  $prepJson = python $Prepare $slug
  if (-not $prepJson) {
    Write-Warning "Prepare failed for $slug"
    continue
  }
  $prep = $prepJson | ConvertFrom-Json
  if (-not $prep.ok) {
    Write-Warning ("Skip {0}: {1}" -f $slug, $prep.error)
    continue
  }

  Write-Host ("Soaking {0} at {1}" -f $slug, $prep.path)
  & $Soak -Target $prep.path -Repo $slug -StopAt $StopAt -DeskHost $DeskHost -DeskPort $DeskPort -AgentCmd $AgentCmd -MaxIssues $MaxIssues
}

$used = Get-CursorUsed
Write-Host ("Stack soak finished. used={0}" -f $used)
exit 0
