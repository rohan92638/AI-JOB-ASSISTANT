@echo off
REM Saves your JSearch + Adzuna keys into backend\.env (hidden typing) and tests them.
cd /d "%~dp0"
call venv\Scripts\activate.bat
cd backend
python scripts\set_api_keys.py
pause
