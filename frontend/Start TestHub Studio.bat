@echo off
title TestHub Automation Studio
cd /d "%~dp0"

:: ── first run: create a private environment and install dependencies ──
if not exist ".venv\Scripts\python.exe" (
    echo First-time setup — preparing TestHub Automation Studio, this takes about a minute...
    py -3 -m venv .venv 2>nul || python -m venv .venv
    ".venv\Scripts\python.exe" -m pip install --quiet --upgrade pip
    ".venv\Scripts\python.exe" -m pip install --quiet flask openpyxl
)

:: ── every run: launch (app.py opens the browser itself) ──
".venv\Scripts\python.exe" app.py
if errorlevel 1 pause
