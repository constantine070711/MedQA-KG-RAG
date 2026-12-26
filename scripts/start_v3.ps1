param(
    [int]$ApiPort = 8000,
    [int]$WebPort = 3000,
    [switch]$Build
)
$ErrorActionPreference = 'Stop'
$projectRoot = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
. (Join-Path $PSScriptRoot 'v3_processes.ps1')
$pythonPath = Join-Path $projectRoot 'venv/Scripts/python.exe'
if (-not (Test-Path -LiteralPath $pythonPath)) { throw 'Use the project venv and install requirements first.' }
foreach ($listenPort in @($ApiPort, $WebPort)) {
    if (Get-NetTCPConnection -LocalPort $listenPort -State Listen -ErrorAction SilentlyContinue) {
        throw "Port $listenPort is in use. Existing processes have been preserved."
    }
}
$privateEnv = Join-Path $projectRoot '.env.v3-knowledge.local'
if (-not (Test-Path -LiteralPath $privateEnv)) { throw 'Missing private V3 graph configuration.' }
Push-Location $projectRoot
$apiProcess = $null
$webProcess = $null
try {
    docker compose --env-file .env.v3-knowledge.local -f docker-compose.v3-knowledge.yml up -d --wait --wait-timeout 240
    if ($LASTEXITCODE -ne 0) { throw 'V3 graph startup failed.' }
    $webRoot = Join-Path $projectRoot 'web'
    $marker = Join-Path $webRoot '.next/medqa-source-head'
    $sourceHead = (git rev-parse HEAD).Trim()
    $buildKey = "$sourceHead/$ApiPort"
    $requiresBuild = $Build -or -not (Test-Path -LiteralPath $marker)
    if (-not $requiresBuild) { $requiresBuild = (Get-Content -LiteralPath $marker -Raw).Trim() -ne $buildKey }
    if ($requiresBuild) {
        Push-Location $webRoot
        try {
            $env:NEXT_PUBLIC_MEDQA_API_URL = "http://127.0.0.1:$ApiPort"
            if (-not (Test-Path -LiteralPath 'node_modules')) {
                npm.cmd ci
                if ($LASTEXITCODE -ne 0) { throw 'Web dependency installation failed.' }
            }
            npm.cmd run build
            if ($LASTEXITCODE -ne 0) { throw 'Web build failed.' }
            New-Item -ItemType Directory -Force -Path '.next/standalone/.next/static' | Out-Null
            Copy-Item -Path '.next/static/*' -Destination '.next/standalone/.next/static' -Recurse -Force
            if (Test-Path -LiteralPath 'public') {
                New-Item -ItemType Directory -Force -Path '.next/standalone/public' | Out-Null
                Copy-Item -Path 'public/*' -Destination '.next/standalone/public' -Recurse -Force
            }
            Set-Content -LiteralPath $marker -Value $buildKey -Encoding utf8
        } finally { Pop-Location }
    }
    $logRoot = Join-Path $projectRoot 'data/logs'
    New-Item -ItemType Directory -Path $logRoot -Force | Out-Null
    $apiScript = Join-Path $projectRoot 'scripts/serve_v3.py'
    $apiProcess = Start-Process -FilePath $pythonPath -ArgumentList @('"' + $apiScript + '"', '--port', $ApiPort, '--web-port', $WebPort) -WorkingDirectory $projectRoot -WindowStyle Hidden -PassThru -RedirectStandardOutput (Join-Path $logRoot 'v3-api.out.log') -RedirectStandardError (Join-Path $logRoot 'v3-api.err.log')
    $env:HOSTNAME = '127.0.0.1'
    $env:PORT = "$WebPort"
    $serverScript = Join-Path $webRoot '.next/standalone/server.js'
    $webProcess = Start-Process -FilePath (Get-Command node).Source -ArgumentList @('"' + $serverScript + '"') -WorkingDirectory $webRoot -WindowStyle Hidden -PassThru -RedirectStandardOutput (Join-Path $logRoot 'v3-web.out.log') -RedirectStandardError (Join-Path $logRoot 'v3-web.err.log')
    $apiStartedAt = (Get-CimInstance Win32_Process -Filter "ProcessId = $($apiProcess.Id)").CreationDate.ToUniversalTime().ToString('o')
    $webStartedAt = (Get-CimInstance Win32_Process -Filter "ProcessId = $($webProcess.Id)").CreationDate.ToUniversalTime().ToString('o')
    @{ root = $projectRoot; api = $apiProcess.Id; web = $webProcess.Id; apiStartedAt = $apiStartedAt; webStartedAt = $webStartedAt; apiPort = $ApiPort; webPort = $WebPort } | ConvertTo-Json | Set-Content -LiteralPath (Join-Path $logRoot 'v3-processes.json') -Encoding utf8
    $ready = $false
    for ($attempt = 0; $attempt -lt 60; $attempt++) {
        if ($apiProcess.HasExited -or $webProcess.HasExited) { throw 'A V3 process exited; inspect data/logs/v3-*.err.log.' }
        try {
            $apiHealth = Invoke-WebRequest -Uri "http://127.0.0.1:$ApiPort/api/health" -TimeoutSec 2
            $webHealth = Invoke-WebRequest -Uri "http://127.0.0.1:$WebPort" -TimeoutSec 2
            if ($apiHealth.StatusCode -eq 200 -and $webHealth.StatusCode -eq 200) { $ready = $true; break }
        } catch { Start-Sleep -Milliseconds 500 }
    }
    if (-not $ready) { throw 'V3 readiness timed out; inspect data/logs.' }
    Write-Output "V3 ready: http://127.0.0.1:$WebPort (API $ApiPort, graph 17474/17687). Logs: data/logs"
} catch {
    foreach ($ownedProcess in @($apiProcess, $webProcess)) {
        if ($null -ne $ownedProcess -and -not $ownedProcess.HasExited) {
            try {
                $startedAt = $ownedProcess.StartTime.ToUniversalTime()
                $current = Get-CimInstance Win32_Process -Filter "ProcessId = $($ownedProcess.Id)" -ErrorAction SilentlyContinue
                if ($null -ne $current -and [Math]::Abs(($current.CreationDate.ToUniversalTime() - $startedAt).TotalSeconds) -lt 1) {
                    Stop-MedqaProcessTree -ProcessId $ownedProcess.Id -ProjectRoot $projectRoot
                }
            } catch { Write-Warning $_ }
        }
    }
    throw
} finally { Pop-Location }
