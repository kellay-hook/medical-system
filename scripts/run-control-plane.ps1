$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
Set-Location $root
$env:PYTHONPATH = ((Resolve-Path backend).Path + ";" + (Resolve-Path .).Path)
.\.venv\Scripts\python.exe -m uvicorn control_plane.app.main:app --host 127.0.0.1 --port 8100