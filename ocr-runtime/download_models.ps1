$ErrorActionPreference = "Stop"
$runtimeRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
$venvPython = Join-Path $runtimeRoot ".venv\Scripts\python.exe"

if (-not (Test-Path -LiteralPath $venvPython)) {
    throw "Runtime absent. Executez d'abord .\setup.ps1 depuis ocr-runtime."
}

& $venvPython (Join-Path $runtimeRoot "download_models.py")
if ($LASTEXITCODE -ne 0) {
    throw "Le telechargement des modeles PaddleOCR a echoue."
}
