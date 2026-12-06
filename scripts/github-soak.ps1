# GitHub soak runner — open Issues are the todo list; work + push before stop %.
# Desk launches this when Burn target is a GitHub URL/repo and no custom command is set.
# Agent chain (default): Codex first, then Cursor Agent CLI — burn both quotas.
# Override primary with -AgentCmd. Disable fallback with -NoCursorFallback.
param(
  [Parameter(Mandatory = $true)]
  [string]$Target,
  [string]$Repo = "",
  [double]$StopAt = 99.5,
  [string]$DeskHost = "127.0.0.1",
  [string]$DeskPort = "8787",
  [string]$AgentCmd = "codex",
  [string]$CursorAgentCmd = "",
  [switch]$NoCursorFallback,
  [int]$MaxIssues = 50,
  [int]$PollSeconds = 20
)

$ErrorActionPreference = "Stop"
if (-not (Test-Path -LiteralPath $Target)) {
  Write-Error "Local clone missing: $Target"
  exit 1
}

Set-Location -LiteralPath $Target
$Desk = "http://${DeskHost}:${DeskPort}"
$script:SkipCodex = $false
$script:CursorAgentPath = $null

function Get-CursorUsed {
  try {
    $u = Invoke-RestMethod -Uri "$Desk/api/usage" -TimeoutSec 20
    if ($u.ok -and $null -ne $u.usedPercent) { return [double]$u.usedPercent }
  } catch { }
  return $null
}

function Push-Safe {
  param([string]$Message)
  git add -A 2>$null | Out-Null
  $pending = git status --porcelain
  if (-not $pending) {
    Write-Host "No local changes to commit."
    return
  }
  git commit -m $Message 2>&1 | Out-Null
  $pushOut = git push 2>&1
  if ($LASTEXITCODE -ne 0) {
    Write-Warning ("git push failed (auth/remote): {0}" -f ($pushOut | Out-String).Trim())
  } else {
    Write-Host "Pushed: $Message"
  }
}

function Test-UsageLimitText {
  param([string]$Text)
  if (-not $Text) { return $false }
  return [bool]($Text -match '(?i)usage limit|rate limit|hit your limit|try again at|quota|out of (credits|usage)|usage.?exhausted')
}

function Resolve-CursorAgent {
  if ($script:CursorAgentPath) { return $script:CursorAgentPath }
  $candidates = @()
  if ($CursorAgentCmd) { $candidates += $CursorAgentCmd }
  $candidates += @(
    "agent",
    "cursor-agent",
    (Join-Path $env:USERPROFILE ".local\bin\agent.exe"),
    (Join-Path $env:USERPROFILE ".local\bin\agent.cmd"),
    (Join-Path $env:USERPROFILE ".local\bin\agent"),
    (Join-Path $env:USERPROFILE ".local\bin\cursor-agent.exe"),
    (Join-Path $env:USERPROFILE ".local\bin\cursor-agent.cmd"),
    (Join-Path $env:USERPROFILE ".local\bin\cursor-agent"),
    (Join-Path $env:LOCALAPPDATA "cursor-agent\agent.cmd"),
    (Join-Path $env:LOCALAPPDATA "cursor-agent\agent.exe"),
    (Join-Path $env:LOCALAPPDATA "cursor-agent\cursor-agent.cmd"),
    (Join-Path $env:LOCALAPPDATA "cursor-agent\cursor-agent.exe")
  )
  foreach ($c in $candidates) {
    if (-not $c) { continue }
    if (Test-Path -LiteralPath $c) {
      $script:CursorAgentPath = (Resolve-Path -LiteralPath $c).Path
      return $script:CursorAgentPath
    }
    $cmd = Get-Command $c -ErrorAction SilentlyContinue
    if ($cmd -and $cmd.Source) {
      $script:CursorAgentPath = $cmd.Source
      return $script:CursorAgentPath
    }
  }
  return $null
}

function Invoke-CursorAgent {
  param([string]$Prompt)
  $agent = Resolve-CursorAgent
  if (-not $agent) {
    Write-Warning "Cursor Agent CLI not found (expected `agent` / `cursor-agent` under PATH or ~/.local/bin). Install Cursor Agent CLI to burn Cursor weekly usage after Codex."
    return $false
  }
  Write-Host ("Cursor agent: {0}" -f $agent)
  # Headless edit mode — burns the same Ultra weekly pool as the IDE agent.
  $args = @(
    "-p", $Prompt,
    "--force",
    "--trust",
    "--workspace", $Target,
    "--output-format", "text"
  )
  & $agent @args 2>&1 | ForEach-Object { Write-Host $_ }
  return ($LASTEXITCODE -eq 0)
}

