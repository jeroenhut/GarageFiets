@echo off
rem Vaste plek voor de Python-pakketten en de lokale instellingen, los van de map van deze versie.
rem Zo werkt een nieuwe versie meteen, ook als je hem in een andere map uitpakt.
set "GF_HOME=%LOCALAPPDATA%\Garagefiets"
set "GF_VENV=%GF_HOME%\venv"
set "GF_DATA=%GF_HOME%\data"
if not exist "%GF_HOME%" mkdir "%GF_HOME%"
if exist "%GF_VENV%\Scripts\python.exe" goto klaar
rem Nog geen vaste plek: een bestaande .venv (in deze map of een oudere Garagefiets-map ernaast) verhuizen
set "OUD="
if exist "%~dp0.venv\Scripts\python.exe" set "OUD=%~dp0.venv"
if not defined OUD for /d %%d in ("%~dp0..\*") do if exist "%%d\.venv\Scripts\python.exe" if exist "%%d\app\server.py" set "OUD=%%d\.venv"
if defined OUD (
  echo Python-pakketten verhuizen naar %GF_VENV% ^(eenmalig^)...
  move "%OUD%" "%GF_VENV%" >nul 2>&1
  if not exist "%GF_VENV%\Scripts\python.exe" (
    echo Verhuizen lukte niet ^(andere schijf?^), kopieren ^(paar minuten^)...
    robocopy "%OUD%" "%GF_VENV%" /E /NFL /NDL /NJH /NJS /NP >nul
  )
)
:klaar
set "PY=%GF_VENV%\Scripts\python.exe"
