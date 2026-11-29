@echo off
rem Starts PeakCut on Windows (double-click, or type start.bat in this folder), then open http://127.0.0.1:8765
rem   start.bat       the normal way
rem   start.bat dev   while changing PeakCut's code: it restarts by itself whenever a code file changes
rem Run setup.bat once first. Close this window (or press Ctrl+C) to stop PeakCut.
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  echo PeakCut is not set up yet: run setup.bat first.
  pause & exit /b 1
)
if /i "%~1"=="dev" (
  set PEAKCUT_AUTO_RELOAD=1
  echo Starting PeakCut at http://127.0.0.1:8765 ^(restarts by itself when code changes^) ...
) else (
  echo Starting PeakCut at http://127.0.0.1:8765 ...
  start "" /b cmd /c "timeout /t 5 /nobreak >nul & start http://127.0.0.1:8765"
)
.\.venv\Scripts\python.exe -m studio.server
pause
