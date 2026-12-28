# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller build spec for ScreenChurch.

Build target: Windows GUI application without debug/terminal console.
The VLC application itself is not bundled; install VLC Media Player 64-bit on
machines that will reproduce videos.

PyInstaller's own hooks collect the Qt modules the code imports. Do not go back
to collect_submodules("PyQt5"): it brings dozens of unused Qt modules.
"""

import os

from PyInstaller.utils.win32.versioninfo import (
    FixedFileInfo,
    StringFileInfo,
    StringStruct,
    StringTable,
    VarFileInfo,
    VarStruct,
    VSVersionInfo,
)

with open(os.path.join(SPECPATH, "VERSION"), encoding="utf-8") as handle:
    version = handle.read().strip()
numbers = tuple(int(part) for part in version.split(".")) + (0,)

a = Analysis(
    ["screenChurch.py"],
    pathex=[],
    binaries=[],
    datas=[("VERSION", ".")],
    hiddenimports=["vlc"],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="ScreenChurch",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    version=VSVersionInfo(
        ffi=FixedFileInfo(filevers=numbers, prodvers=numbers),
        kids=[
            StringFileInfo(
                [
                    StringTable(
                        "041604B0",
                        [
                            StringStruct("FileDescription", "ScreenChurch"),
                            StringStruct("ProductName", "ScreenChurch"),
                            StringStruct("FileVersion", version),
                            StringStruct("ProductVersion", version),
                            StringStruct("LegalCopyright", "Janio Anselmo"),
                            StringStruct("OriginalFilename", "ScreenChurch.exe"),
                        ],
                    )
                ]
            ),
            VarFileInfo([VarStruct("Translation", [0x0416, 1200])]),
        ],
    ),
)
coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    name="ScreenChurch",
)
