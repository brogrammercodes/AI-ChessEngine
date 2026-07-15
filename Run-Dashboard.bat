@echo off
REM =====================================================================
REM  AI-ChessEngine  -  Streamlit dashboard launcher
REM  - Verifies Python is installed
REM  - Installs streamlit/matplotlib/pandas ONLY if missing
REM  - Opens the browser dashboard (app.py)
REM =====================================================================
setlocal
cd /d "%~dp0"
title AI Chess Engine - Dashboard

echo(
echo  ============================================
echo    AI Chess Engine  -  Streamlit dashboard
echo  ============================================
echo(

python --version >nul 2>&1
if errorlevel 1 (
    echo [ERROR] Python was not found on your PATH.
    echo         Install Python 3.x from https://www.python.org/downloads/
    pause
    exit /b 1
)

REM --- Check the web-app dependencies --------------------------------
python -c "import streamlit, matplotlib, numpy, pandas" >nul 2>&1
if errorlevel 1 (
    echo [INFO] Web dependencies missing. Installing ...
    python -m pip install --upgrade pip >nul 2>&1
    python -m pip install streamlit matplotlib numpy pandas
    if errorlevel 1 (
        echo [ERROR] Dependency installation failed. See messages above.
        pause
        exit /b 1
    )
    echo [OK] Dependencies installed.
) else (
    echo [OK] Dependencies already installed - skipping install.
)

echo(
echo  Opening dashboard in your browser (http://localhost:8501) ...
echo  Press Ctrl+C in this window to stop the server.
echo(
set PYTHONUTF8=1
python -m streamlit run app.py

endlocal
