@echo off
REM One-time setup: installs the backend's Python packages into venv (~1.5-2 GB)
cd /d "%~dp0"
call venv\Scripts\activate.bat
python -m pip install --upgrade pip
pip install torch --index-url https://download.pytorch.org/whl/cpu
pip install -r backend\requirements.txt
if not exist backend\.env copy backend\.env.example backend\.env
echo.
echo ===== Running backend tests =====
cd backend
pytest -q
echo.
echo Setup finished. You can close this window and run start-backend.bat
pause
