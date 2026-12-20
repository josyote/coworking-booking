# -*- mode: python ; coding: utf-8 -*-


a = Analysis(
    ['C:/Users/josyo/Music/coworking_project/coworking_project/main.py'],
    pathex=[],
    binaries=[],
    datas=[('C:/Users/josyo/Music/coworking_project/coworking_project/assets', 'assets')],
    hiddenimports=[],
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
    a.binaries,
    a.datas,
    [],
    name='CoworkingApp',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    version='C:/Users/josyo/AppData/Local/Temp/263fa74e-ef8a-45f8-9778-41280b815a0c',
)
