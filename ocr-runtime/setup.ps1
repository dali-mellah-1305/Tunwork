[CmdletBinding()]
param([string]$Python = "python")

$ErrorActionPreference = "Stop"
$runtimeRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
$venvPath = Join-Path $runtimeRoot ".venv"
$venvPython = Join-Path $venvPath "Scripts\python.exe"
$cacheRoot = Join-Path $runtimeRoot ".cache"
$pipCache = Join-Path $cacheRoot "pip"
$tempRoot = Join-Path $cacheRoot "temp"

& $Python -c "import sys; sys.exit(0 if sys.version_info >= (3,10) else 1)"
if ($LASTEXITCODE -ne 0) { throw "PaddleOCR-VL-1.5 requires Python >= 3.10." }

New-Item -ItemType Directory -Force -Path $pipCache, $tempRoot | Out-Null
$env:PIP_CACHE_DIR = $pipCache
$env:TEMP = $tempRoot
$env:TMP = $tempRoot
$env:TMPDIR = $tempRoot

if (-not (Test-Path -LiteralPath $venvPython)) { & $Python -m venv $venvPath }
& $venvPython -c "import sys; sys.exit(0 if sys.version_info >= (3,10) else 1)"
if ($LASTEXITCODE -ne 0) { throw "Existing .venv is obsolete. Use a new Python >= 3.10 environment." }

& $venvPython -m pip install --upgrade pip
if ($LASTEXITCODE -ne 0) {
    throw "La mise a jour de pip a echoue."
}

& $venvPython -m pip install -r (Join-Path $runtimeRoot "requirements.txt")
if ($LASTEXITCODE -ne 0) {
    throw "L'installation des dependances PaddleOCR a echoue."
}

& $venvPython -c "import importlib.metadata as m; import cv2, fastapi, fitz, numpy, paddle, paddleocr, uvicorn, yaml; from paddleocr import PaddleOCRVL; assert m.version('paddleocr') == '3.7.0'; assert m.version('paddlepaddle') == '3.3.1'; assert m.version('pymupdf') == '1.26.4'; print('paddlepaddle version =', m.version('paddlepaddle')); print('paddle.device.is_compiled_with_cuda (ne doit pas etre utilise sur ce poste) =', paddle.device.is_compiled_with_cuda())"
if ($LASTEXITCODE -ne 0) {
    throw "Le diagnostic du runtime PaddleOCR a echoue."
}

Write-Host "Runtime PaddleOCR installe dans $venvPath"
Write-Host "Telechargement (une seule fois) des modeles dans le cache PaddleX (~/.paddlex/official_models)..."
& $venvPython (Join-Path $runtimeRoot "download_models.py")
if ($LASTEXITCODE -ne 0) { throw "VL-1.5 model initialization failed." }

Write-Host "Runtime PaddleOCR pret. Lancez ensuite .\start.ps1"
