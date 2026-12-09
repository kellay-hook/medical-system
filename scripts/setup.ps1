$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
Set-Location $root

Write-Host "MedAgent setup" -ForegroundColor Cyan
python --version
node --version
npm --version

if (-not (Test-Path ".venv")) {
    Write-Host "Creating Python virtual environment..."
    python -m venv .venv
}

Write-Host "Installing backend dependencies..."
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -r backend\requirements-dev.txt

Write-Host "Installing doctor frontend dependencies..."
Push-Location web-doctor
npm install --no-audit --no-fund
Pop-Location

Write-Host "Installing patient frontend dependencies..."
Push-Location web-patient
npm install --no-audit --no-fund
Pop-Location

Write-Host "Installing console frontend dependencies..."
Push-Location web-console
npm install --no-audit --no-fund
Pop-Location

if (-not (Test-Path ".env")) {
    Copy-Item ".env.example" ".env"
    Write-Host "Created .env from .env.example. Change JWT_SECRET before production." -ForegroundColor Yellow
}

New-Item -ItemType Directory -Force -Path data | Out-Null
Write-Host "Setup complete. Run .\scripts\dev.ps1 to start all services." -ForegroundColor Green