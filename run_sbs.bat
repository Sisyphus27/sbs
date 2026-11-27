@echo off
REM Double-click launcher for the SBS local web app.
cd /d "%~dp0"
conda run --no-capture-output -n sbs python -m webapp
pause
