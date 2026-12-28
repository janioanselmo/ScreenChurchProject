# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller build spec for ScreenChurch.

Build target: Windows GUI application without debug/terminal console.
The VLC application itself is not bundled; install VLC Media Player 64-bit on
machines that will reproduce videos.

PyInstaller's own hooks collect the Qt modules the code imports. Do not go back
to collect_submodules("PyQt5"): it brings dozens of unused Qt modules.
"""

import os
import platform
import shutil
import ssl
from importlib import metadata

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

# OpenSSL 1.x used only by QtNetwork, which the program does not use for https
# (Python brings OpenSSL 3). Its old license conflicts with the GPLv3.
OLD_OPENSSL = {"libeay32.dll", "ssleay32.dll", "libcrypto-1_1-x64.dll", "libssl-1_1-x64.dll"}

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
a.binaries = [item for item in a.binaries if os.path.basename(item[0]).lower() not in OLD_OPENSSL]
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
                            StringStruct("LegalCopyright", "Janio Anselmo. GPLv3; ver a pasta licenses"),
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

# Next to the executable, not inside _internal: the user must find the licenses.
licenses = os.path.join(DISTPATH, "ScreenChurch", "licenses")
shutil.copytree(os.path.join(SPECPATH, "licenses"), licenses)
shutil.copy2(os.path.join(SPECPATH, "LICENSE"), os.path.join(licenses, "ScreenChurch-MIT.txt"))
with open(os.path.join(licenses, "VERSIONS.txt"), "w", encoding="utf-8") as handle:
    handle.write(f"ScreenChurch {version}\nPython {platform.python_version()}\n{ssl.OPENSSL_VERSION}\n")
    for package in ("PyQt5", "PyQt5-Qt5", "PyQt5-sip", "python-vlc", "pyinstaller"):
        handle.write(f"{package} {metadata.version(package)}\n")
