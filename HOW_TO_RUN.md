# How to Run Fraud Intelligence Platform Enterprise v1.0

This guide covers how to install dependencies, launch the backend and frontend locally, configure optional security settings, and run verification checks. See also [RUN_PROJECT.md](file:///c:/fraud_detection/RUN_PROJECT.md) for extended operational details.

---

## 1. Prerequisites

- **Python 3.12+** (with `pip`)
- **Node.js 20+** and **npm**
- Repository root: `C:\fraud_detection`

---

## 2. First-Time Setup (Optional if Already Installed)

Install Python dependencies from the repository root:

```powershell
pip install -r requirements.txt
pip install -r requirements_phase1.txt
pip install -r requirements_phase2.txt
pip install -r requirements_phase3.txt
```

Install frontend dependencies inside `frontend/`:

```powershell
cd frontend
npm install
```

---

## 3. Quick Start (Recommended on Windows)

Use either unified launcher from `C:\fraud_detection`:

- **PowerShell:**
  ```powershell
  .\start_platform.ps1
  ```
- **Command Prompt / Explorer:** Double-click `start_platform.bat`

Both launchers start:
1. FastAPI Backend on `http://127.0.0.1:8000`
2. Vite React Frontend on `http://127.0.0.1:5173`

---

## 4. Manual Launch (Two Terminals)

### Terminal 1 — FastAPI Backend
From `C:\fraud_detection`:

```powershell
python -m uvicorn fraud_platform.api.app:app --host 127.0.0.1 --port 8000 --reload
```

> **Windows Note:** Always invoke `python -m uvicorn ...` (or `python run_server.py` without reload). On hosts with Windows Application Control enabled, running `uvicorn.exe` directly may be blocked.

### Terminal 2 — React + Vite Frontend
From `C:\fraud_detection\frontend`:

```powershell
npm run dev -- --host 127.0.0.1 --port 5173
```

---

## 5. Access URLs

- **Web Console:** `http://localhost:5173/` (or `http://127.0.0.1:5173/`)
- **Backend Health Check:** `http://127.0.0.1:8000/health`
- **Interactive API Docs (Swagger UI):** `http://127.0.0.1:8000/docs`
- **WebSocket Live Stream:** `ws://127.0.0.1:8000/ws/stream`

---

## 6. Environment Configuration & Auth Mode (Optional)

By default (`FRAUD_AUTH_REQUIRED=false`), local development mode is enabled so the UI connects without login tokens.

For shared or authenticated runs, review [.env.example](file:///c:/fraud_detection/.env.example) and set environment variables before starting the backend:

```powershell
$env:FRAUD_AUTH_REQUIRED = "true"
$env:FRAUD_JWT_SECRET = "<your-random-secret>"
$env:FRAUD_API_KEYS = "viewer_key:viewer,analyst_key:analyst,admin_key:admin"
$env:FRAUD_CORS_ORIGINS = "http://localhost:5173,http://127.0.0.1:5173"
$env:FRAUD_RATE_LIMIT_ENABLED = "true"
python -m uvicorn fraud_platform.api.app:app --host 127.0.0.1 --port 8000
```

Optional isolation variables for testing without modifying `fraud_platform.db` or `data/`:
- `FRAUD_DATABASE_URL` (e.g. `sqlite:///C:/temp/test_platform.db`)
- `FRAUD_DATA_DIR` (custom directory for `uploads/`, `exports/`, and `reports/`)

---

## 7. Production Frontend Build & Tests

### Frontend (`cd frontend`)
```powershell
npm run typecheck   # TypeScript verification (tsc --noEmit)
npm run test        # Vitest component & service tests
npm run build       # TypeScript + Vite production bundle (dist/)
npm run preview     # Preview production bundle on http://localhost:4173
```

### Backend (`C:\fraud_detection`)
```powershell
python -m pytest tests_platform/ -v   # Platform Phase 1-6 test suite
python -m pytest tests/ -v            # Legacy research baseline suite
```
