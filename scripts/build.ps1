# Builds the frontend, then packages the desktop app with PyInstaller.
# Usage:  ./scripts/build.ps1
$ErrorActionPreference = 'Stop'
$root = Split-Path $PSScriptRoot -Parent

Write-Host '==> Building frontend...'
Push-Location "$root/frontend"
npm install
npm run build
Pop-Location

Write-Host '==> Packaging desktop app...'
Push-Location "$root/backend"
uv sync
uv run pyinstaller packaging/hnt.spec --noconfirm
Pop-Location

Write-Host ''
Write-Host "Готово: $root/backend/dist/HyperNovelTranslator/HyperNovelTranslator.exe"
