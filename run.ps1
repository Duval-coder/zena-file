$ErrorActionPreference = 'Stop'
if (-not (Test-Path .venv\Scripts\python.exe)) { Write-Host 'Run .\setup.ps1 first.'; exit 1 }
.\.venv\Scripts\python.exe app.py
