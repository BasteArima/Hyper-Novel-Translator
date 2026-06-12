# Starts the backend API and the Vite dev server in separate terminals.
# Usage:  ./scripts/dev.ps1
$ErrorActionPreference = 'Stop'
$root = Split-Path $PSScriptRoot -Parent

Start-Process pwsh -ArgumentList '-NoExit', '-Command', "Set-Location '$root/backend'; uv run hnt-api"
Start-Process pwsh -ArgumentList '-NoExit', '-Command', "Set-Location '$root/frontend'; npm run dev"

Write-Host ''
Write-Host 'Backend:  http://127.0.0.1:8756/api/health'
Write-Host 'Frontend: http://localhost:5173'
Write-Host ''
Write-Host 'Открой http://localhost:5173 в браузере, либо запусти десктоп-окно поверх dev-сервера:'
Write-Host "  cd backend; `$env:HNT_DESKTOP_URL='http://localhost:5173'; uv run hnt"
