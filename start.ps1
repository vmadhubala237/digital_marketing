# Starts MARKETMIND AI Backend (port 8000) and Frontend (port 5173)
$root = Split-Path -Parent $MyInvocation.MyCommand.Path

Write-Host "Starting MARKETMIND AI Backend on http://127.0.0.1:8000 ..." -ForegroundColor Cyan
Start-Process powershell -ArgumentList "-NoExit", "-Command", "Set-Location '$root\backend'; .\.venv\Scripts\python.exe run.py"

Start-Sleep -Seconds 2

Write-Host "Starting MARKETMIND AI Frontend on http://localhost:5173 ..." -ForegroundColor Green
Start-Process powershell -ArgumentList "-NoExit", "-Command", "Set-Location '$root\frontend'; npm run dev"

Write-Host "Both servers launched! Open http://localhost:5173 in your browser." -ForegroundColor Yellow
Write-Host "Demo account: demo@marketmind.ai / MarketMind2026!" -ForegroundColor Gray
