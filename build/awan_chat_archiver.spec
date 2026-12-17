# -*- mode: python ; coding: utf-8 -*-
# PyInstaller spec: one folder (onedir) with two programs sharing the same files:
#   Awan_Chat_Archiver.exe          the window (no console)
#   Awan_Chat_Archiver_Console.exe  the same program with a console, for --selftest
# Run through build/build.py, which sets the paths.
import os

from PyInstaller.utils.hooks import collect_data_files, collect_submodules, copy_metadata

ROOT = os.path.abspath(os.path.join(SPECPATH, ".."))
ICON = os.path.join(ROOT, "build", "awan.ico")
ICON = ICON if os.path.isfile(ICON) else None

datas = [
    (os.path.join(ROOT, "locale", "ar.po"), "locale"),
    (os.path.join(ROOT, "LICENSE"), "."),
    (os.path.join(ROOT, "THIRD_PARTY_NOTICES.md"), "."),
]
if ICON:
    datas.append((ICON, "build"))
datas += collect_data_files("Whatsapp_Chat_Exporter")
datas += copy_metadata("whatsapp_chat_exporter")

hidden = collect_submodules("Whatsapp_Chat_Exporter") + ["javaobj", "piexif", "PIL.Image"]

a = Analysis(
    [os.path.join(ROOT, "build", "launcher.py")],
    pathex=[os.path.join(ROOT, "src")],
    datas=datas,
    hiddenimports=hidden,
    excludes=["tkinter", "pytest", "PySide6.QtQml", "PySide6.QtQuick", "PySide6.QtWebEngineCore"],
    noarchive=False,
)
pyz = PYZ(a.pure)

common = dict(exclude_binaries=True, bootloader_ignore_signals=False, strip=False, upx=False, icon=ICON)
# Python's UTF-8 mode in both programs: files are written as UTF-8 whatever the Windows code page is
# (cp1256 on Arabic Windows cannot hold an emoji; 0.1.7 stopped on one). The self-test checks it.
options = [("X utf8", None, "OPTION")]
exe_gui = EXE(pyz, a.scripts, options, name="Awan_Chat_Archiver", console=False, **common)
exe_cli = EXE(pyz, a.scripts, options, name="Awan_Chat_Archiver_Console", console=True, **common)

coll = COLLECT(exe_gui, exe_cli, a.binaries, a.datas, strip=False, upx=False, name="Awan_Chat_Archiver")
