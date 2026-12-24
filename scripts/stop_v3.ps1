$ErrorActionPreference = 'Stop'
$projectRoot = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
. (Join-Path $PSScriptRoot 'v3_processes.ps1')
$recordPath = Join-Path $projectRoot 'data/logs/v3-processes.json'
if (-not (Test-Path -LiteralPath $recordPath)) { Write-Output 'No managed V3 processes recorded.'; exit 0 }
$record = Get-Content -LiteralPath $recordPath -Raw | ConvertFrom-Json
if ($record.root -ne $projectRoot) { throw 'Process record belongs to another workspace.' }
foreach ($kind in @('api', 'web')) {
    Stop-MedqaProcessTree -ProcessId $record.$kind -ProjectRoot $projectRoot -StartedAt $record.($kind + 'StartedAt')
}
Remove-Item -LiteralPath $recordPath
Write-Output 'Managed V3 API/Web stopped. Independent graph containers remain running.'
