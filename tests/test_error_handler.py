"""An error in the window is written to errors.log and shown, not lost (0.1.15)."""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "src"))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")


def test_error_after_a_click_is_logged_and_shown(tmp_path, monkeypatch):
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))
    from PySide6.QtWidgets import QApplication, QPushButton
    QApplication.instance() or QApplication([])
    from awan_chat_archiver.gui import app
    shown = []
    monkeypatch.setattr(app, "message", lambda parent, kind, title, text, *a, **k: shown.append((kind, text)))
    old = sys.excepthook
    try:
        app.install_error_handler()
        b = QPushButton()

        def boom():
            raise ValueError("test failure in a slot")
        b.clicked.connect(boom)
        b.click()
    finally:
        sys.excepthook = old
    log = open(app.error_log_path(), encoding="utf-8").read()
    assert "ValueError: test failure in a slot" in log and "Traceback" in log
    assert shown and shown[0][0] == "error" and "test failure in a slot" in shown[0][1]
