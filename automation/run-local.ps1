param(
    [ValidateSet('run', 'server', 'verify', 'check', 'maintain')]
    [string]$Mode = 'run'
)
$ErrorActionPreference = 'Stop'
$runtime = Join-Path $env:LOCALAPPDATA 'BlogAutomation'
$settings = Get-Content -LiteralPath (Join-Path $runtime 'installation.json') -Raw | ConvertFrom-Json
$env:PATH = $settings.path
$env:PYTHONUTF8 = '1'
Set-Location -LiteralPath $settings.root
if ($Mode -eq 'server') {
    & $settings.python (Join-Path $PSScriptRoot 'status_server.py')
} elseif ($Mode -eq 'run') {
    $logs = Join-Path $runtime 'logs'
    $null = New-Item -ItemType Directory -Path $logs -Force
    & $settings.python (Join-Path $PSScriptRoot 'scheduled_runner.py') *>> (Join-Path $logs "$(Get-Date -Format yyyy-MM-dd).log")
} elseif ($Mode -eq 'verify') {
    $logs = Join-Path $runtime 'logs'
    $null = New-Item -ItemType Directory -Path $logs -Force
    & $settings.python (Join-Path $PSScriptRoot 'weekly_worker.py') verify *>> (Join-Path $logs "$(Get-Date -Format yyyy-MM-dd).log")
} else {
    $logs = Join-Path $runtime 'logs'
    $null = New-Item -ItemType Directory -Path $logs -Force
    & $settings.python (Join-Path $PSScriptRoot 'local_worker.py') $Mode *>> (Join-Path $logs "$(Get-Date -Format yyyy-MM-dd).log")
}
exit $LASTEXITCODE
