# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller spec for the portable Malspark one-file build.

Build with:
    pyinstaller malspark-portable.spec

Or via the build script:
    python scripts/build_portable.py --onefile
"""

import sys
from pathlib import Path

block_cipher = None

a = Analysis(
    ["src/malspark/cli.py"],
    pathex=["src"],
    binaries=[],
    datas=[
        ("data", "data"),
        ("src/malspark/agents/prompts", "malspark/agents/prompts"),
    ],
    hiddenimports=[
        "malspark.providers.static.generic_mcp",
        "malspark.providers.static.capa_yara",
        "malspark.providers.static.null",
        "malspark.providers.static.r2",
        "malspark.providers.static.ghidra.provider",
    ],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    win_no_prefer_redirects=False,
    win_private_assemblies=False,
    cipher=block_cipher,
    noarchive=False,
)

# Collect data files from packages with embedded data.
from PyInstaller.utils.hooks import collect_all

for pkg in ["rfc3987_syntax"]:
    tmp_ret = collect_all(pkg)
    a.datas += tmp_ret[0]
    a.binaries += tmp_ret[1]
    a.hiddenimports += tmp_ret[2]

pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.zipfiles,
    a.datas,
    [],
    name="malspark-portable",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=True,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)
