[CmdletBinding()]
param(
    [string]$HostAddress = "127.0.0.1",
    [int]$Port = 8080,
    [int]$MinimumAvailableMemoryMB = 2048,
    [switch]$SkipMemoryCheck
)

$ErrorActionPreference = "Stop"
$runtimeRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
$venvPython = Join-Path $runtimeRoot ".venv\Scripts\python.exe"

if (-not (Test-Path -LiteralPath $venvPython)) {
    throw "Runtime absent. Executez d'abord .\setup.ps1 depuis ocr-runtime."
}

if (-not $SkipMemoryCheck) {
    Add-Type -AssemblyName Microsoft.VisualBasic
    $computerInfo = New-Object Microsoft.VisualBasic.Devices.ComputerInfo
    $availableMemoryMB = [math]::Floor($computerInfo.AvailablePhysicalMemory / 1MB)
    $totalMemoryMB = [math]::Floor($computerInfo.TotalPhysicalMemory / 1MB)
    if ($availableMemoryMB -lt $MinimumAvailableMemoryMB) {
        throw "Memoire physique insuffisante pour EasyOCR CPU : $availableMemoryMB Mio disponibles sur $totalMemoryMB Mio, minimum configure $MinimumAvailableMemoryMB Mio. EasyOCR (CRAFT + CRNN) est nettement plus leger que l'ancien pipeline PaddleOCR-VL, mais ce seuil par defaut est indicatif et n'a pas ete mesure precisement sur ce poste : ajustez -MinimumAvailableMemoryMB apres un premier warmup reussi, ou passez -SkipMemoryCheck pour diagnostiquer."
    }
}

$cacheRoot = Join-Path $runtimeRoot ".cache"
$env:TEMP = Join-Path $cacheRoot "tmp"
$env:TMP = $env:TEMP
$env:TMPDIR = $env:TEMP
New-Item -ItemType Directory -Path $env:TEMP -Force | Out-Null
if (-not $env:OMP_NUM_THREADS) {
    $env:OMP_NUM_THREADS = "1"
}
if (-not $env:MKL_NUM_THREADS) {
    $env:MKL_NUM_THREADS = "1"
}

Write-Host "Demarrage du service EasyOCR sur http://${HostAddress}:${Port} (modele charge une seule fois au boot)."
& $venvPython -m uvicorn server:app --app-dir $runtimeRoot --host $HostAddress --port $Port --workers 1
if ($LASTEXITCODE -ne 0) {
    throw "Le service EasyOCR s'est arrete avec le code $LASTEXITCODE."
}
