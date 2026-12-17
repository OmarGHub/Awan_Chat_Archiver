"""The program's icon: build/awan.ico (Awan icon family 1.0.0) and the taskbar link."""
import os
import sys

from PIL import Image, ImageChops

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ICO = os.path.join(ROOT, "build", "awan.ico")
sys.path.insert(0, os.path.join(ROOT, "src"))


def frame(size):
    im = Image.open(ICO)
    im.size = (size, size)
    im.load()
    return im.convert("RGBA")


def test_ico_has_every_size():
    sizes = sorted(Image.open(ICO).info["sizes"])
    assert sizes == [(s, s) for s in (16, 20, 24, 32, 40, 48, 64, 96, 256)]


def test_small_sizes_are_their_own_drawing():
    # 16 and 24 are the symbol alone (no ring), not the 256 image scaled down
    for s in (16, 24):
        scaled = frame(256).resize((s, s), Image.LANCZOS)
        assert ImageChops.difference(frame(s), scaled).getbbox() is not None


def test_window_icon_loads_all_sizes():
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtWidgets import QApplication
    QApplication.instance() or QApplication([])
    from awan_chat_archiver.gui.app import app_icon
    sizes = {s.width() for s in app_icon().availableSizes()}
    assert {16, 24, 32, 48, 256} <= sizes


def test_no_explicit_app_user_model_id():
    # The window is joined to its exe by path, in the installed and the zip copy alike. An explicit ID in
    # the program would need every shortcut to the exe to carry it, and the zip copy has no shortcut.
    app = open(os.path.join(ROOT, "src", "awan_chat_archiver", "gui", "app.py"), encoding="utf-8").read()
    assert "SetCurrentProcessExplicitAppUserModelID" not in app
    iss = open(os.path.join(ROOT, "build", "setup.iss"), encoding="utf-8-sig").read()
    icons = iss.split("[Icons]")[1].split("\n[")[0]
    to_exe = [l for l in icons.splitlines() if l.startswith("Name:") and 'Filename: "{app}\\{#ExeName}.exe"' in l]
    assert len(to_exe) == 2 and not any("AppUserModelID" in l for l in to_exe)
