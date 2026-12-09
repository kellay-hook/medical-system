param(
    [string]$ControlPlaneUrl = "http://127.0.0.1:8100",
    [string]$AdminToken = "dev-control-token",
    [string]$TenantName = "试点医院",
    [string]$TenantId = "",
    [string]$Edition = "pilot",
    [int]$Seats = 20,
    [int]$Days = 365,
    [switch]$EnableTrackB,
    [string]$OutFile = "data/license.json"
)
$ErrorActionPreference = "Stop"
$headers = @{ "X-Control-Admin-Token" = $AdminToken }

if (-not $TenantId) {
    $tenant = Invoke-RestMethod -Method Post -Uri "$ControlPlaneUrl/control/v1/tenants" -Headers $headers -ContentType "application/json" -Body (@{
        name = $TenantName
        contact = ""
    } | ConvertTo-Json)
    $TenantId = $tenant.id
    Write-Host "Created tenant: $TenantId" -ForegroundColor Cyan
}

$expiresAt = (Get-Date).ToUniversalTime().AddDays($Days).ToString("o")
$body = @{
    tenant_id = $TenantId
    edition = $Edition
    seats = $Seats
    expires_at = $expiresAt
    features = @{
        track_a = $true
        track_b = [bool]$EnableTrackB
    }
} | ConvertTo-Json -Depth 5

$license = Invoke-RestMethod -Method Post -Uri "$ControlPlaneUrl/control/v1/licenses/issue" -Headers $headers -ContentType "application/json" -Body $body
$outPath = Join-Path (Split-Path -Parent $PSScriptRoot) $OutFile
$outDir = Split-Path -Parent $outPath
New-Item -ItemType Directory -Force -Path $outDir | Out-Null
$licenseJson = $license.envelope | ConvertTo-Json -Depth 8
[IO.File]::WriteAllText($outPath, $licenseJson, [Text.UTF8Encoding]::new($false))

$publicKey = Invoke-RestMethod -Uri "$ControlPlaneUrl/control/v1/public-key"
$publicKeyPath = "$outPath.public-key.txt"
[IO.File]::WriteAllText($publicKeyPath, $publicKey.public_key_b64, [Text.UTF8Encoding]::new($false))

Write-Host "License written to: $outPath" -ForegroundColor Green
Write-Host "Set LICENSE_PUBLIC_KEY to the contents of: $publicKeyPath" -ForegroundColor Yellow