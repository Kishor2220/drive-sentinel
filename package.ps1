$ErrorActionPreference = 'Stop'
$root = (Resolve-Path (Get-Location)).Path
$target = Join-Path (Split-Path $root -Parent) 'Drive-Sentinel-Complete-Prototype.zip'
$skip = '\\.(git|venv|runtime|test-tmp|pytest_cache)\\|\\node_modules\\|\\__pycache__\\|\\models\\(cache|downloads)\\|\.(sqlite3?|pem|key|pfx|zip|log|err|pyc)$'
if (Test-Path $target) { Remove-Item -LiteralPath $target -Force }
$stage = Join-Path ([IO.Path]::GetTempPath()) ('drive-sentinel-package-' + [guid]::NewGuid().ToString('N'))
try {
    $packageRoot = Join-Path $stage 'drive-sentinel'
    New-Item -ItemType Directory -Force $packageRoot | Out-Null
    foreach ($file in Get-ChildItem -LiteralPath $root -Recurse -File | Where-Object { $_.FullName -notmatch $skip }) {
        $relative = $file.FullName.Substring($root.Length).TrimStart([char]'\')
        $destination = Join-Path $packageRoot $relative
        New-Item -ItemType Directory -Force (Split-Path $destination -Parent) | Out-Null
        Copy-Item -LiteralPath $file.FullName -Destination $destination
    }
    if (Test-Path $target) { Remove-Item -LiteralPath $target -Force }
    Compress-Archive -LiteralPath $packageRoot -DestinationPath $target -CompressionLevel Optimal
    Write-Host "Created $target"
} finally {
    if (Test-Path $stage) { Remove-Item -LiteralPath $stage -Recurse -Force }
}
