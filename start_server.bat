@echo off  ##terminal used python error 
echo Starting Expense Tracker Backend Server...
echo.

REM Set the Python path to current directory
set PYTHONPATH=%CD%  REM cspell:disable-line

REM Check if Python is available
python --version >nul 2>&1
if errorlevel 1 (  REM cspell:disable-line
    echo Error: Python is not installed or not in PATH
    echo Please install Python 3.8+ and try again
    pause
    exit /b 1
)

REM Check if required packages are installed
python -c "import fastapi, uvicorn" >nul 2>&1  REM cspell:disable-line
if errorlevel 1 (  REM cspell:disable-line
    echo Installing required packages...
    pip install -r requirements.txt
    if errorlevel 1 (  REM cspell:disable-line
        echo Error: Failed to install packages
        pause
        exit /b 1
    )
)

REM Start the server
echo Starting server...
python start_server.py

pause