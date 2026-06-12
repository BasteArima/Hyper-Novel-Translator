@echo off
setlocal
cd /d "%~dp0"
echo === Building frontend (fast) ===
pushd frontend
call npm run build
popd
echo === Launching HyperNovelTranslator ===
cd backend
uv run hnt
