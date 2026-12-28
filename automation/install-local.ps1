param([switch]$Pause)
$ErrorActionPreference = 'Stop'
$names = @('Blog-Medium-Autopublish', 'Blog-Automation-Status')
$description = 'Owned blog automation for Mansi130101/Blog'
$root = Split-Path -Parent $PSScriptRoot
$script = Join-Path $PSScriptRoot 'run-local.ps1'
$owner = [System.Security.Principal.WindowsIdentity]::GetCurrent().User.Value
foreach ($name in $names) {
    $existing = Get-ScheduledTask -TaskName $name -ErrorAction SilentlyContinue
    $existingOwner = $null
    if ($existing) {
        try {
            $existingOwner = ([System.Security.Principal.NTAccount]$existing.Principal.UserId).Translate(
                [System.Security.Principal.SecurityIdentifier]).Value
        } catch {
            $existingOwner = $existing.Principal.UserId
        }
    }
    if ($existing -and ($existing.Description -ne $description -or
        $existing.Actions.Arguments -notlike "*$script*" -or
        $existingOwner -ne $owner)) {
        throw "Task $name is not owned by this setup. No task was changed."
    }
}
if ($Pause) {
    foreach ($name in $names) {
        $task = Get-ScheduledTask -TaskName $name -ErrorAction SilentlyContinue
        if ($task) { Disable-ScheduledTask -TaskName $name | Out-Null }
    }
    Write-Output 'Future blog tasks paused. Running work was not terminated.'
    exit 0
}
$python = (Get-Command python -CommandType Application | Select-Object -First 1).Source
if (-not $python) { throw 'Python is required.' }
$null = Get-Command node, git, copilot -ErrorAction Stop
$workflow = Get-Content -LiteralPath (Join-Path $root '.github\workflows\blog-automation.yml') -Raw
$match = [regex]::Match($workflow, 'cron:\s*"(\d+)\s+([\d,]+)\s+\*\s+\*\s+\*"')
if (-not $match.Success) { throw 'Cannot read the canonical daily cadence from the workflow.' }
$triggers = foreach ($hour in $match.Groups[2].Value.Split(',')) {
    $next = [datetime]::UtcNow.Date.AddHours([int]$hour).AddMinutes([int]$match.Groups[1].Value)
    if ($next -le [datetime]::UtcNow) { $next = $next.AddDays(1) }
    $trigger = New-ScheduledTaskTrigger -Daily -At $next.ToLocalTime()
    $trigger.StartBoundary = $next.ToString("yyyy-MM-ddTHH:mm:ss'Z'")
    $trigger
}
$runtime = Join-Path $env:LOCALAPPDATA 'BlogAutomation'
$port = (Get-Content -LiteralPath (Join-Path $PSScriptRoot 'config.json') -Raw | ConvertFrom-Json).status_port
if (-not $port) { $port = 8765 }
$listener = Get-NetTCPConnection -LocalPort $port -State Listen -ErrorAction SilentlyContinue
if ($listener -and -not (Get-ScheduledTask -TaskName $names[1] -ErrorAction SilentlyContinue)) {
    throw "Status port $port is already used; no task was installed."
}
$null = New-Item -ItemType Directory -Path $runtime -Force
@{ root = $root; python = $python; path = $env:PATH; cron_utc = $match.Groups[0].Value } |
    ConvertTo-Json | Set-Content -LiteralPath (Join-Path $runtime 'installation.json') -Encoding utf8
$principal = New-ScheduledTaskPrincipal -UserId $owner -LogonType Interactive -RunLevel Limited
$workerAction = New-ScheduledTaskAction -Execute 'powershell.exe' -WorkingDirectory $root `
    -Argument "-NoProfile -NonInteractive -WindowStyle Hidden -File `"$script`" -Mode run"
$serverAction = New-ScheduledTaskAction -Execute 'powershell.exe' -WorkingDirectory $root `
    -Argument "-NoProfile -NonInteractive -WindowStyle Hidden -File `"$script`" -Mode server"
$workerSettings = New-ScheduledTaskSettingsSet -MultipleInstances IgnoreNew `
    -ExecutionTimeLimit (New-TimeSpan -Minutes 25) -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries
$serverSettings = New-ScheduledTaskSettingsSet -MultipleInstances IgnoreNew `
    -ExecutionTimeLimit ([timespan]::Zero) -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries `
    -RestartCount 3 -RestartInterval (New-TimeSpan -Minutes 1)
Register-ScheduledTask -TaskName $names[0] -Description $description -Principal $principal `
    -Action $workerAction -Trigger $triggers -Settings $workerSettings -Force | Out-Null
Register-ScheduledTask -TaskName $names[1] -Description $description -Principal $principal `
    -Action $serverAction -Trigger (New-ScheduledTaskTrigger -AtLogOn -User $owner) `
    -Settings $serverSettings -Force | Out-Null
# No StartWhenAvailable: sleeping through a slot must not cause a catch-up publication burst.
Start-ScheduledTask -TaskName $names[1]
$healthy = $false
for ($attempt = 0; $attempt -lt 12; $attempt++) {
    try {
        $health = Invoke-RestMethod -Uri "http://127.0.0.1:$port/health" -TimeoutSec 5
        if ($health.service -eq 'blog-automation-status' -and $health.ok) {
            $healthy = $true
            break
        }
    } catch {}
    Start-Sleep -Seconds 5
}
if (-not $healthy) { throw 'Tasks installed, but the status service did not become responsive.' }
foreach ($name in $names) {
    $task = Get-ScheduledTask -TaskName $name
    $info = Get-ScheduledTaskInfo -TaskName $name
    [pscustomobject]@{ Task = $name; State = $task.State; NextRun = $info.NextRunTime }
}
