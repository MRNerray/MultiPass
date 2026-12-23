# -*- mode: python ; coding: utf-8 -*-
from PyInstaller.utils.hooks import collect_all

datas = [('C:/Users/Nikolay/Documents/MultiTool/HomeChats/Chat-9/assets/icon.ico', 'assets'), ('C:/Users/Nikolay/Documents/MultiTool/HomeChats/Chat-9/web', 'web')]
binaries = []
hiddenimports = []
for pkg in ('customtkinter', 'webview'):
    tmp_ret = collect_all(pkg)
    datas += tmp_ret[0]; binaries += tmp_ret[1]; hiddenimports += tmp_ret[2]


a = Analysis(
    ['C:/Users/Nikolay/Documents/MultiTool/HomeChats/Chat-9/src/web_ui.py'],
    pathex=['C:/Users/Nikolay/Documents/MultiTool/HomeChats/Chat-9/src'],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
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
    name='multipass',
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
    version='C:/Users/Nikolay/Documents/MultiTool/HomeChats/Chat-9/version-gui.txt',
    icon=['C:/Users/Nikolay/Documents/MultiTool/HomeChats/Chat-9/assets/icon.ico'],
)
