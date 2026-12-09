param(
    [string]$Version = "0.1.0",
    [string]$OutputDir = "dist"
)
$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
Set-Location $root

Write-Host "Building frontends..." -ForegroundColor Cyan
Push-Location web-doctor
npm run build
Pop-Location
Push-Location web-patient
npm run build
Pop-Location
Push-Location web-console
npm run build
Pop-Location

$stamp = Get-Date -Format "yyyyMMdd-HHmmss"
$releaseName = "medagent-$Version-$stamp"
$releaseRoot = Join-Path $root (Join-Path $OutputDir $releaseName)
New-Item -ItemType Directory -Force -Path $releaseRoot | Out-Null

Write-Host "Copying release files to $releaseRoot..." -ForegroundColor Cyan
$paths = @(
    "backend",
    "control_plane",
    "deploy",
    "docs",
    "scripts",
    "README.md",
    ".env.example"
)
foreach ($path in $paths) {
    $source = Join-Path $root $path
    if (Test-Path $source) {
        Copy-Item -LiteralPath $source -Destination $releaseRoot -Recurse -Force
    }
}
Copy-Item -LiteralPath (Join-Path $root "web-doctor\dist") -Destination (Join-Path $releaseRoot "web-doctor\dist") -Recurse -Force
Copy-Item -LiteralPath (Join-Path $root "web-patient\dist") -Destination (Join-Path $releaseRoot "web-patient\dist") -Recurse -Force
Copy-Item -LiteralPath (Join-Path $root "web-console\dist") -Destination (Join-Path $releaseRoot "web-console\dist") -Recurse -Force

$resolvedRoot = (Resolve-Path -LiteralPath $root).Path
$resolvedRelease = (Resolve-Path -LiteralPath $releaseRoot).Path
if (-not $resolvedRelease.StartsWith($resolvedRoot, [System.StringComparison]::OrdinalIgnoreCase)) {
    throw "Release path escaped workspace: $resolvedRelease"
}

# Remove development-only artifacts from the release copy.
Get-ChildItem -LiteralPath $releaseRoot -Recurse -Directory -Filter "__pycache__" -ErrorAction SilentlyContinue | Remove-Item -Recurse -Force
Get-ChildItem -LiteralPath $releaseRoot -Recurse -Directory -Filter ".pytest_cache" -ErrorAction SilentlyContinue | Remove-Item -Recurse -Force

$files = Get-ChildItem -LiteralPath $releaseRoot -Recurse -File | Sort-Object FullName
$manifest = @{
    product = "MedAgent"
    version = $Version
    built_at = (Get-Date).ToUniversalTime().ToString("o")
    files = @($files | ForEach-Object {
        $relative = $_.FullName.Substring($releaseRoot.Length + 1).Replace("\", "/")
        [ordered]@{
            path = $relative
            sha256 = (Get-FileHash -LiteralPath $_.FullName -Algorithm SHA256).Hash.ToLower()
            size = $_.Length
        }
    })
}
$manifestPath = Join-Path $releaseRoot "release-manifest.json"
$manifestJson = $manifest | ConvertTo-Json -Depth 6
[IO.File]::WriteAllText($manifestPath, $manifestJson, [Text.UTF8Encoding]::new($false))

$zipPath = Join-Path $root (Join-Path $OutputDir "$releaseName.zip")
if (Test-Path $zipPath) { Remove-Item -LiteralPath $zipPath -Force }
Compress-Archive -Path (Join-Path $releaseRoot "*") -DestinationPath $zipPath -CompressionLevel Optimal

Write-Host "Release package: $zipPath" -ForegroundColor Green
Write-Host "Code signing is a separate release gate: sign installers/binaries with the hospital-approved certificate." -ForegroundColor Yellow