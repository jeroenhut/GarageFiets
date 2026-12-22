@echo off
rem Garagefiets starten (één programma, poort 8001).  "start.bat server" = zonder browser (render-pc, automatisch starten)
cd /d "%~dp0"
call "%~dp0gfenv.bat"
if not exist "%PY%" (
  echo Eerste keer: draai eerst install.bat
  call install.bat
)
if /i not "%1"=="server" (
  rem Over 4 seconden Edge openen als losse app (geen adresbalk of tabbladen)
  start "" /min powershell -NoProfile -WindowStyle Hidden -Command "Start-Sleep 4; Start-Process msedge -ArgumentList '--app=http://127.0.0.1:8001','--start-maximized'"
)
:loop
"%PY%" -m pip install -q -r requirements.txt
rem Extra voor echte gebouwen. Lukt dit niet, dan werkt de rest gewoon.
"%PY%" -m pip install -q -r requirements-gebouwen.txt
"%PY%" -m uvicorn app3d.server:app --host 127.0.0.1 --port 8001
rem exitcode 3 = bijgewerkt: opnieuw starten
if %errorlevel%==3 goto loop
if /i not "%1"=="server" pause
