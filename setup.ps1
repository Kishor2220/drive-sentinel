$ErrorActionPreference = 'Stop'
$python = Get-Command py -ErrorAction SilentlyContinue
if (-not $python) { throw 'Install Python 3.13 or later, then rerun setup.ps1.' }
if (-not (Test-Path .venv\Scripts\python.exe)) { py -3.13 -m venv .venv }
& .\.venv\Scripts\python.exe -m pip install --upgrade pip
& .\.venv\Scripts\python.exe -m pip install -r requirements.txt
& .\.venv\Scripts\python.exe tools\fetch_models.py
Write-Host 'Setup complete. Run .\start.ps1'
