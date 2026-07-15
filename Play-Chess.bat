@echo off
REM =====================================================================
REM  AI-ChessEngine  -  Smart launcher (pygame desktop game)
REM  - Verifies Python is installed
REM  - Installs dependencies from requirements.txt ONLY if missing
REM  - Launches the game (chessMain.py)
REM =====================================================================
setlocal
cd /d "%~dp0"
title AI Chess Engine

echo(
echo  ============================================
echo    AI Chess Engine  -  starting up
echo  ============================================
echo(

REM --- 1. Make sure Python is available -------------------------------
python --version >nul 2>&1
if errorlevel 1 (
    echo [ERROR] Python was not found on your PATH.
    echo         Install Python 3.x from https://www.python.org/downloads/
    echo         and tick "Add Python to PATH" during setup.
    echo(
    pause
    exit /b 1
)

REM --- 2. Check whether pygame (the only dependency) is present -------
python -c "import pygame" >nul 2>&1
if errorlevel 1 (
    echo [INFO] Dependencies missing. Installing from requirements.txt ...
    python -m pip install --upgrade pip >nul 2>&1
    python -m pip install -r requirements.txt
    if errorlevel 1 (
        echo [ERROR] Dependency installation failed. See messages above.
        pause
        exit /b 1
    )
    echo [OK] Dependencies installed.
) else (
    echo [OK] Dependencies already installed - skipping install.
)

REM --- 3. Launch the game --------------------------------------------
echo(
echo  Launching game window...
echo    Play as White with the mouse.  Press Z to undo, R to reset.
echo(
python chessMain.py
if errorlevel 1 (
    echo(
    echo [ERROR] The game exited with an error. See messages above.
    pause
    exit /b 1
)

endlocal
