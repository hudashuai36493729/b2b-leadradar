# -*- mode: python ; coding: utf-8 -*-


a = Analysis(
    ['leadradar.py'],
    pathex=[],
    binaries=[],
    datas=[('web', 'web'), ('examples', 'examples')],
    hiddenimports=['leadlib.server', 'leadlib.search', 'leadlib.outreach', 'leadlib.notify', 'leadlib.enrich', 'leadlib.mailer', 'leadlib.ai', 'openpyxl'],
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
    name='leadradar',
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
