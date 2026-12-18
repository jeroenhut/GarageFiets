@echo off
cd /d "%~dp0"
call "%~dp0gfenv.bat"
if not exist "%PY%" (
  echo Voer eerst install.bat uit.
  pause
  exit /b 1
)
echo Domaso - eenmalige download voor persoonlijk gebruik
echo EOxCloudless https://cloudless.eox.at by EOX IT Services GmbH
echo Contains modified Copernicus Sentinel data 2020. CC BY-NC-SA 4.0
echo Hoogtes: Mapzen Terrain Tiles op AWS. Zie docs/LANDSCHAP.md
"%PY%" -m tools.lario_horizon --download
if errorlevel 1 (
  echo Download of bouw mislukt. De bestaande rit blijft beschikbaar. Probeer later opnieuw.
  pause
  exit /b 1
)
pause
