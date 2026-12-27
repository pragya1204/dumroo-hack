@echo off
rem Double-click this file to start everything on Windows.
cd /d "%~dp0"
if not exist .venv\Scripts\python.exe (
    echo Setting up for the first time. This can take a minute...
    python -m venv .venv
    .venv\Scripts\python -m pip install -q -r backend\requirements.txt
)
.venv\Scripts\python start.py
pause
