@echo off
setlocal
cd /d "%~dp0"

echo ============================================
echo   Koma Studio - Windows Launcher
echo ============================================

where python >nul 2>nul
if errorlevel 1 (
  echo [ERROR] Python is not installed or not on PATH.
  echo Download Python 3.10+ from https://www.python.org/downloads/
  echo Make sure to check "Add Python to PATH" during install.
  pause
  exit /b 1
)

if not exist ".venv\Scripts\python.exe" (
  echo Creating virtual environment...
  python -m venv .venv
  if errorlevel 1 (
    echo [ERROR] Failed to create .venv
    pause
    exit /b 1
  )
)

echo Installing / verifying Python packages...
".venv\Scripts\python.exe" -m pip install --upgrade pip >nul
".venv\Scripts\python.exe" -m pip install -r requirements.txt
if errorlevel 1 (
  echo [ERROR] Failed to install dependencies.
  pause
  exit /b 1
)

where ffmpeg >nul 2>nul
if errorlevel 1 (
  echo [WARN] FFmpeg was not found on PATH.
  echo Preview and Storyboard will work, but MP4 rendering needs FFmpeg.
  echo Install with: winget install Gyan.FFmpeg
  echo.
)

echo Starting Koma Studio on http://127.0.0.1:8765 ...
start "" "http://127.0.0.1:8765"
".venv\Scripts\uvicorn.exe" backend.server:app --host 127.0.0.1 --port 8765
pause
