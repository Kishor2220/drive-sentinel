param([string]$Destination = (Join-Path (Split-Path $PSScriptRoot -Parent) 'Drive-Sentinel-Complete-Prototype.zip'))
$ErrorActionPreference = 'Stop'
if ((Get-Item -LiteralPath $PSScriptRoot).FullName -eq '') { throw 'Missing project directory.' }
Push-Location $PSScriptRoot
try {
    py -3 tools/package_release.py $Destination
    if ($LASTEXITCODE -ne 0) { throw 'Packaging failed.' }
} finally {
    Pop-Location
}
