param(
    [string]$InstallRoot = "C:\MedAgent",
    [string]$NssmPath = "C:\tools\nssm\nssm.exe",
    [string]$CaddyPath = "C:\tools\caddy\caddy.exe",
    [string]$QdrantPath = "C:\MedAgent\qdrant\qdrant.exe",
    [string]$ServiceAccount = "LocalSystem"
)
$ErrorActionPreference = "Stop"

if (-not ([Security.Principal.WindowsPrincipal] [Security.Principal.WindowsIdentity]::GetCurrent()).IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)) {
    throw "Run this script as Administrator."
}
foreach ($path in @($NssmPath, $CaddyPath, $QdrantPath)) {
    if (-not (Test-Path -LiteralPath $path)) {
        throw "Required binary not found: $path"
    }
}

$backendDir = Join-Path $InstallRoot "backend"
$python = Join-Path $InstallRoot ".venv\Scripts\python.exe"
if (-not (Test-Path -LiteralPath $python)) {
    throw "Python virtual environment not found at $python. Deploy the release package and run setup first."
}

New-Item -ItemType Directory -Force -Path (Join-Path $InstallRoot "data") | Out-Null
New-Item -ItemType Directory -Force -Path (Join-Path $InstallRoot "qdrant\storage") | Out-Null
New-Item -ItemType Directory -Force -Path (Join-Path $InstallRoot "qdrant\snapshots") | Out-Null

Write-Host "Registering MedAgentQdrant service..." -ForegroundColor Cyan
& $NssmPath stop MedAgentQdrant 2>$null
& $NssmPath remove MedAgentQdrant confirm 2>$null
& $NssmPath install MedAgentQdrant $QdrantPath
& $NssmPath set MedAgentQdrant AppDirectory (Join-Path $InstallRoot "qdrant")
& $NssmPath set MedAgentQdrant AppParameters "--config-path `"$(Join-Path $InstallRoot 'deploy\windows\qdrant.yaml')`""
& $NssmPath set MedAgentQdrant Start SERVICE_AUTO_START
& $NssmPath set MedAgentQdrant ObjectName $ServiceAccount

Write-Host "Registering MedAgentBackend service..." -ForegroundColor Cyan
& $NssmPath stop MedAgentBackend 2>$null
& $NssmPath remove MedAgentBackend confirm 2>$null
& $NssmPath install MedAgentBackend $python
& $NssmPath set MedAgentBackend AppDirectory $InstallRoot
& $NssmPath set MedAgentBackend AppParameters "-m uvicorn app.main:app --host 127.0.0.1 --port 8000 --app-dir backend"
& $NssmPath set MedAgentBackend AppEnvironmentExtra "PYTHONPATH=$backendDir" "APP_ENV=production"
& $NssmPath set MedAgentBackend Start SERVICE_AUTO_START
& $NssmPath set MedAgentBackend ObjectName $ServiceAccount

Write-Host "Registering MedAgentProxy service..." -ForegroundColor Cyan
& $NssmPath stop MedAgentProxy 2>$null
& $NssmPath remove MedAgentProxy confirm 2>$null
& $NssmPath install MedAgentProxy $CaddyPath
& $NssmPath set MedAgentProxy AppDirectory $InstallRoot
& $NssmPath set MedAgentProxy AppParameters "run --config `"$(Join-Path $InstallRoot 'deploy\windows\Caddyfile')`""
& $NssmPath set MedAgentProxy Start SERVICE_AUTO_START
& $NssmPath set MedAgentProxy ObjectName $ServiceAccount

Write-Host "Starting services..." -ForegroundColor Cyan
& $NssmPath start MedAgentQdrant
Start-Sleep -Seconds 3
& $NssmPath start MedAgentBackend
& $NssmPath start MedAgentProxy

Write-Host "Services registered. Verify: https://127.0.0.1:8443/api/v1/health" -ForegroundColor Green
Write-Host "PostgreSQL must be installed separately and DATABASE_URL configured in .env." -ForegroundColor Yellow