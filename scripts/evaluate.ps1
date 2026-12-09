$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
Set-Location $root
$env:PYTHONPATH = ((Resolve-Path backend).Path + ";" + (Resolve-Path .).Path)
.\.venv\Scripts\python.exe -m eval.harness --dataset backend\eval\sample_cases.json --out data\eval-report.json