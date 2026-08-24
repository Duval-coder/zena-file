$ErrorActionPreference = 'Stop'
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\pip.exe install -r requirements.txt
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
Write-Host "Setup complete. Start MySQL in XAMPP, edit .env if needed, then run .\run.ps1"
