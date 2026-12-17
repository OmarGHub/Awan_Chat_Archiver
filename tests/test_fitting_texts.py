"""Texts that were cut or read wrong (from the repository session's look at 0.1.27): the backup's size
in a unit that fits it and its files counted in each language's form, and the search table's name
and date columns as wide as their texts."""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "src"))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")


def strip(t):
    return "".join(c for c in t if c not in "\u200e\u200f\u2066\u2067\u2068\u2069")


def test_sizes_and_file_counts():
    from PySide6.QtWidgets import QApplication
    QApplication.instance() or QApplication([])
    from awan_chat_archiver import i18n
    from awan_chat_archiver.gui.widgets import files_text, size_text
    i18n.set_lang("en")
    assert [strip(size_text(n)) for n in (33_000, 1_150_000_000, 48_000_000)] == ["33 KB", "1.15 GB", "48 MB"]
    assert [strip(files_text(n)) for n in (1, 2, 6, 2597)] == ["1 file", "2 files", "6 files", "2,597 files"]
    i18n.set_lang("ar")
    got = [strip(files_text(n)) for n in (1, 2, 6, 10, 11, 100, 2597, 2603)]
    assert got == ["ملف واحد", "ملفان", "6 ملفات", "10 ملفات", "11 ملفاً", "100 ملف", "2,597 ملفاً", "2,603 ملفات"]
    i18n.set_lang("en")


def test_search_columns_fit_their_texts(tmp_path, monkeypatch):
    for v in ("HOME", "APPDATA", "LOCALAPPDATA"):
        monkeypatch.setenv(v, str(tmp_path / v))
    from PySide6.QtWidgets import QApplication
    app = QApplication.instance() or QApplication([])
    from awan_chat_archiver import config, i18n
    from awan_chat_archiver.gui import app as gapp
    from awan_chat_archiver.gui.search_page import SearchPage
    gapp.apply_look(app)
    i18n.set_lang("en")
    page = SearchPage(dict(config.DEFAULTS))
    page.resize(1300, 800)
    page.show()
    t = page.table
    rows = [("Second phone", "Family and friends of the neighbourhood", "2026-11-23", "Daniel Brooks", "hello")]
    t.setRowCount(len(rows))
    from PySide6.QtWidgets import QTableWidgetItem
    for i, r in enumerate(rows):
        for j, v in enumerate((str(i + 1),) + r):
            t.setItem(i, j, QTableWidgetItem(v))
    page.fit_columns()
    app.processEvents()
    fm = t.fontMetrics()
    for col in range(1, 5):
        need = fm.horizontalAdvance(t.item(0, col).text())
        assert t.columnWidth(col) >= need + 12, (col, t.columnWidth(col), need)
    page.close()
