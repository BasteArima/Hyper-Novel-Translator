# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller spec for HyperNovelTranslator (one-folder Windows build).

Build from the backend/ directory:

    uv run pyinstaller packaging/hnt.spec --noconfirm

Produces dist/HyperNovelTranslator/HyperNovelTranslator.exe
"""

import os

from PyInstaller.utils.hooks import collect_all, collect_submodules

# Absolute anchors so paths don't depend on the current working directory.
SPEC_DIR = SPECPATH  # backend/packaging  (injected by PyInstaller)  # noqa: F821
BACKEND = os.path.dirname(SPEC_DIR)
ROOT = os.path.dirname(BACKEND)

datas = []
binaries = []
hiddenimports = []

# Packages that ship data files / native DLLs or use dynamic imports.
for pkg in ("webview", "clr_loader", "alembic"):
    pkg_datas, pkg_binaries, pkg_hidden = collect_all(pkg)
    datas += pkg_datas
    binaries += pkg_binaries
    hiddenimports += pkg_hidden

hiddenimports += collect_submodules("uvicorn")
# Models must be importable so Alembic/SQLAlchemy metadata is registered.
hiddenimports += ["hnt.db.app_models", "hnt.db.project_models"]

# App data: Alembic migration scripts and the built frontend.
datas += [
    (os.path.join(BACKEND, "src", "hnt", "db", "migrations"), "hnt/db/migrations"),
    (os.path.join(BACKEND, "src", "hnt", "assets"), "hnt/assets"),
    (os.path.join(ROOT, "frontend", "dist"), "frontend_dist"),
]

a = Analysis(
    [os.path.join(SPEC_DIR, "entry.py")],
    pathex=[os.path.join(BACKEND, "src")],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    runtime_hooks=[],
    excludes=["tkinter"],
    noarchive=False,
)

pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="HyperNovelTranslator",
    debug=False,
    strip=False,
    upx=False,
    console=False,
)

coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    name="HyperNovelTranslator",
)

# On macOS, wrap the one-folder build into a proper .app bundle (CI turns it into a .dmg).
import sys  # noqa: E402

if sys.platform == "darwin":
    app = BUNDLE(  # noqa: F821 — BUNDLE injected by PyInstaller
        coll,
        name="HyperNovelTranslator.app",
        icon=None,
        bundle_identifier="com.hypernoveltranslator.app",
    )
