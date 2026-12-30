<#
.SYNOPSIS
    Weekly owner Windows-check checklist (queue row WIN-CHECK-WEEKLY).
.DESCRIPTION
    Run by the owner on Windows from the run folder, after L0 has pushed the week's branch with
    scripts/win_check_batch.sh. It:
      1. clones (or fetches) wincheck/<yyyy-ww> into a separate check folder, never the run folder;
      2. reads each queue row's owner-gates cell from that checkout and prints its parts as
         numbered prompts;
      3. starts that checkout's dev.ps1 once, in its own window (it installs, then runs the app);
      4. records PASS, FAIL or SKIP and a one-line note per step;
      5. writes windows-check-<yyyy-ww>.md beside this script, for L0.
    This script itself deletes nothing, stops no process and resets nothing. It refuses a check
    folder that is, holds or sits inside the run folder, or that has asclexis-316 anywhere in its
    path. The check folder gets its own data folders from dev.ps1; the run folder's data is not
    read or written.

    Ports: dev.ps1 frees ports 8000 and 3000 by force-killing whatever listens on them (and may
    ask for an elevated kill). So this script refuses, with nothing started, when anything
    listens on 8000 or 3000: close every running Asclexis first. It checks at the start and again
    right before it starts dev.ps1. It cannot see an app started after that: dev.ps1 reads the
    ports only after its install steps, so do not start another Asclexis until the check window
    is closed. With -WhatIf a busy port is reported and the dry run goes on.
    Windows PowerShell 5.1 compatible.
.PARAMETER Week
    The batch week, <yyyy-ww>, as printed by win_check_batch.sh.
.PARAMETER Rows
    Queue row ids covered by the batch, comma separated.
.PARAMETER CheckFolder
    Where the branch is checked out. Default: %USERPROFILE%\asclexis-wincheck\<yyyy-ww>.
.EXAMPLE
    powershell -ExecutionPolicy Bypass -File scripts\win_check_batch.ps1 -Week 2026-50 -Rows SQLC-LOGIN-ERROR-MAP,LOGIN-OPEN-ORDER -WhatIf
#>
[CmdletBinding(SupportsShouldProcess = $true)]
param(
    [Parameter(Mandatory = $true)][ValidatePattern('^\d{4}-(0[1-9]|[1-4]\d|5[0-3])$')][string]$Week,
    [Parameter(Mandatory = $true)][string[]]$Rows,
    [string]$CheckFolder = ""
)

$ErrorActionPreference = "Stop"

function Stop-Batch {
    param([string]$Message)
    Write-Host "REFUSED: $Message" -ForegroundColor Red
    exit 1
}

# The owner-gates cell of one queue row, split on ';' into steps. $null when the row is absent.
function Get-OwnerGateSteps {
    param([string[]]$Lines, [string]$RowId)
    $col = -1
    foreach ($line in $Lines) {
        if (-not $line.StartsWith("|")) { continue }
        $cells = @($line.Trim().Trim("|").Split("|") | ForEach-Object { $_.Trim() })
        if ($cells[0] -eq "id") {
            $col = [array]::IndexOf($cells, "owner gates")
            if ($col -lt 0) { $col = [array]::IndexOf($cells, "gates") }
            continue
        }
        if ($cells[0] -ne $RowId) { continue }
        if ($col -lt 0 -or $col -ge $cells.Count) { return $null }
        return @($cells[$col].Split(";") | ForEach-Object { $_.Trim() } | Where-Object { $_ })
    }
    return $null
}

# dev.ps1 (Stop-ProcessOnPort) force-kills any listener on its two default ports, which would take
# down the owner's own running app with a vault open. Refuse instead of letting it get that far.
function Assert-PortsFree {
    $busy = @()
    try {
        $listeners = [System.Net.NetworkInformation.IPGlobalProperties]::GetIPGlobalProperties().GetActiveTcpListeners()
        foreach ($port in @(8000, 3000)) {
            if (@($listeners | Where-Object { $_.Port -eq $port }).Count -gt 0) { $busy += $port }
        }
    } catch {
        Stop-Batch "could not read the listening ports ($($_.Exception.Message)), so it is not known whether an app is running. Nothing was started."
    }
    if ($busy.Count -eq 0) { return }
    $message = "something is listening on port $($busy -join ' and '). The check folder's dev.ps1 would force-kill it. Close every running Asclexis (run folder and asclexis-316 alike), then run this again. Nothing was started."
    if ($WhatIfPreference) {
        Write-Host "Dry run: a real run would stop here: $message" -ForegroundColor Yellow
        return
    }
    Stop-Batch $message
}

