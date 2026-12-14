# -*- mode: python ; coding: utf-8 -*-
# Fonte única da compilação. Gere com: BUILD_EXE.bat  (ou: python -m PyInstaller --noconfirm --clean SlideForge.spec)
# Saída: dist\SlideForge\SlideForge.exe (modo onedir)


a = Analysis(
    ['main.py'],
    pathex=[],
    binaries=[],
    datas=[('runtime/llama', 'runtime/llama')],
    hiddenimports=['keyring.backends.Windows', 'win32ctypes.core'],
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
