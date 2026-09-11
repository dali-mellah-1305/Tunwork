$ErrorActionPreference = "Stop"
$runtimeRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
$python = Join-Path $runtimeRoot ".venv\Scripts\python.exe"

if (-not (Test-Path -LiteralPath $python)) {
    throw "Runtime absent. Executez d'abord .\setup.ps1."
}

& $python (Join-Path $runtimeRoot "smoke_test.py") @args
if ($LASTEXITCODE -ne 0) {
    throw "Le smoke test PaddleOCR a echoue."
}
