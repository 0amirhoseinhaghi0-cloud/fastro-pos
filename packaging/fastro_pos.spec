# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller spec for FastRO POS (one-folder build, windowed).

Build from the repo root:
    pyinstaller packaging/fastro_pos.spec --noconfirm --distpath dist --workpath build
Result: dist/FastROPOS/FastROPOS.exe (all Python deps + fonts bundled, offline).
"""
import os

ROOT = os.path.abspath(os.path.join(SPECPATH, ".."))
ASSETS = os.path.join(ROOT, "fastro_pos", "assets")

a = Analysis(
    [os.path.join(ROOT, "main.py")],
    pathex=[ROOT],
    binaries=[],
    datas=[
        (os.path.join(ASSETS, "fonts"), "fastro_pos/assets/fonts"),
        (os.path.join(ASSETS, "images"), "fastro_pos/assets/images"),
        (os.path.join(ASSETS, "app.ico"), "fastro_pos/assets"),
    ],
    hiddenimports=[],
    hookspath=[],
    runtime_hooks=[],
    excludes=["tkinter", "matplotlib", "numpy"],
    noarchive=False,
)
pyz = PYZ(a.pure, a.zipped_data)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="FastROPOS",
    debug=False,
    strip=False,
    upx=False,
    console=False,
    icon=os.path.join(ASSETS, "app.ico"),
)

coll = COLLECT(
    exe,
    a.binaries,
    a.zipfiles,
    a.datas,
    strip=False,
    upx=False,
    name="FastROPOS",
)