function Invoke-SoakAgent {
  param([string]$Prompt)

  if (-not $script:SkipCodex) {
    Write-Host ("Agent try: Codex ({0})" -f $AgentCmd)
    $outLines = New-Object System.Collections.Generic.List[string]
    try {
      & $AgentCmd exec --skip-git-repo-check $Prompt 2>&1 | ForEach-Object {
        $line = "$_"
        [void]$outLines.Add($line)
        Write-Host $line
      }
      $code = $LASTEXITCODE
    } catch {
      $code = 1
      [void]$outLines.Add("$_")
      Write-Warning $_
    }
    $joined = ($outLines -join "`n")
    if (Test-UsageLimitText $joined) {
      Write-Warning "Codex usage limited — switching remaining soak to Cursor Agent."
      $script:SkipCodex = $true
    } elseif ($code -eq 0) {
      return "codex"
    } else {
      Write-Warning ("Codex exit {0} — Cursor Agent for this issue, then Codex again next." -f $code)
    }
  }

  if ($NoCursorFallback) {
    Write-Warning "Cursor fallback disabled (-NoCursorFallback)."
    return $null
  }

  Write-Host "Agent try: Cursor"
  if (Invoke-CursorAgent -Prompt $Prompt) { return "cursor" }
  return $null
}

$used = Get-CursorUsed
Write-Host ("Soak start target={0} repo={1} stopAt={2} used={3}" -f $Target, $Repo, $StopAt, $used)
Write-Host ("Agent chain: Codex → Cursor (skipCodex={0})" -f $script:SkipCodex)

if ($used -ne $null -and $used -ge $StopAt) {
  Write-Host "Already at/above stop line — push any pending work and exit."
  Push-Safe "chore: soak stop-line flush"
  exit 0
}

$issueArgs = @("issue", "list", "--state", "open", "--limit", "$MaxIssues", "--json", "number,title,url")
if ($Repo) { $issueArgs = @("issue", "list", "--repo", $Repo, "--state", "open", "--limit", "$MaxIssues", "--json", "number,title,url") }

$raw = & gh @issueArgs 2>$null
if ($LASTEXITCODE -ne 0 -or -not $raw) {
  Write-Warning "Could not list Issues via gh. Falling back to BURN-QUEUE.md / freeform soak."
  $issues = @()
} else {
  $issues = $raw | ConvertFrom-Json
}

if (-not $issues -or $issues.Count -eq 0) {
  $Prompt = @"
GitHub soak on this repo. No open Issues found.

Read BURN-QUEUE.md if present. Ship the highest-ROI unfinished work you can find.
Keep diffs small. Commit when a slice is done. Do not invent unrelated apps.
"@
  [void](Invoke-SoakAgent -Prompt $Prompt)
  Push-Safe "chore: soak pass (no open issues)"
} else {
  $i = 0
  foreach ($issue in $issues) {
    $i++
    $used = Get-CursorUsed
    if ($used -ne $null -and $used -ge $StopAt) {
      Write-Host ("Stop line hit at {0}% before issue #{1} — pushing and exiting." -f $used, $issue.number)
      Push-Safe "chore: soak stop before #$($issue.number)"
      exit 0
    }

    $Prompt = @"
GitHub soak — work open Issue #$($issue.number): $($issue.title)
URL: $($issue.url)

Do the smallest real shippable slice for this issue in this repo.
Prefer existing patterns. Typecheck/build if the repo has them.
Commit when the slice is done. Close the Issue when the slice is done.
Do not open browsers. Do not touch unrelated repos.
"@
    Write-Host ("[{0}/{1}] Issue #{2} — {3}" -f $i, $issues.Count, $issue.number, $issue.title)
    $who = Invoke-SoakAgent -Prompt $Prompt
    if ($who) {
      Write-Host ("Slice engine: {0}" -f $who)
    } else {
      Write-Warning "Both Codex and Cursor agents failed/unavailable for this issue — continuing."
    }
    Push-Safe "soak: issue #$($issue.number) $($issue.title)"

    $used = Get-CursorUsed
    if ($used -ne $null -and $used -ge $StopAt) {
      Write-Host ("Stop line hit at {0}% after issue #{1}." -f $used, $issue.number)
      Push-Safe "chore: soak stop after #$($issue.number)"
      exit 0
    }
    Start-Sleep -Seconds 2
  }
}

Push-Safe "chore: soak final push"
$used = Get-CursorUsed
Write-Host ("Soak done. used={0} stopAt={1} skipCodex={2}" -f $used, $StopAt, $script:SkipCodex)
exit 0
