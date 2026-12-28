param(
    [ValidateSet('run', 'server', 'check', 'maintain')]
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
} else {
    & $settings.python (Join-Path $PSScriptRoot 'local_worker.py') $Mode
}
exit $LASTEXITCODE
