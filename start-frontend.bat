@echo off
REM Starts the React frontend on http://localhost:5173
cd /d "%~dp0frontend"
if not exist node_modules (
  echo Installing frontend packages, first time only...
  call npm install
)
call npm run dev
pause
