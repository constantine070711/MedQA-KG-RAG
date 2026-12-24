$ErrorActionPreference = 'Stop'
$projectRoot = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$recordPath = Join-Path $projectRoot 'data/logs/v3-processes.json'
if (-not (Test-Path -LiteralPath $recordPath)) { Write-Output 'No managed V3 processes recorded.'; exit 0 }
$record = Get-Content -LiteralPath $recordPath -Raw | ConvertFrom-Json
if ($record.root -ne $projectRoot) { throw 'Process record belongs to another workspace.' }
foreach ($processId in @($record.api, $record.web)) {
    $process = Get-CimInstance Win32_Process -Filter "ProcessId = $processId" -ErrorAction SilentlyContinue
    if ($null -eq $process) { continue }
    if ($process.CommandLine -notlike "*$projectRoot*" -or $process.Name -notin @('python.exe', 'node.exe')) {
        throw "Process $processId does not match this V3 workspace; preserved."
    }
    Stop-Process -Id $processId
}
Write-Output 'Managed V3 API/Web stopped. Independent graph containers remain running.'
