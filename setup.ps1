$ErrorActionPreference = 'Stop'
$python = Get-Command py -ErrorAction SilentlyContinue
if (-not $python) { throw 'Install Python 3.11 or 3.13, then rerun setup.ps1.' }
if (-not (Test-Path .venv\Scripts\python.exe)) { py -3.11 -m venv .venv
    if ($LASTEXITCODE -ne 0) { py -3.13 -m venv .venv }
    if ($LASTEXITCODE -ne 0) { throw 'Could not create the Python environment.' } }
& .\.venv\Scripts\python.exe -m pip install --upgrade pip
& .\.venv\Scripts\python.exe -m pip install -r requirements.txt
& .\.venv\Scripts\python.exe tools\fetch_models.py
if ($LASTEXITCODE -ne 0) { throw 'Model setup failed.' }
Write-Host 'Setup complete. Run .\start.ps1'
