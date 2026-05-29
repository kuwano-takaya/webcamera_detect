@echo off
title Gesture PC Control - Control Enabled
cd /d "%~dp0"
echo Starting PC control mode...
echo Control starts OFF inside the app.
echo Hold open_palm to enable control. Hold fist to disable control.
echo Move mouse to the top-left corner for PyAutoGUI failsafe.
echo Press ESC or q in the camera window to quit.
echo.
if exist ".venv_runtime\Scripts\python.exe" (
  ".venv_runtime\Scripts\python.exe" main.py --debug
) else (
  echo ERROR: .venv_runtime was not found.
  echo Please run setup again.
)
echo.
echo Window finished. Press any key to close.
pause >nul
