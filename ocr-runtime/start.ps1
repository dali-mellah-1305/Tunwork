[CmdletBinding()]
param(
    [string]$HostAddress = "127.0.0.1",
    [int]$Port = 8080,
    [int]$MinimumAvailableMemoryMB = 4096,
    [switch]$SkipMemoryCheck
)

$ErrorActionPreference = "Stop"
$runtimeRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
$venvPython = Join-Path $runtimeRoot ".venv\Scripts\python.exe"
# CPU par defaut (engine: pp-ocr). L'environnement GPU (paddlepaddle-gpu cu129,
# RTX 50xx) n'est utilise que si runtime_config.yaml demande device: gpu:N.
$gpuPython = Join-Path $runtimeRoot ".venv-gpu\Scripts\python.exe"
$deviceLine = Select-String -LiteralPath (Join-Path $runtimeRoot "runtime_config.yaml") -Pattern '^\s*device:\s*(\S+)' | Select-Object -First 1
$device = if ($deviceLine) { $deviceLine.Matches[0].Groups[1].Value } else { "cpu" }
if ($device -like "gpu*") {
    if (-not (Test-Path -LiteralPath $gpuPython)) {
        throw "device: $device demande .venv-gpu, absent. Repassez device: cpu dans runtime_config.yaml."
    }
    $venvPython = $gpuPython
}

if (-not (Test-Path -LiteralPath $venvPython)) {
    throw "Runtime absent. Executez d'abord .\setup.ps1 depuis ocr-runtime."
}

# Le runtime n'a pas d'authentification propre hors secret partage : toute
# interface non loopback exige un jeton (le backend l'envoie en X-OCR-Token,
# variable OCR_SHARED_SECRET de son cote).
$loopbackHosts = @("127.0.0.1", "::1", "localhost")
if (($loopbackHosts -notcontains $HostAddress) -and [string]::IsNullOrEmpty($env:OCR_RUNTIME_TOKEN)) {
    throw "Refus de demarrer sur '$HostAddress' sans authentification : definissez OCR_RUNTIME_TOKEN (et OCR_SHARED_SECRET cote backend) ou utilisez 127.0.0.1."
}

if (-not $SkipMemoryCheck) {
    Add-Type -AssemblyName Microsoft.VisualBasic
    $computerInfo = New-Object Microsoft.VisualBasic.Devices.ComputerInfo
    $availableMemoryMB = [math]::Floor($computerInfo.AvailablePhysicalMemory / 1MB)
    $totalMemoryMB = [math]::Floor($computerInfo.TotalPhysicalMemory / 1MB)
    if ($availableMemoryMB -lt $MinimumAvailableMemoryMB) {
        throw "Insufficient available RAM for the OCR runtime: $availableMemoryMB MiB (configured minimum: $MinimumAvailableMemoryMB MiB; validate on target hardware)."
    }
}

$cacheRoot = Join-Path $runtimeRoot ".cache"
$env:TEMP = Join-Path $cacheRoot "tmp"
$env:TMP = $env:TEMP
$env:TMPDIR = $env:TEMP
New-Item -ItemType Directory -Path $env:TEMP -Force | Out-Null
# CPU concurrency must be measured for VL-1.5 on the deployment hardware.

Write-Host "Demarrage du service PaddleOCR sur http://${HostAddress}:${Port} (device $device, modeles charges une seule fois au boot)."
& $venvPython -m uvicorn server:app --app-dir $runtimeRoot --host $HostAddress --port $Port --workers 1
if ($LASTEXITCODE -ne 0) {
    throw "Le service PaddleOCR s'est arrete avec le code $LASTEXITCODE."
}
