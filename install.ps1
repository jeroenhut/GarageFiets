# Garagefiets installeren op Windows.
#   install.bat              -> gewone installatie (laptop)
#   install.bat -AutoStart   -> ook automatisch starten bij inloggen (render-pc)
param([switch]$AutoStart)
$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot
Write-Host "== Garagefiets installeren in $PSScriptRoot" -ForegroundColor Green

# 1. Python 3.12
$py = $null
foreach ($c in @("py -3.12", "py -3", "python")) {
  try { $v = & cmd /c "$c --version" 2>$null; if ($v -match "3\.(1[0-3])") { $py = $c; break } } catch {}
}
if (-not $py) {
  Write-Host "Python installeren via winget..." -ForegroundColor Yellow
  winget install -e --id Python.Python.3.12 --accept-package-agreements --accept-source-agreements
  $py = "py -3.12"
}
Write-Host "Python: $py"

# 2. Virtuele omgeving en pakketten - op een vaste plek, zodat nieuwe versies hem hergebruiken
$venv = if ($env:GF_VENV) { $env:GF_VENV } else { "$env:LOCALAPPDATA\Garagefiets\venv" }
$vpy = "$venv\Scripts\python.exe"
if (-not (Test-Path $vpy)) { New-Item -ItemType Directory -Force (Split-Path $venv) | Out-Null; & cmd /c "$py -m venv `"$venv`"" }
Write-Host "Python-pakketten in $venv"
& $vpy -m pip install --upgrade pip
& $vpy -m pip install -r requirements.txt
& $vpy -m pip install -r requirements-gebouwen.txt  # extra voor echte gebouwen; mag mislukken

# 3. Snelkoppeling op het bureaublad
$desk = [Environment]::GetFolderPath("Desktop")
$s = (New-Object -ComObject WScript.Shell).CreateShortcut("$desk\Garagefiets.lnk")
$s.TargetPath = "$PSScriptRoot\start.bat"; $s.WorkingDirectory = "$PSScriptRoot"; $s.WindowStyle = 7
$s.IconLocation = "$env:SystemRoot\System32\SHELL32.dll,137"; $s.Save()
Remove-Item "$desk\Garagefiets 3D.lnk" -ErrorAction SilentlyContinue
Write-Host "Snelkoppeling 'Garagefiets' op het bureaublad gezet."

# 4. Automatisch starten (render-pc): zonder browser, geminimaliseerd, geen admin nodig
if ($AutoStart) {
  $startup = [Environment]::GetFolderPath("Startup")
  $a = (New-Object -ComObject WScript.Shell).CreateShortcut("$startup\Garagefiets server.lnk")
  $a.TargetPath = "$PSScriptRoot\start.bat"; $a.Arguments = "server"; $a.WorkingDirectory = "$PSScriptRoot"
  $a.WindowStyle = 7; $a.Save()
  Write-Host "Garagefiets start voortaan automatisch bij inloggen (servermodus)."
}
Write-Host "== Klaar. Start Garagefiets met de snelkoppeling op je bureaublad." -ForegroundColor Green
