$ErrorActionPreference = 'Stop'
if (-not (Test-Path .venv\Scripts\python.exe)) { throw 'Run .\setup.ps1 first.' }
& .\.venv\Scripts\python.exe -m unittest discover -s tests -v
if (Get-Command npm -ErrorAction SilentlyContinue) { npm --prefix ui test; npm --prefix ui run build }
