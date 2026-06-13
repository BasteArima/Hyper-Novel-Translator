@echo off
setlocal
cd /d "%~dp0"
echo === Stopping any running app instance ===
taskkill /IM HyperNovelTranslator.exe /F >nul 2>&1
taskkill /IM hnt.exe /F >nul 2>&1
echo === Building frontend ===
pushd frontend
call npm run build
if errorlevel 1 (
  echo.
  echo *** FRONTEND BUILD FAILED - fix the error above, then re-run start.bat ***
  popd
  pause
  exit /b 1
)
popd
echo === Launching HyperNovelTranslator (window opens; this console will close) ===
rem Launch the app detached with a hidden console, then let this window close.
powershell -NoProfile -Command "Start-Process -FilePath 'uv' -ArgumentList 'run','hnt' -WorkingDirectory '%~dp0backend' -WindowStyle Hidden"
exit /b 0
