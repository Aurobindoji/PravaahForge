@echo off
rem Builds the setup of the desktop app: dist\PravaahForge_Setup_<version>.exe - the app packed by PyInstaller
rem and Microsoft's WebView2 bootstrapper (run only where WebView2 is missing). Needs Inno Setup 6
rem (winget install JRSoftware.InnoSetup) and this app's .venv (pip install -r requirements-lock.txt).
cd /d "%~dp0"
".venv\Scripts\python.exe" -m PyInstaller PravaahForge.spec --noconfirm || goto :fail
if not exist "installer\redist\MicrosoftEdgeWebview2Setup.exe" (
  mkdir "installer\redist" 2>nul
  powershell -NoProfile -Command "Invoke-WebRequest -Uri 'https://go.microsoft.com/fwlink/p/?LinkId=2124703' -OutFile 'installer\redist\MicrosoftEdgeWebview2Setup.exe' -UseBasicParsing" || goto :fail
)
set "ISCC=%LOCALAPPDATA%\Programs\Inno Setup 6\ISCC.exe"
if not exist "%ISCC%" set "ISCC=%ProgramFiles(x86)%\Inno Setup 6\ISCC.exe"
if not exist "%ISCC%" set "ISCC=%ProgramFiles%\Inno Setup 6\ISCC.exe"
if not exist "%ISCC%" (echo Inno Setup 6 not found - winget install JRSoftware.InnoSetup & goto :fail)
rem the version: launcher\about.py APP_VERSION, the one place of it
for /f "usebackq delims=" %%v in (`".venv\Scripts\python.exe" -c "from launcher.about import APP_VERSION as v; print(v)"`) do set "APPVER=%%v"
if "%APPVER%"=="" (echo version not read from launcher\about.py & goto :fail)
"%ISCC%" /DAppVersion=%APPVER% installer\PravaahForge.iss || goto :fail
echo.
echo Setup: dist\PravaahForge_Setup_%APPVER%.exe
pause
exit /b 0
:fail
echo.
echo *** build failed
pause
exit /b 1
