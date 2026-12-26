@echo off
rem Garagefiets starten (één programma, poort 8001).  "start.bat server" = zonder browser (render-pc, automatisch starten)
cd /d "%~dp0"
call "%~dp0gfenv.bat"
if not exist "%PY%" (
  echo Eerste keer: draai eerst install.bat
  call install.bat
)
rem app/start.py sluit een oudere Garagefiets die nog openstaat en opent daarna zelf het scherm.
rem De regel hierna blijft op dezelfde plek in dit bestand als voor 15.12.1, dat is nodig bij het bijwerken. ----------------------------------------------------------------------------------------------------------------
:loop
"%PY%" -m pip install -q -r requirements.txt
rem Extra voor echte gebouwen. Lukt dit niet, dan werkt de rest gewoon.
"%PY%" -m pip install -q -r requirements-gebouwen.txt
"%PY%" -m app.start %1
rem exitcode 3 = bijgewerkt: opnieuw starten
if %errorlevel%==3 (set "GF_HER=1" & goto loop)
if errorlevel 1 if /i not "%1"=="server" pause
