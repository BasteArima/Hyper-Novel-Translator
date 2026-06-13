# Packaging & release

The app ships as a **one-folder** PyInstaller build. End users get either an
**installer** (recommended) or a **portable .zip** (unzip and run, no install). The app
files are compiled Python bytecode inside the bundle — the source is not visible as
`.py` files.

## Windows (local)

```powershell
./scripts/build.ps1
```

Produces, under `backend/dist/`:
- `HyperNovelTranslator/` — the one-folder app (`HyperNovelTranslator.exe`).
- `HyperNovelTranslator-portable-win64.zip` — portable build.
- `HyperNovelTranslator-Setup-<version>.exe` — installer, **if Inno Setup 6 is installed**
  (https://jrsoftware.org/isdl.php). The installer adds Start-Menu/desktop shortcuts,
  an uninstaller, and an optional `.hnt` file association, and installs to
  `C:\Program Files\HyperNovelTranslator\`. Users never see the internal folder.

> WebView2 runtime: present on Windows 11 and current Windows 10. If a user lacks it,
> point them to Microsoft's Evergreen WebView2 installer (or bundle the bootstrapper
> in a future revision).

## macOS / Linux

PyInstaller is **not** a cross-compiler — build each OS on that OS:

```bash
cd frontend && npm ci && npm run build && cd ..
cd backend && uv sync && uv run pyinstaller packaging/hnt.spec --noconfirm
```

- macOS: the spec emits `dist/HyperNovelTranslator.app`; wrap it in a `.dmg`
  (`hdiutil create … -format UDZO`). Unsigned apps trigger Gatekeeper — right-click → Open,
  or sign/notarize later.
- Linux: distribute `dist/HyperNovelTranslator/` as a `.tar.gz` (AppImage optional later).
  Needs WebKitGTK at runtime (`libwebkit2gtk-4.1-0` / `-4.0-37`).

## CI (all three OSes)

`.github/workflows/release.yml` builds Windows/macOS/Linux on a `v*` tag (or manual
dispatch) and attaches the artifacts to the GitHub Release. That same Release feed powers
auto-update (see `hnt/update.py`).

## Notes

- Code signing is intentionally **not** set up yet (needs a paid certificate). Until then
  Windows SmartScreen / macOS Gatekeeper will warn on first run.
- OCR engines (the `ocr` extra) are heavy and **not** bundled by default. To ship OCR,
  add `uv sync --extra ocr` before PyInstaller and confirm the RapidOCR model files land
  in the bundle.
