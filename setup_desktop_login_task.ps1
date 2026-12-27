<#
.SYNOPSIS
    Registers or removes a silent, elevated Windows Task Scheduler job that runs
    `LiquidGlassForWindows.exe --apply desktop` once at user logon (zero background RAM,
    strictly scoped to Desktop so it never re-enables legacy Windhawk mods).

.DESCRIPTION
    Because Windows application updates (Chrome, Edge, Discord, Steam, etc.) often
    overwrite Desktop `.lnk` shortcuts—including shortcuts under `C:\Users\Public\Desktop`
    which require administrator rights—this script creates a native Scheduled Task
    running with Highest privileges at logon, with a short delay so explorer is ready.
    After checking and re-applying any newly created or reset desktop shortcuts, the
    process exits immediately.

.EXAMPLE
    .\setup_desktop_login_task.ps1 -Install
    .\setup_desktop_login_task.ps1 -Status
    .\setup_desktop_login_task.ps1 -Uninstall
#>
[CmdletBinding()]
param(
    [switch]$Install,
    [switch]$Uninstall,
    [switch]$Status,
    [int]$DelaySeconds = 15,
    [string]$TaskName = "LiquidGlassDesktopApplyOnLogon",
    [string]$ExePath = ""
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

function Test-IsAdmin {
    $identity = [Security.Principal.WindowsIdentity]::GetCurrent()
    $principal = [Security.Principal.WindowsPrincipal]::new($identity)
    return $principal.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)
}

if (-not $Install -and -not $Uninstall -and -not $Status) {
    $Status = $true
}

if ([string]::IsNullOrWhiteSpace($ExePath)) {
    $ExePath = Join-Path -Path $PSScriptRoot -ChildPath "LiquidGlassForWindows.exe"
}

if ($Status) {
    $existing = Get-ScheduledTask -TaskName $TaskName -ErrorAction SilentlyContinue
    if ($null -eq $existing) {
        Write-Host "[Status] Scheduled task '$TaskName' is NOT installed." -ForegroundColor Yellow
        Write-Host "  Run as Administrator: .\setup_desktop_login_task.ps1 -Install"
        exit 0
    }
    $info = Get-ScheduledTaskInfo -TaskName $TaskName -ErrorAction SilentlyContinue
    Write-Host "[Status] Scheduled task '$TaskName' is INSTALLED." -ForegroundColor Green
    Write-Host ("  State       : {0}" -f $existing.State)
    Write-Host ("  Execute     : {0} {1}" -f $existing.Actions[0].Execute, $existing.Actions[0].Arguments)
    Write-Host ("  RunLevel    : {0}" -f $existing.Principal.RunLevel)
    if ($info) {
        Write-Host ("  LastRunTime : {0}" -f $info.LastRunTime)
        Write-Host ("  LastResult  : {0}" -f $info.LastTaskResult)
    }
    exit 0
}

if (-not (Test-IsAdmin)) {
    Write-Error "Installing or removing an elevated logon task requires Administrator privileges. Please re-run PowerShell as Administrator."
    exit 1
}

if ($Uninstall) {
    $existing = Get-ScheduledTask -TaskName $TaskName -ErrorAction SilentlyContinue
    if ($null -eq $existing) {
        Write-Host "[Uninstall] Scheduled task '$TaskName' does not exist." -ForegroundColor Yellow
        exit 0
    }
    Unregister-ScheduledTask -TaskName $TaskName -Confirm:$false
    Write-Host "[Uninstall] Removed scheduled task '$TaskName'." -ForegroundColor Green
    exit 0
}

if ($Install) {
    if (-not (Test-Path -LiteralPath $ExePath)) {
        Write-Error "Executable not found: $ExePath"
        exit 1
    }
    $resolvedExe = (Resolve-Path -LiteralPath $ExePath).Path
    $workDir = Split-Path -Path $resolvedExe -Parent
    $currentUser = [Security.Principal.WindowsIdentity]::GetCurrent().Name

    $action = New-ScheduledTaskAction `
        -Execute $resolvedExe `
        -Argument "--apply desktop" `
        -WorkingDirectory $workDir

    $trigger = New-ScheduledTaskTrigger -AtLogOn -User $currentUser
    if ($DelaySeconds -gt 0) {
        $trigger.Delay = ("PT{0}S" -f $DelaySeconds)
    }

    $principal = New-ScheduledTaskPrincipal `
        -UserId $currentUser `
        -LogonType Interactive `
        -RunLevel Highest

    $settings = New-ScheduledTaskSettingsSet `
        -AllowStartIfOnBatteries `
        -DontStopIfGoingOnBatteries `
        -StartWhenAvailable `
        -ExecutionTimeLimit (New-TimeSpan -Minutes 2) `
        -MultipleInstances IgnoreNew

    Register-ScheduledTask `
        -TaskName $TaskName `
        -Action $action `
        -Trigger $trigger `
        -Principal $principal `
        -Settings $settings `
        -Description "Runs LiquidGlassForWindows.exe --apply desktop once at logon to refresh newly created or updated Desktop shortcuts without touching Windhawk or staying resident." `
        -Force | Out-Null

    Write-Host "[Install] Registered scheduled task '$TaskName' successfully." -ForegroundColor Green
    Write-Host "  User      : $currentUser (RunLevel: Highest)"
    Write-Host "  Command   : `"$resolvedExe`" --apply desktop"
    Write-Host "  Trigger   : AtLogOn (delay ${DelaySeconds}s)"
}
