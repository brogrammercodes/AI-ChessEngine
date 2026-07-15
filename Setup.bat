@echo off
REM =====================================================================
REM  AI-ChessEngine  -  ONE-CLICK FULL SETUP  (fresh machine friendly)
REM
REM  Installs EVERYTHING needed to run this project:
REM    1. Python 3.x        (if it is not already installed)
REM    2. pygame            (desktop game dependency)
REM    3. streamlit, matplotlib, numpy, pandas  (dashboard dependencies)
REM
REM  Run this ONCE on a new computer. After it finishes, use
REM  Play-Chess.bat (game) or Run-Dashboard.bat (browser dashboard).
REM =====================================================================
setlocal enabledelayedexpansion
cd /d "%~dp0"
title AI Chess Engine - Full Setup

echo(
echo  ==================================================
echo    AI Chess Engine  -  installing everything
echo  ==================================================
echo(

REM ---------------------------------------------------------------- #
REM  1. Try to locate a working Python
REM ---------------------------------------------------------------- #
call :find_python
if defined PYEXE (
    echo [OK] Found Python: "!PYEXE!"
    goto have_python
)

echo [INFO] Python was not found on this system. Installing it now...
echo(

REM ---------------------------------------------------------------- #
REM  2a. Preferred: install via winget (built into Windows 10/11)
REM ---------------------------------------------------------------- #
where winget >nul 2>&1
if %errorlevel%==0 (
    echo [INFO] Installing Python with winget ^(this can take a few minutes^)...
    winget install --id Python.Python.3.12 -e --source winget ^
        --accept-package-agreements --accept-source-agreements --scope user
) else (
    REM ------------------------------------------------------------ #
    REM  2b. Fallback: download the official installer and run it silently
    REM ------------------------------------------------------------ #
    echo [INFO] winget not available - downloading the Python installer...
    powershell -NoProfile -ExecutionPolicy Bypass -Command ^
      "$u='https://www.python.org/ftp/python/3.12.7/python-3.12.7-amd64.exe';" ^
      "$o=Join-Path $env:TEMP 'python-setup.exe';" ^
      "Write-Host 'Downloading' $u; Invoke-WebRequest -Uri $u -OutFile $o;" ^
      "Write-Host 'Running installer (silent)...';" ^
      "Start-Process -FilePath $o -ArgumentList '/quiet InstallAllUsers=0 PrependPath=1 Include_launcher=1' -Wait;" ^
      "Remove-Item $o -ErrorAction SilentlyContinue"
)

echo(
echo [INFO] Re-checking for Python after installation...
call :find_python
if not defined PYEXE (
    echo(
    echo  --------------------------------------------------------------
    echo   Python was installed, but this window still has the OLD PATH.
    echo   Please CLOSE this window and double-click Setup.bat again to
    echo   finish installing the project dependencies.
    echo  --------------------------------------------------------------
    echo(
    pause
    exit /b 0
)
echo [OK] Python is now available: "!PYEXE!"

:have_python
echo(
echo [STEP] Upgrading pip...
"!PYEXE!" -m pip install --upgrade pip

echo(
echo [STEP] Installing the desktop-game dependency (pygame)...
"!PYEXE!" -m pip install -r requirements.txt
if errorlevel 1 goto pip_fail

echo(
echo [STEP] Installing the dashboard dependencies (streamlit, matplotlib, numpy, pandas)...
"!PYEXE!" -m pip install -r requirements-dashboard.txt
if errorlevel 1 goto pip_fail

echo(
echo  ==================================================
echo    SUCCESS - everything is installed!
echo  ==================================================
echo(
echo   To play the desktop game :  double-click  Play-Chess.bat
echo   To open the dashboard    :  double-click  Run-Dashboard.bat
echo(
choice /C GDN /N /M "Launch now?  [G]ame  [D]ashboard  [N]othing: "
if errorlevel 3 goto end
if errorlevel 2 goto launch_dash
if errorlevel 1 goto launch_game

:launch_game
echo(
echo Starting the game...
"!PYEXE!" chessMain.py
goto end

:launch_dash
echo(
echo Starting the dashboard...
set PYTHONUTF8=1
"!PYEXE!" -m streamlit run app.py
goto end

:pip_fail
echo(
echo [ERROR] A dependency failed to install. Check your internet connection
echo         and the messages above, then run Setup.bat again.
pause
exit /b 1

:end
echo(
pause
exit /b 0

REM ================================================================== #
REM  Subroutine: locate a real Python and store its full path in PYEXE
REM  (uses `import sys` so the Microsoft Store stub is NOT falsely
REM   detected, and returns the absolute path so it is always quotable)
REM ================================================================== #
:find_python
set "PYEXE="
for /f "delims=" %%i in ('python -c "import sys;print(sys.executable)" 2^>nul') do set "PYEXE=%%i"
if defined PYEXE goto :eof
for /f "delims=" %%i in ('py -3 -c "import sys;print(sys.executable)" 2^>nul') do set "PYEXE=%%i"
if defined PYEXE goto :eof
for /f "delims=" %%p in ('dir /b /s "%LOCALAPPDATA%\Programs\Python\python.exe" 2^>nul') do set "PYEXE=%%p"
goto :eof
