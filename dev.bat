@echo off
rem Development: API with auto-reload on :8765 and the Vite dev server with hot reload on :5173.
start "Bandwise API" cmd /k "cd /d %~dp0 && uv run --project services/local_api uvicorn app.main:app --app-dir services/local_api --host 127.0.0.1 --port 8765 --reload --reload-dir services/local_api/app"
start "Bandwise Web" cmd /k "cd /d %~dp0apps\web && npm run dev"
timeout /t 4 >nul
start http://localhost:5173
