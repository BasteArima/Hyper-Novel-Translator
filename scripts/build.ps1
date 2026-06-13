# Builds the frontend, packages the desktop app with PyInstaller (one-folder),
# then produces a portable .zip and — if Inno Setup is installed — a Windows installer.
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
$ver = (uv run python -c "import hnt; print(hnt.__version__)").Trim()
Pop-Location

$dist = "$root/backend/dist/HyperNovelTranslator"
Write-Host "==> App: $dist/HyperNovelTranslator.exe  (v$ver)"

# Portable zip (one-folder, no install needed).
$zip = "$root/backend/dist/HyperNovelTranslator-portable-win64.zip"
if (Test-Path $zip) { Remove-Item $zip }
Compress-Archive -Path "$dist/*" -DestinationPath $zip
Write-Host "==> Portable: $zip"

# Installer (optional — requires Inno Setup 6).
$iscc = "${env:ProgramFiles(x86)}\Inno Setup 6\ISCC.exe"
if (Test-Path $iscc) {
  & $iscc "/DMyAppVersion=$ver" "$root/backend/packaging/installer.iss"
  Write-Host "==> Installer: $root/backend/dist/HyperNovelTranslator-Setup-$ver.exe"
} else {
  Write-Host '==> Inno Setup не найден — установщик пропущен (portable-зип готов).'
  Write-Host '    Поставь Inno Setup 6 (https://jrsoftware.org/isdl.php) и запусти снова.'
}
