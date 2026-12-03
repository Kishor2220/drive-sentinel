Get-CimInstance Win32_Process | Where-Object { $_.CommandLine -match 'uvicorn backend.app:app' } | ForEach-Object { Stop-Process -Id $_.ProcessId -Force }
Write-Host 'Drive Sentinel server processes stopped.'
