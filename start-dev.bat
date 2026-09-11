@echo off
setlocal

if "%~1"=="backend" goto :run_backend
if "%~1"=="frontend" goto :run_frontend
if "%~1"=="ocr" goto :run_ocr

echo ============================================================
echo  AI CV Generator - lancement de l'environnement de dev
echo ============================================================
echo.
echo Pre-requis non gere par ce script :
echo   - MongoDB doit deja tourner (service natif Windows,
echo     ou "docker compose up -d mongo")
echo.

echo [1/3] Runtime OCR PaddleOCR (http://127.0.0.1:8080)...
start "AI CV Generator - PaddleOCR" cmd /k "%~f0" ocr

echo [2/3] Backend FastAPI (http://127.0.0.1:8000)...
start "AI CV Generator - Backend" cmd /k "%~f0" backend

echo [3/3] Frontend Next.js (http://localhost:3000)...
start "AI CV Generator - Frontend" cmd /k "%~f0" frontend

echo.
echo Les trois services demarrent chacun dans leur propre fenetre.
echo.
echo Note : le runtime PaddleOCR charge son modele au demarrage et met
echo environ une minute avant de repondre. Tant qu'il n'est pas pret,
echo l'import d'un CV renvoie une erreur 503 (service OCR indisponible).
echo.
echo Appuyez sur une touche pour fermer cette fenetre.
echo Les trois autres fenetres restent ouvertes.
pause >nul
goto :eof

:run_backend
cd /d "%~dp0backend"
call venv\Scripts\activate.bat
uvicorn app.main:app --reload --port 8000
goto :eof

:run_frontend
cd /d "%~dp0frontend"
npm run dev
goto :eof

:run_ocr
cd /d "%~dp0ocr-runtime"
rem Seuil memoire abaisse : le defaut de start.ps1 (2048 Mio) n'est jamais
rem atteint sur ce poste 8 Gio en cours de dev, alors que le chargement
rem PaddleOCR a ete observe comme fonctionnel bien en dessous.
powershell -ExecutionPolicy Bypass -File ".\start.ps1" -MinimumAvailableMemoryMB 400
goto :eof
