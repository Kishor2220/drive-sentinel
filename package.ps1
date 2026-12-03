$ErrorActionPreference = 'Stop'
$root = (Get-Location).Path
$target = Join-Path (Split-Path $root -Parent) 'Drive-Sentinel-Complete-Prototype.zip'
$skip = '\\.(git|venv|runtime|test-tmp|pytest_cache)\\|\\node_modules\\|\\__pycache__\\|\\models\\(cache|downloads)\\|\.(sqlite3?|pem|key|pfx|zip|log|err|pyc)$'
if (Test-Path $target) { Remove-Item -LiteralPath $target -Force }
$files = Get-ChildItem -LiteralPath $root -Recurse -File | Where-Object { $_.FullName -notmatch $skip }
Compress-Archive -LiteralPath $files.FullName -DestinationPath $target -CompressionLevel Optimal
Write-Host "Created $target"
