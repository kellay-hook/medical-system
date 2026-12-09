$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
$python = Join-Path $root ".venv\Scripts\python.exe"
if (-not (Test-Path $python)) {
    throw "Python environment not found. Run .\scripts\setup.ps1 first."
}

$backendJob = Start-Job -Name medagent-backend -ScriptBlock {
    param($root, $python)
    Set-Location $root
    $env:PYTHONPATH = (Join-Path $root "backend")
    & $python -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --app-dir backend
} -ArgumentList $root, $python

$doctorJob = Start-Job -Name medagent-doctor-web -ScriptBlock {
    param($root)
    Set-Location (Join-Path $root "web-doctor")
    npm run dev
} -ArgumentList $root

$patientJob = Start-Job -Name medagent-patient-web -ScriptBlock {
    param($root)
    Set-Location (Join-Path $root "web-patient")
    npm run dev
} -ArgumentList $root

$consoleJob = Start-Job -Name medagent-console-web -ScriptBlock {
    param($root)
    Set-Location (Join-Path $root "web-console")
    npm run dev
} -ArgumentList $root

Write-Host "Backend:  http://127.0.0.1:8000/docs" -ForegroundColor Green
Write-Host "Doctor:   http://localhost:5173" -ForegroundColor Green
Write-Host "Patient:  http://localhost:5174/patient/<token>" -ForegroundColor Green
Write-Host "Console:  http://localhost:5175" -ForegroundColor Green
Write-Host "Press Ctrl+C to stop all services." -ForegroundColor Yellow

try {
    Wait-Job $backendJob, $doctorJob, $patientJob, $consoleJob | Out-Null
} finally {
    Get-Job $backendJob, $doctorJob, $patientJob, $consoleJob -ErrorAction SilentlyContinue | Stop-Job -ErrorAction SilentlyContinue
    Get-Job $backendJob, $doctorJob, $patientJob, $consoleJob -ErrorAction SilentlyContinue | Remove-Job -Force -ErrorAction SilentlyContinue
}