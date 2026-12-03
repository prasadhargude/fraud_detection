# Fraud Intelligence Platform Enterprise v1.0 - PowerShell Launcher
Write-Host "=====================================================================" -ForegroundColor Cyan
Write-Host " Fraud Intelligence Platform Enterprise v1.0 - Unified Launcher" -ForegroundColor Cyan
Write-Host "=====================================================================" -ForegroundColor Cyan
Write-Host ""

$root = $PSScriptRoot
Set-Location $root

Write-Host "[1/2] Launching FastAPI Backend on http://127.0.0.1:8000 ..." -ForegroundColor Green
Start-Process powershell -ArgumentList "-NoExit", "-Command", "Set-Location '$root'; python -m uvicorn fraud_platform.api.app:app --host 127.0.0.1 --port 8000 --reload"

Write-Host "[2/2] Launching Vite React Frontend on http://127.0.0.1:5173 ..." -ForegroundColor Green
Start-Process powershell -ArgumentList "-NoExit", "-Command", "Set-Location '$root\frontend'; npm run dev -- --host 127.0.0.1 --port 5173"

Write-Host ""
Write-Host "Both servers launched successfully!" -ForegroundColor Yellow
Write-Host " - Frontend Console:  http://localhost:5173/" -ForegroundColor White
Write-Host " - Backend API Health: http://localhost:8000/health" -ForegroundColor White
Write-Host " - Swagger API Docs:  http://localhost:8000/docs" -ForegroundColor White
Write-Host ""
