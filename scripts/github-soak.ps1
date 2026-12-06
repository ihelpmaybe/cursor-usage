# GitHub soak runner — BURN-QUEUE.md is the required todo list; work + push before stop %.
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

function Resolve-QueuePath {
  $candidates = @(
    (Join-Path $Target ".cursor-usage\BURN-QUEUE.md"),
    (Join-Path $Target "BURN-QUEUE.md")
  )
  foreach ($p in $candidates) {
    if (Test-Path -LiteralPath $p) {
      $open = @(Get-OpenQueueItems -Path $p)
      if ($open.Count -gt 0) { return $p }
    }
  }
  foreach ($p in $candidates) {
    if (Test-Path -LiteralPath $p) { return $p }
  }
  return (Join-Path $Target ".cursor-usage\BURN-QUEUE.md")
}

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
    Write-Warning "Cursor Agent CLI not found (expected agent / cursor-agent). Install Cursor Agent CLI to burn Cursor weekly usage after Codex."
    return $false
  }
  Write-Host ("Cursor agent: {0}" -f $agent)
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

function Get-OpenQueueItems {
  param([string]$Path)
  if (-not (Test-Path -LiteralPath $Path)) { return @() }
  $items = @()
  $lineNo = 0
  foreach ($line in Get-Content -LiteralPath $Path) {
    $lineNo++
    if ($line -match '^\s*-\s*\[\s*\]\s+(.+)$') {
      $text = $Matches[1].Trim()
      $issue = $null
      if ($text -match '#(\d+)') { $issue = [int]$Matches[1] }
      $items += [pscustomobject]@{
        Line = $lineNo
        Text = $text
        Issue = $issue
        Raw = $line
      }
    }
  }
  return $items
}

function Set-QueueItemDone {
  param(
    [string]$Path,
    [int]$Line,
    [string]$RawOpen
  )
  if (-not (Test-Path -LiteralPath $Path)) { return $false }
  $lines = Get-Content -LiteralPath $Path
  $idx = $Line - 1
  if ($idx -lt 0 -or $idx -ge $lines.Count) { return $false }
  if ($lines[$idx] -ne $RawOpen) {
    # Line drifted; search by raw open text once.
    $found = $false
    for ($i = 0; $i -lt $lines.Count; $i++) {
      if ($lines[$i] -eq $RawOpen) {
        $idx = $i
        $found = $true
        break
      }
    }
    if (-not $found) { return $false }
  }
  $lines[$idx] = ($RawOpen -replace '\[\s*\]', '[x]')
  Set-Content -LiteralPath $Path -Value $lines -Encoding utf8
  return $true
}

function Ensure-BurnQueue {
  param([string]$Path)
  if (Test-Path -LiteralPath $Path) {
    $open = @(Get-OpenQueueItems -Path $Path)
    if ($open.Count -gt 0) { return $open }
  }

  Write-Host "Burn queue missing or empty — seeding once from open GitHub Issues (if any)."
  $issueArgs = @("issue", "list", "--state", "open", "--limit", "$MaxIssues", "--json", "number,title,url")
  if ($Repo) {
    $issueArgs = @("issue", "list", "--repo", $Repo, "--state", "open", "--limit", "$MaxIssues", "--json", "number,title,url")
  }
  $raw = & gh @issueArgs 2>$null
  $issues = @()
  if ($LASTEXITCODE -eq 0 -and $raw) {
    $issues = @($raw | ConvertFrom-Json)
  }

  $dir = Split-Path -Parent $Path
  if ($dir -and -not (Test-Path -LiteralPath $dir)) {
    New-Item -ItemType Directory -Path $dir -Force | Out-Null
  }

  $lines = New-Object System.Collections.Generic.List[string]
  [void]$lines.Add("# Burn queue")
  [void]$lines.Add("")
  [void]$lines.Add("Required soak todo list under `.cursor-usage/`. Unchecked `- [ ]` lines are work — top-down, one per pass.")
  [void]$lines.Add("When a slice is done: check the box `- [x]`, commit, push before the stop line.")
  [void]$lines.Add("")
  if ($issues.Count -eq 0) {
    [void]$lines.Add("- [ ] Add the first real soak task for this repo (path + one sentence)")
  } else {
    foreach ($issue in $issues) {
      [void]$lines.Add(("- [ ] #{0} — {1}" -f $issue.number, $issue.title))
      if ($issue.url) { [void]$lines.Add(("  - {0}" -f $issue.url)) }
    }
  }
  Set-Content -LiteralPath $Path -Value $lines -Encoding utf8
  return @(Get-OpenQueueItems -Path $Path)
}

