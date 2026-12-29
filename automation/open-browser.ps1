$ErrorActionPreference = 'Stop'
$paths = @(
    (Join-Path ${env:ProgramFiles(x86)} 'Microsoft\Edge\Application\msedge.exe'),
    (Join-Path $env:ProgramFiles 'Microsoft\Edge\Application\msedge.exe')
)
$edge = $paths | Where-Object { Test-Path -LiteralPath $_ } | Select-Object -First 1
if (-not $edge) { throw 'Microsoft Edge was not found.' }
$profile = Join-Path $env:LOCALAPPDATA 'BlogMediumBrowser'
Write-Output 'Use only @mansiuniyal130101. Close this dedicated browser before the next worker run.'
Start-Process -FilePath $edge -ArgumentList @("--user-data-dir=`"$profile`"", 'https://medium.com/new-story')
