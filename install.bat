@echo off
rem Dubbelklik: installeert Garagefiets (Python, pakketten, AI op NVIDIA-pc's, snelkoppeling)
call "%~dp0gfenv.bat"
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0install.ps1" %*
pause
