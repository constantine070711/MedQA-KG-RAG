function Stop-MedqaProcessTree {
    param(
        [int]$ProcessId,
        [string]$ProjectRoot,
        $StartedAt = $null
    )
    $snapshot = @(Get-CimInstance Win32_Process)
    $rootProcess = $snapshot | Where-Object { $_.ProcessId -eq $ProcessId } | Select-Object -First 1
    if ($null -eq $rootProcess) { return }
    $apiPath = (Join-Path $ProjectRoot 'scripts/serve_v3.py').Replace('/', '\')
    $webPath = (Join-Path $ProjectRoot 'web/.next/standalone/server.js').Replace('/', '\')
    $apiPattern = '(?:^|\s)"?' + [regex]::Escape($apiPath) + '"?(?=\s|$)'
    $webPattern = '(?:^|\s)"?' + [regex]::Escape($webPath) + '"?(?=\s|$)'
    function Test-MedqaOwner($Candidate) {
        return (($Candidate.Name -eq 'python.exe' -and $Candidate.CommandLine -match $apiPattern) -or
            ($Candidate.Name -eq 'node.exe' -and $Candidate.CommandLine -match $webPattern))
    }
    if (-not (Test-MedqaOwner $rootProcess)) {
        throw "Process $ProcessId does not match this V3 entry point; preserved."
    }
    if ($StartedAt -and [Math]::Abs(($rootProcess.CreationDate.ToUniversalTime() - ([datetime]$StartedAt).ToUniversalTime()).TotalMilliseconds) -ge 1) {
        throw "Process $ProcessId has a different creation time; preserved."
    }
    function Stop-MedqaSnapshotProcess($Candidate) {
        foreach ($child in $snapshot | Where-Object { $_.ParentProcessId -eq $Candidate.ProcessId -and $_.CreationDate -ge $Candidate.CreationDate }) {
            if (Test-MedqaOwner $child) { Stop-MedqaSnapshotProcess $child }
        }
        $current = Get-CimInstance Win32_Process -Filter "ProcessId = $($Candidate.ProcessId)" -ErrorAction SilentlyContinue
        if ($null -ne $current -and $current.CreationDate -eq $Candidate.CreationDate -and (Test-MedqaOwner $current)) {
            Stop-Process -Id $current.ProcessId -ErrorAction Stop
        }
    }
    Stop-MedqaSnapshotProcess $rootProcess
}
