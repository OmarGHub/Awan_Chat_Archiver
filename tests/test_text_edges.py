"""Wrapped text stays inside its box at every window width (0.1.18): the end of an Arabic line ("أنت"
in the export reminder) was cut by the box's edge at some widths."""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "src"))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")


def _cut_widths(lang, edge):
    from PySide6.QtCore import Qt
    from PySide6.QtWidgets import QApplication
    app = QApplication.instance() or QApplication([])
    from awan_chat_archiver import i18n
    from awan_chat_archiver.gui.export_dialog import privacy_text
    from awan_chat_archiver.gui.widgets import STYLE, Note
    i18n.set_lang(lang)
    app.setStyleSheet(STYLE)
    app.setLayoutDirection(Qt.RightToLeft if lang == "ar" else Qt.LeftToRight)
    cut = []
    try:
        for w in range(300, 900, 9):
            n = Note("warn", privacy_text(1))
            n.setLayoutDirection(app.layoutDirection())
            n.setFixedWidth(w)
            n.adjustSize()
            n.show()
            app.processEvents()
            g = n.text.geometry()
            img = n.grab().toImage().copy(g.x(), g.y(), g.width(), g.height())
            x = 0 if edge == "left" else img.width() - 1
            if any(img.pixelColor(x, y).lightness() < 160 for y in range(img.height())):
                cut.append(w)
            n.close()
    finally:
        i18n.set_lang("en")
        app.setLayoutDirection(Qt.LeftToRight)
    return cut


def test_arabic_line_ends_are_not_cut():
    assert _cut_widths("ar", "left") == []


def test_english_line_ends_are_not_cut():
    assert _cut_widths("en", "right") == []
