@echo off
rem Builds the desktop app without Python: dist\PravaahForge\PravaahForge.exe (copy the whole folder).
cd /d "%~dp0"
".venv\Scripts\python.exe" -m PyInstaller PravaahForge.spec --noconfirm
pause