$used = Get-CursorUsed
Write-Host ("Soak start target={0} repo={1} stopAt={2} used={3}" -f $Target, $Repo, $StopAt, $used)
Write-Host ("Agent chain: Codex → Cursor (skipCodex={0})" -f $script:SkipCodex)

if ($used -ne $null -and $used -ge $StopAt) {
  Write-Host "Already at/above stop line — push any pending work and exit."
  Push-Safe "chore: soak stop-line flush"
  exit 0
}

$QueuePath = Resolve-QueuePath
Write-Host ("Queue file: {0}" -f $QueuePath)
$items = @(Ensure-BurnQueue -Path $QueuePath)
if ($items.Count -eq 0) {
  Write-Error "No open items in burn queue. Add `- [ ] path — task` under .cursor-usage/BURN-QUEUE.md (see BURN-QUEUE.example.md), then re-run."
  exit 1
}

Write-Host ("Open queue items: {0}" -f $items.Count)
$i = 0
foreach ($item in $items) {
  $i++
  $used = Get-CursorUsed
  if ($used -ne $null -and $used -ge $StopAt) {
    Write-Host ("Stop line hit at {0}% before queue item — pushing and exiting." -f $used)
    Push-Safe "chore: soak stop before queue item"
    exit 0
  }

  $issueBit = if ($item.Issue) { " (closes #$($item.Issue))" } else { "" }
  $Prompt = @"
GitHub soak — work the next open BURN-QUEUE.md item$issueBit:
$($item.Text)

Repo root has BURN-QUEUE.md as the required todo list. Do the smallest real shippable slice for this one line only.
Prefer editing the named path if present. Keep diffs small.
When done: leave the work in a finished state. Do not invent unrelated apps.
Do not open browsers. Do not touch unrelated repos.
"@
  Write-Host ("[{0}/{1}] {2}" -f $i, $items.Count, $item.Text)
  $who = Invoke-SoakAgent -Prompt $Prompt
  if ($who) {
    Write-Host ("Slice engine: {0}" -f $who)
    [void](Set-QueueItemDone -Path $QueuePath -Line $item.Line -RawOpen $item.Raw)
    if ($item.Issue -and $Repo) {
      gh issue close $item.Issue --repo $Repo --comment "Closed by cursor-usage soak (BURN-QUEUE.md)." 2>$null | Out-Null
    } elseif ($item.Issue) {
      gh issue close $item.Issue --comment "Closed by cursor-usage soak (BURN-QUEUE.md)." 2>$null | Out-Null
    }
  } else {
    Write-Warning "Both Codex and Cursor agents failed/unavailable for this item — leaving checkbox open."
  }
  Push-Safe ("soak: {0}" -f $item.Text.Substring(0, [Math]::Min(72, $item.Text.Length)))

  $used = Get-CursorUsed
  if ($used -ne $null -and $used -ge $StopAt) {
    Write-Host ("Stop line hit at {0}% after queue item." -f $used)
    Push-Safe "chore: soak stop after queue item"
    exit 0
  }
  Start-Sleep -Seconds 2
}

Push-Safe "chore: soak final push"
$used = Get-CursorUsed
Write-Host ("Soak done. used={0} stopAt={1} skipCodex={2}" -f $used, $StopAt, $script:SkipCodex)
exit 0
