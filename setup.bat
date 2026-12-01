@echo off
rem PeakCut setup for Windows: run once on a new computer (double-click, or type setup.bat in this folder).
rem 1. makes a private Python environment in .venv
rem 2. installs the Python packages from requirements.txt
rem 3. downloads everything else: speech model, 3D models, voices, movements, sounds, music, background sounds
rem    and the CMU movements (about 5 GB downloaded and 6 GB kept, first time only)
rem Safe to run again: whatever is already there is kept.
setlocal
cd /d "%~dp0"

where py >nul 2>nul && (set "PY=py -3") || (set "PY=python")
%PY% --version >nul 2>nul || (
  echo Python was not found. Install Python 3.10 or newer from https://www.python.org/downloads/
  echo and tick "Add python.exe to PATH" during the install, then run setup.bat again.
  pause & exit /b 1
)

if not exist ".venv\Scripts\python.exe" (
  echo Making the Python environment in .venv ...
  %PY% -m venv .venv || (echo Could not make the Python environment. & pause & exit /b 1)
)

echo Installing the Python packages ...
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -r requirements.txt || (echo Installing the packages failed. & pause & exit /b 1)

echo Downloading the models, voices and libraries ...
.\.venv\Scripts\python.exe -m studio.fetch_assets

echo.
echo Setup finished. Start PeakCut with start.bat
pause
