$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
Set-Location $root

$env:PYTHONPATH = ((Resolve-Path backend).Path + ";" + (Resolve-Path .).Path)
Write-Host "Running backend tests..." -ForegroundColor Cyan
.\.venv\Scripts\python.exe -m pytest backend\tests -q

Write-Host "Building doctor frontend..." -ForegroundColor Cyan
Push-Location web-doctor
npm run build
Pop-Location

Write-Host "Building patient frontend..." -ForegroundColor Cyan
Push-Location web-patient
npm run build
Pop-Location

Write-Host "Building console frontend..." -ForegroundColor Cyan
Push-Location web-console
npm run build
Pop-Location

Write-Host "All tests and builds passed." -ForegroundColor Green