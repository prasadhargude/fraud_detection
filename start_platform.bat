@echo off
echo =====================================================================
echo  Fraud Intelligence Platform Enterprise v1.0 - Unified Launcher
echo =====================================================================
echo.

cd /d "%~dp0"

echo [1/2] Starting FastAPI Backend on http://127.0.0.1:8000 ...
start "Fraud Platform - Backend (FastAPI)" cmd /k "python -m uvicorn fraud_platform.api.app:app --host 127.0.0.1 --port 8000 --reload"

echo [2/2] Starting Vite React Frontend on http://127.0.0.1:5173 ...
start "Fraud Platform - Frontend (Vite)" cmd /k "cd frontend && npm run dev -- --host 127.0.0.1 --port 5173"

echo.
echo Both servers have been launched in separate windows!
echo  - Frontend Web Console: http://localhost:5173/
echo  - Backend API Health:   http://localhost:8000/health
echo  - Interactive API Docs: http://localhost:8000/docs
echo.
echo Keep this window open or close it. Press any key to exit launcher.
pause >nul
