$ErrorActionPreference = 'Stop'
if (-not (Test-Path .venv\Scripts\python.exe)) { throw 'Run .\setup.ps1 first.' }
$runtime = if ($env:DRIVE_SENTINEL_DATA) { $env:DRIVE_SENTINEL_DATA } else { Join-Path $PSScriptRoot '.runtime' }
& (Join-Path $PSScriptRoot 'tools\prepare_runtime.ps1') -Directory $runtime
& .\.venv\Scripts\python.exe -m uvicorn backend.app:app --host 127.0.0.1 --port 8000
