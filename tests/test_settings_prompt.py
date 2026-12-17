"""Leaving Settings with unsaved changes asks Save / Don't save / Cancel (0.1.7)."""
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
    from awan_chat_archiver.gui import app, settings_page
    i18n.set_lang("en")
    s = config.load()
    s["ui_lang"] = "en"
    w = app.MainWindow(s)
    w.prompts, w.notes, w.answer = [], [], None

    def fake_exec(box):
        w.prompts.append({"text": box.text(), "buttons": [b.text() for b in box.buttons()],
                          "default": box.defaultButton().text(), "escape": box.escapeButton().text()})
        [b for b in box.buttons() if b.text() == w.answer][0].click()
        return 0
    monkeypatch.setattr(settings_page.QMessageBox, "exec", fake_exec)
    monkeypatch.setattr(settings_page, "message", lambda parent, kind, title, text, *a, **k: w.notes.append(text))
    w.show_tab(2)
    yield w
    w.settings.load(w.s)      # nothing left unsaved, so closing does not ask
    w.close()


def saved():
    from awan_chat_archiver import config
    return config.load()


def test_no_changes_no_question(win):
    win.show_tab(1)
    assert win.prompts == [] and win.stack.currentWidget() is win.search


def test_the_question_and_its_buttons(win):
    win.settings.debug.setChecked(not win.settings.debug.isChecked())
    win.answer = "Cancel"
    win.show_tab(1)
    p = win.prompts[0]
    assert p["text"] == "Do you want to save your changes to the settings?"
    # Qt orders them by role for each system; on Windows: Save, Don't save, Cancel
    assert sorted(p["buttons"]) == sorted(["Save", "Don't save", "Cancel"])
    assert p["default"] == "Save" and p["escape"] == "Cancel"


def test_cancel_stays_with_the_changes(win):
    before = win.settings.debug.isChecked()
    win.settings.debug.setChecked(not before)
    win.answer = "Cancel"
    win.show_tab(0)
    assert win.stack.currentWidget() is win.settings
    assert [b.isChecked() for b in win.tabs] == [False, False, True]
    assert win.settings.debug.isChecked() is not before
    assert saved()["debug_log"] is before


def test_save_saves_and_moves_on_quietly(win):
    win.settings.headline.setText("Archive of ??")
    win.answer = "Save"
    win.show_tab(1)
    assert win.stack.currentWidget() is win.search
    assert saved()["headline"] == "Archive of ??"
    assert win.notes == []                     # no "Settings saved." after the question
    assert not win.settings.has_changes()


def test_dont_save_restores_and_moves_on(win):
    win.settings.headline.setText("Not wanted ??")
    win.answer = "Don't save"
    win.show_tab(1)
    assert win.stack.currentWidget() is win.search
    assert win.settings.headline.text() != "Not wanted ??"
    assert saved()["headline"] != "Not wanted ??"
    assert not win.settings.has_changes()


def test_save_with_a_wrong_date_stays(win):
    win.settings.date_on.setChecked(True)
    win.settings.d1.setText("31/01/2024")
    win.answer = "Save"
    win.show_tab(1)
    assert win.stack.currentWidget() is win.settings
    assert win.notes == ["Write dates as YYYY-MM-DD, for example 2024-01-31."]
    assert saved()["date_from"] != "31/01/2024"


def test_restore_defaults_is_a_change(win):
    win.settings.headline.setText("Mine ??")
    win.settings.save()
    win.notes.clear()
    win.settings.reset()
    assert win.settings.has_changes()


def test_language_button_asks(win):
    from awan_chat_archiver import i18n
    win.settings.debug.setChecked(not win.settings.debug.isChecked())
    win.answer = "Cancel"
    win.switch_lang()
    assert len(win.prompts) == 1 and i18n.lang() == "en"


def test_closing_asks(win):
    win.settings.debug.setChecked(not win.settings.debug.isChecked())
    win.answer = "Cancel"
    assert win.close() is False
    assert len(win.prompts) == 1
