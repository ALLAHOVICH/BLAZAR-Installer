$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
Set-Location $root
$icon = Join-Path $root "installer\assets\icon.ico"
$ver = Join-Path $root "installer\version_info.txt"
$dist = Join-Path $root "dist_setup"
$work = Join-Path $root "build\setup"
New-Item -ItemType Directory -Force -Path $work | Out-Null
python -m PyInstaller --noconfirm --clean --onefile --windowed --name BLAZARSetup --icon $icon --distpath $dist --workpath $work --add-data "installer/assets;assets" --paths (Join-Path $root "installer") --version-file $ver (Join-Path $root "installer\installer.py")
if ($LASTEXITCODE -ne 0) { throw "PyInstaller failed" }
Copy-Item installer\assets\icon.png dist_setup\icon.png -Force
Write-Host "Done: dist_setup\BLAZARSetup.exe"
