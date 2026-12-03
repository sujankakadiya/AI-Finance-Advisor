@echo off
echo Starting Expense Tracker...
echo.

REM Start backend server
echo [1/2] Starting Backend Server...
start "Backend Server" cmd /k "python run_server.py"

REM Wait 3 seconds for server to start
timeout /t 3 /nobreak >nul

REM Open frontend in browser
echo [2/2] Opening Frontend...
start "" "frontend\login.html"

echo.
echo ===================================
echo   Expense Tracker Started!
echo ===================================
echo.
echo Backend: http://127.0.0.1:8000
echo Frontend: Opened in browser
echo.
echo Press Ctrl+C in Backend Server window to stop
echo.
pause
