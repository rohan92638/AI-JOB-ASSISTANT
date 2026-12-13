@echo off
REM Starts the FastAPI backend on http://localhost:8000
cd /d "%~dp0"
call venv\Scripts\activate.bat
cd backend
uvicorn app.main:app --reload
pause
