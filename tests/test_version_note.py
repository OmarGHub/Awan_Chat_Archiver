"""Test builds show the program and engine versions at the bottom of every screen, the result screen
included (0.1.24: its footer is made anew for every outcome, and had none)."""
import os
import sys

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "src"))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")


@pytest.fixture
def win(tmp_path, monkeypatch):
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("APPDATA", str(tmp_path / "AppData"))
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path / "Local"))
    from PySide6.QtWidgets import QApplication
    QApplication.instance() or QApplication([])
    from awan_chat_archiver import config, i18n
    from awan_chat_archiver.gui import app
    i18n.set_lang("en")
    s = config.load()
    s["ui_lang"] = "en"
    w = app.MainWindow(s)
    yield w
    w.close()


def footer_texts(layout):
    from PySide6.QtWidgets import QLabel
    return [layout.itemAt(i).widget().text() for i in range(layout.count())
            if isinstance(layout.itemAt(i).widget(), QLabel)]


def outcomes():
    from awan_chat_archiver import pipeline, verify
    ok = pipeline.Outcome()
    ok.ok, ok.output, ok.verify, ok.indexed, ok.reports = True, "Output", verify.Result(), 10, "Reports"
    bad = pipeline.Outcome()
    bad.error = "Stopped by the user."
    return ok, bad


def test_result_screen_shows_the_version(win):
    from awan_chat_archiver import APP_VERSION, engine
    from awan_chat_archiver.gui import app
    if app.PUBLIC_BUILD:
        pytest.skip("public build: the version is in About only")
    note = f"Awan Chat Archiver {APP_VERSION} · WhatsApp Chat Exporter {engine.engine_version()}"
    for page in (win.setup, win.run_page, win.search, win.settings):
        assert note in footer_texts(page.footer)
    for o in outcomes() + outcomes():          # shown again: one note, not one more each time
        win.result.show_outcome(o, "")
        assert footer_texts(win.result.footer).count(note) == 1