function Test-PathInside {
    param([string]$Child, [string]$Parent)
    $c = $Child.TrimEnd("\") + "\"
    $p = $Parent.TrimEnd("\") + "\"
    return $c.StartsWith($p, [System.StringComparison]::OrdinalIgnoreCase)
}

$Rows = @($Rows | ForEach-Object { $_.Split(",") } | ForEach-Object { $_.Trim() } | Where-Object { $_ })
if ($Rows.Count -eq 0) { Stop-Batch "-Rows names no queue row." }

$branch = "wincheck/$Week"
$runFolder = [System.IO.Path]::GetFullPath((Split-Path -Parent $PSScriptRoot))
if (-not $CheckFolder) { $CheckFolder = Join-Path $env:USERPROFILE "asclexis-wincheck\$Week" }
$CheckFolder = [System.IO.Path]::GetFullPath($CheckFolder)
$queueRel = "docs\plans\2026-10-15-build-program\queue.md"

if ((Test-PathInside $CheckFolder $runFolder) -or (Test-PathInside $runFolder $CheckFolder)) {
    Stop-Batch "the check folder '$CheckFolder' is, holds or sits inside the run folder '$runFolder'. Pass -CheckFolder with a separate folder."
}
if (@($CheckFolder.Split("\") | Where-Object { $_ -eq "asclexis-316" }).Count -gt 0) {
    Stop-Batch "the check folder '$CheckFolder' is in asclexis-316, which this script never touches. Pass -CheckFolder with another folder."
}
if (-not (Get-Command git -ErrorAction SilentlyContinue)) { Stop-Batch "git is not on PATH." }

Write-Host ""
Write-Host "Windows check batch $Week" -ForegroundColor Cyan
Write-Host "  run folder   : $runFolder (not changed)"
Write-Host "  check folder : $CheckFolder"
Write-Host "  branch       : $branch"
Write-Host ""

Assert-PortsFree

# --- 1. Check the branch out in the separate folder ---------------------------------------------
$hasCheckout = Test-Path (Join-Path $CheckFolder ".git")
if ($hasCheckout) {
    if ($PSCmdlet.ShouldProcess($CheckFolder, "git fetch origin $branch, then check it out (detached)")) {
        & git -C $CheckFolder fetch origin "+refs/heads/${branch}:refs/remotes/origin/$branch"
        if ($LASTEXITCODE -ne 0) { Stop-Batch "git fetch of $branch failed in $CheckFolder." }
        & git -C $CheckFolder checkout --detach "origin/$branch"
        if ($LASTEXITCODE -ne 0) { Stop-Batch "git checkout failed in $CheckFolder (local changes there are left as they are)." }
    }
} else {
    if ((Test-Path $CheckFolder) -and @(Get-ChildItem -LiteralPath $CheckFolder | Select-Object -First 1).Count -gt 0) {
        Stop-Batch "'$CheckFolder' exists, is not empty and is not a git checkout. Nothing was changed; pass another -CheckFolder."
    }
    $originUrl = (& git -C $runFolder remote get-url origin)
    if ($LASTEXITCODE -ne 0 -or -not $originUrl) { Stop-Batch "could not read the origin URL of the run folder." }
    if ($PSCmdlet.ShouldProcess($CheckFolder, "git clone --branch $branch --single-branch $originUrl")) {
        & git clone --branch $branch --single-branch $originUrl $CheckFolder
        if ($LASTEXITCODE -ne 0) { Stop-Batch "git clone of $branch failed. Has L0 pushed the branch?" }
        $hasCheckout = $true
    }
}

# --- 2. Read the steps from the queue rows ------------------------------------------------------
$queuePath = Join-Path $CheckFolder $queueRel
if (-not (Test-Path $queuePath)) {
    if (-not $WhatIfPreference) { Stop-Batch "queue file not found in the checkout: $queuePath" }
    $queuePath = Join-Path $runFolder $queueRel
    Write-Host "Dry run: no checkout yet, so the steps below are read from the run folder's queue.md." -ForegroundColor Yellow
}
$queueLines = Get-Content -LiteralPath $queuePath -Encoding UTF8
$plan = @()
foreach ($row in $Rows) {
    $steps = Get-OwnerGateSteps -Lines $queueLines -RowId $row
    if ($null -eq $steps -or @($steps).Count -eq 0) { Stop-Batch "queue row '$row' not found, or it has no owner-gates cell, in $queuePath" }
    $n = 0
    foreach ($step in $steps) {
        $n++
        $plan += New-Object PSObject -Property @{ Row = $row; Number = $n; Text = $step; Result = "NOT RUN"; Note = "" }
    }
}

# --- 3. Start the checkout's dev.ps1 once -------------------------------------------------------
$devPs1 = Join-Path $CheckFolder "dev.ps1"
if ($PSCmdlet.ShouldProcess($devPs1, "start in a new window (installs, then runs the app from the check folder)")) {
    if (-not (Test-Path $devPs1)) { Stop-Batch "dev.ps1 not found in the checkout: $devPs1" }
    Assert-PortsFree
    Start-Process -FilePath "powershell.exe" -WorkingDirectory $CheckFolder `
        -ArgumentList @("-NoProfile", "-ExecutionPolicy", "Bypass", "-File", "`"$devPs1`"")
    Write-Host "dev.ps1 is starting in its own window. Wait until the app opens, then answer below."
    Write-Host "Do not start another Asclexis until that window is closed: dev.ps1 force-kills whatever holds ports 8000 and 3000." -ForegroundColor Yellow
    Write-Host "Close that window yourself when the checks are finished; this script does not stop it."
}

# --- 4. Walk the steps --------------------------------------------------------------------------
foreach ($item in $plan) {
    Write-Host ""
    Write-Host ("[{0} step {1}] {2}" -f $item.Row, $item.Number, $item.Text) -ForegroundColor Cyan
    if ($WhatIfPreference) { continue }
    $answer = ""
    while ($answer -notin @("PASS", "FAIL", "SKIP")) {
        $answer = (Read-Host "  PASS, FAIL or SKIP").Trim().ToUpper()
    }
    $item.Result = $answer
    $item.Note = ((Read-Host "  One-line note (Enter for none)") -replace "[\r\n|]", " ").Trim()
}

# --- 5. Write the report beside this script -----------------------------------------------------
$headSha = "unknown"
if ($hasCheckout) {
    $headSha = (& git -C $CheckFolder rev-parse HEAD)
    if ($LASTEXITCODE -ne 0) { $headSha = "unknown" }
}
$report = Join-Path $PSScriptRoot "windows-check-$Week.md"
if (Test-Path $report) {
    # An earlier report for the same week is kept; this run gets its own file.
    $report = Join-Path $PSScriptRoot ("windows-check-$Week-" + (Get-Date -Format "yyyyMMdd-HHmmss") + ".md")
}
$out = @(
    "# Windows check $Week",
    "",
    "- branch: ``$branch`` at ``$headSha``",
    "- check folder: ``$CheckFolder``",
    "- written: $(Get-Date -Format 'yyyy-MM-dd HH:mm')",
    "",
    "| row | step | result | note | step text |",
    "|---|---|---|---|---|"
)
foreach ($item in $plan) {
    $out += ("| {0} | {1} | {2} | {3} | {4} |" -f $item.Row, $item.Number, $item.Result, $item.Note, ($item.Text -replace "\|", "/"))
}
Write-Host ""
if ($PSCmdlet.ShouldProcess($report, "write the check report")) {
    Set-Content -LiteralPath $report -Value $out -Encoding UTF8
    Write-Host "Report written: $report" -ForegroundColor Green
    Write-Host "Send that file (or its contents) to L0."
}
$failed = @($plan | Where-Object { $_.Result -eq "FAIL" }).Count
if ($failed -gt 0) { Write-Host "$failed step(s) FAILED: those PRs leave the batch and go back to their rows." -ForegroundColor Yellow }
