$ErrorActionPreference = 'Stop'
if (-not (Test-Path .venv\Scripts\python.exe)) { throw 'Run .\setup.ps1 first.' }
& .\.venv\Scripts\python.exe tools\measure_camera_latency.py @args
