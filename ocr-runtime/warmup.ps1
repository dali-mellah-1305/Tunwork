[CmdletBinding()]
param(
    [string]$ServiceUrl = "http://127.0.0.1:8080/ocr",
    [int]$TimeoutSeconds = 300
)

$ErrorActionPreference = "Stop"
$runtimeRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
$python = Join-Path $runtimeRoot ".venv\Scripts\python.exe"

if (-not (Test-Path -LiteralPath $python)) {
    throw "Runtime absent. Executez d'abord .\setup.ps1."
}

Write-Host "Warmup du pipeline PaddleOCR. Le premier appel peut prendre jusqu'a quelques dizaines de secondes sur CPU."
Write-Host "Le service .\start.ps1 doit etre pret dans un autre terminal."
& $python (Join-Path $runtimeRoot "smoke_test.py") --url $ServiceUrl --timeout $TimeoutSeconds
if ($LASTEXITCODE -ne 0) {
    throw "Le warmup PaddleOCR a echoue."
}
