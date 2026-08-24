[CmdletBinding()]
param([string]$Python = "python")

$ErrorActionPreference = "Stop"
$runtimeRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
$venvPath = Join-Path $runtimeRoot ".venv"
$venvPython = Join-Path $venvPath "Scripts\python.exe"
$cacheRoot = Join-Path $runtimeRoot ".cache"
$pipCache = Join-Path $cacheRoot "pip"
$tempRoot = Join-Path $cacheRoot "temp"

$pythonVersion = (& $Python -c "import sys; print(f'{sys.version_info.major}.{sys.version_info.minor}')").Trim()
if ($LASTEXITCODE -ne 0 -or $pythonVersion -ne "3.9") {
    throw "Ce runtime est valide pour Python 3.9 (roues torch==2.7.0/pymupdf==1.26.4 cp39 verifiees). Interpreteur detecte : $pythonVersion. Utilisez -Python avec le chemin vers python.exe 3.9, ou relevez les pins de requirements.txt si vous ciblez un Python plus recent (EasyOCR, contrairement a PaddlePaddle, n'impose pas 3.9 en soi)."
}

New-Item -ItemType Directory -Force -Path $pipCache, $tempRoot | Out-Null
$env:PIP_CACHE_DIR = $pipCache
$env:TEMP = $tempRoot
$env:TMP = $tempRoot
$env:TMPDIR = $tempRoot

if (Test-Path -LiteralPath $venvPython) {
    & $venvPython -c "import importlib.util, sys; sys.exit(0 if importlib.util.find_spec('easyocr') else 1)"
    if ($LASTEXITCODE -ne 0) {
        Write-Host "Environnement existant obsolete (PaddleOCR-VL) detecte : recreation propre de .venv."
        Remove-Item -Recurse -Force -LiteralPath $venvPath
    }
}

if (-not (Test-Path -LiteralPath $venvPython)) {
    & $Python -m venv $venvPath
}

$venvVersion = (& $venvPython -c "import sys; print(f'{sys.version_info.major}.{sys.version_info.minor}')").Trim()
if ($LASTEXITCODE -ne 0 -or $venvVersion -ne "3.9") {
    throw "L'environnement .venv existant n'utilise pas Python 3.9. Supprimez-le puis relancez setup.ps1."
}

& $venvPython -m pip install --upgrade pip
if ($LASTEXITCODE -ne 0) {
    throw "La mise a jour de pip a echoue."
}

& $venvPython -m pip install -r (Join-Path $runtimeRoot "requirements.txt")
if ($LASTEXITCODE -ne 0) {
    throw "L'installation des dependances EasyOCR a echoue."
}

& $venvPython -c "import importlib.metadata as m; import cv2, easyocr, fastapi, fitz, numpy, torch, uvicorn, yaml; assert m.version('easyocr') == '1.7.2'; assert m.version('torch').startswith('2.7.0'); assert m.version('pymupdf') == '1.26.4'; print('torch version =', m.version('torch')); print('torch.cuda.is_available (ne doit pas etre utilise sur ce poste) =', torch.cuda.is_available())"
if ($LASTEXITCODE -ne 0) {
    throw "Le diagnostic du runtime EasyOCR a echoue."
}

Write-Host "Runtime EasyOCR installe dans $venvPath"
Write-Host "Telechargement (une seule fois) des modeles dans .cache..."
& (Join-Path $runtimeRoot "download_models.ps1")

Write-Host "Runtime EasyOCR pret. Lancez ensuite .\start.ps1"
