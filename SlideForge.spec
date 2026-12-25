# -*- mode: python ; coding: utf-8 -*-
import sys
# Fonte única da compilação (Windows e Linux).
# Windows: BUILD_EXE.bat -> dist\SlideForge\SlideForge.exe
# Linux:   ./BUILD_LINUX.sh -> dist/SlideForge/SlideForge (+ .tar.gz)
# Ou direto: python -m PyInstaller --noconfirm --clean SlideForge.spec (modo onedir)

from PyInstaller.utils.hooks import collect_all

if sys.platform == 'win32':
    KEYRING_IMPORTS = ['keyring.backends.Windows', 'win32ctypes.core']
else:
    KEYRING_IMPORTS = ['keyring.backends.SecretService', 'keyring.backends.kwallet', 'secretstorage', 'jeepney']

REPORTLAB_DATAS, REPORTLAB_BINARIES, REPORTLAB_HIDDEN = collect_all('reportlab')

a = Analysis(
    ['main.py'],
    pathex=[],
    binaries=REPORTLAB_BINARIES,
    datas=[('runtime/llama', 'runtime/llama'), ('presentation_templates.json', '.')] + REPORTLAB_DATAS,
    hiddenimports=KEYRING_IMPORTS + REPORTLAB_HIDDEN,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
    optimize=0,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name='SlideForge',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,  # UPX aumenta falsos positivos de antivírus e não ajuda no modo onedir
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)
coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    name='SlideForge',
)
