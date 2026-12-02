@echo off
rem The desktop app from source (no console window).
cd /d "%~dp0"
start "" ".venv\Scripts\pythonw.exe" app.py
