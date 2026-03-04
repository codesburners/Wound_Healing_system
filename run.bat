
@echo off
echo Starting Wound Healing System...

start "Backend Server" cmd /k "cd backend && ..\venv\Scripts\activate && python -m uvicorn main:app --reload --port 8001"
start "Frontend Server" cmd /k "cd frontend && npm run dev"

echo Backend and Frontend have been started in separate windows.
echo Backend URL: http://localhost:8001
echo Frontend URL: http://localhost:3000
echo Note: Backend port changed to 8001 to avoid conflict with Splunk (port 8000).
