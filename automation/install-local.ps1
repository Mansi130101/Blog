param([switch]$Pause)
$ErrorActionPreference = 'Stop'
$names = @('Blog-Medium-Autopublish', 'Blog-Automation-Status', 'Blog-Medium-Verify')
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
$match = [regex]::Match($workflow, 'cron:\s*"(\d+)\s+(\d+)\s+\*\s+\*\s+([0-6])"')
if (-not $match.Success) { throw 'Cannot read the canonical weekly cadence from the workflow.' }
$next = [datetime]::UtcNow.Date.AddHours([int]$match.Groups[2].Value).AddMinutes([int]$match.Groups[1].Value)
while ([int]$next.DayOfWeek -ne [int]$match.Groups[3].Value -or $next -le [datetime]::UtcNow) {
    $next = $next.AddDays(1)
}
$state = Get-Content -LiteralPath (Join-Path $PSScriptRoot 'state.json') -Raw | ConvertFrom-Json
$nextBatch = $next.AddMinutes(330).Date.AddDays(1).ToString('yyyy-MM-dd')
if ($state.weekly_batches -and $state.weekly_batches.psobject.Properties[$nextBatch]) {
    # An explicit run already prepared this week. Resume it manually, not again tonight.
    $next = $next.AddDays(7)
}
$triggers = New-ScheduledTaskTrigger -Weekly -WeeksInterval 1 -DaysOfWeek $next.ToLocalTime().DayOfWeek -At $next.ToLocalTime()
$triggers.StartBoundary = $next.ToString("yyyy-MM-ddTHH:mm:ss'Z'")
$plan = & $python (Join-Path $PSScriptRoot 'weekly_worker.py') plan | ConvertFrom-Json
if ($LASTEXITCODE -ne 0 -or $plan.publication_times_ist.Count -ne 2) {
    throw 'Cannot read canonical publication slots.'
}
$verifyTriggers = foreach ($time in $plan.publication_times_ist) {
    $parts = $time.Split(':')
    $slot = [datetime]::UtcNow.Date.AddHours([int]$parts[0]).AddMinutes([int]$parts[1]).AddMinutes(-330).AddMinutes(15)
    if ($slot -le [datetime]::UtcNow) { $slot = $slot.AddDays(1) }
    $trigger = New-ScheduledTaskTrigger -Daily -At $slot.ToLocalTime()
    $trigger.StartBoundary = $slot.ToString("yyyy-MM-ddTHH:mm:ss'Z'")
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
$verifyAction = New-ScheduledTaskAction -Execute 'powershell.exe' -WorkingDirectory $root `
    -Argument "-NoProfile -NonInteractive -WindowStyle Hidden -File `"$script`" -Mode verify"
$workerSettings = New-ScheduledTaskSettingsSet -MultipleInstances IgnoreNew `
    -ExecutionTimeLimit (New-TimeSpan -Hours 3) -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries
$verifySettings = New-ScheduledTaskSettingsSet -MultipleInstances IgnoreNew `
    -ExecutionTimeLimit (New-TimeSpan -Hours 2) -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries
$serverSettings = New-ScheduledTaskSettingsSet -MultipleInstances IgnoreNew `
    -ExecutionTimeLimit ([timespan]::Zero) -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries `
    -RestartCount 3 -RestartInterval (New-TimeSpan -Minutes 1)
Register-ScheduledTask -TaskName $names[0] -Description $description -Principal $principal `
    -Action $workerAction -Trigger $triggers -Settings $workerSettings -Force | Out-Null
Register-ScheduledTask -TaskName $names[1] -Description $description -Principal $principal `
    -Action $serverAction -Trigger (New-ScheduledTaskTrigger -AtLogOn -User $owner) `
    -Settings $serverSettings -Force | Out-Null
Register-ScheduledTask -TaskName $names[2] -Description $description -Principal $principal `
    -Action $verifyAction -Trigger $verifyTriggers -Settings $verifySettings -Force | Out-Null
# No StartWhenAvailable: sleeping through a slot must not cause a catch-up publication burst.
$statusTask = Get-ScheduledTask -TaskName $names[1]
if ($statusTask.State -eq 'Running') { Stop-ScheduledTask -TaskName $names[1] }
$serverScript = Join-Path $PSScriptRoot 'status_server.py'
$servers = @(Get-CimInstance Win32_Process -Filter "Name = 'python.exe'" |
    Where-Object { $_.CommandLine -and $_.CommandLine.IndexOf($serverScript, [StringComparison]::OrdinalIgnoreCase) -ge 0 })
foreach ($server in $servers) {
    $identity = Invoke-CimMethod -InputObject $server -MethodName GetOwnerSid
    if ($identity.Sid -ne $owner) { throw 'A status worker belongs to another user; refusing to restart it.' }
    Stop-Process -Id $server.ProcessId -ErrorAction SilentlyContinue
}
Start-ScheduledTask -TaskName $names[1]
$healthy = $false
for ($attempt = 0; $attempt -lt 24; $attempt++) {
    try {
        $health = Invoke-RestMethod -Uri "http://127.0.0.1:$port/health" -TimeoutSec 5
        $status = Invoke-RestMethod -Uri "http://127.0.0.1:$port/status" -TimeoutSec 5
        if ($health.service -eq 'blog-automation-status' -and $health.ok -and $status.weekly) {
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
