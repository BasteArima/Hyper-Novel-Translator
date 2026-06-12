@echo off
setlocal
cd /d "%~dp0"
echo === Installing backend dependencies (uv) ===
pushd backend
uv sync
popd
echo === Installing frontend dependencies (npm) ===
pushd frontend
call npm install
call npm run build
popd
echo.
echo Setup complete. Double-click start.bat to launch the app.
pause
