@echo off
title Gesture PC Control - Detect Only
cd /d "%~dp0"
echo Starting detect-only mode...
echo No mouse or keyboard control will be executed.
echo.
if exist ".venv_runtime\Scripts\python.exe" (
  ".venv_runtime\Scripts\python.exe" main.py --no-control --debug
) else (
  echo ERROR: .venv_runtime was not found.
  echo Please run setup again.
)
echo.
echo Window finished. Press any key to close.
pause >nul
