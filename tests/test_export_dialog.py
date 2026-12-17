"""The Export chats window: the chat of the selected search result comes selected, the reminder is
shown every time (one chat or several), and an export folder inside the archive is refused (0.1.16).
The window opens before the chats are read, and the counts are kept for the next time (0.1.17)."""
import os
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "src"))
sys.path.insert(0, os.path.join(ROOT, "tests"))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from test_export import archive  # noqa: E402


def _dialog(tmp_path, **kw):
    from PySide6.QtWidgets import QApplication
    app = QApplication.instance() or QApplication([])
    from awan_chat_archiver.gui.export_dialog import ExportDialog
    a = archive(tmp_path)
    d = ExportDialog([{"name": "Phone", "path": a}, {"name": "Gone", "path": str(tmp_path / "nothing")}], a, **kw)
    d.show()
    assert d.table.rowCount() == 0 or all(c.scanned for c in d.chats)   # opened before reading, or from the kept counts
    end = time.time() + 10
    while not (d.chats and all(c.scanned for c in d.chats)) and time.time() < end:
        app.processEvents()
        time.sleep(0.01)
    app.processEvents()
    return d, a


def test_selected_result_comes_selected(tmp_path):
    d, a = _dialog(tmp_path, pages=("120363-Family-2.html",))
    assert [c.name for c in d.selected()] == ["Family & friends"]
    assert d.arch.count() == 1                                  # a folder that is not an archive is not listed
    assert d.folder.path() == os.path.join(os.path.dirname(a), "Exports")
    text = d.summary.plain()
    assert "1 chat, 1 file" in text and "Links that do not find their file" in text and "2" in text
    d.stop_scan()


def test_reminder_one_or_several(tmp_path):
    from awan_chat_archiver import i18n
    i18n.set_lang("ar")
    try:
        d, _a = _dialog(tmp_path, chat_names=("Sara",))
        assert d.privacy.text.text() == ("‏تذكير: هذه المحادثة تخص أشخاصاً آخرين أيضاً، فاحرص على عدم وصولها إلا إلى "
                                         "من يحق له الاطلاع عليها، فهذه مسؤولية تتحملها أنت وحدك.")
        d.check_visible(True)
        assert "هذه المحادثات تخص" in d.privacy.text.text()
        d.stop_scan()
    finally:
        i18n.set_lang("en")


def test_folder_inside_the_archive_is_refused(tmp_path, monkeypatch):
    from awan_chat_archiver.gui import export_dialog
    shown = []
    monkeypatch.setattr(export_dialog, "message", lambda *a, **k: shown.append(a[3]))
    d, a = _dialog(tmp_path, chat_names=("Sara",))
    d.folder.set_path(os.path.join(a, "Exports"))
    d.start()
    assert shown and "outside the archive" in shown[0] and d.stack.currentIndex() == 0
    d.stop_scan()


def test_counts_are_kept_for_the_next_time(tmp_path):
    from awan_chat_archiver import export as ex
    d, a = _dialog(tmp_path)
    d.stop_scan()
    kept = ex.load_cache(a)
    assert kept and all(c.scanned for c in kept) and {c.name for c in kept} == {c.name for c in d.chats}
    fam = [c for c in kept if c.name == "Family & friends"][0]
    assert fam.missing == 2 and fam.broken == ["WhatsApp/Media/WhatsApp Images/gone.jpg"]
    os.utime(os.path.join(a, "Awan", "archive.json"), (1, 1))     # the archive made again: counted again
    assert ex.load_cache(a) is None


def test_summary_is_numbered_rows(tmp_path):
    """0.1.19: one number per line, with its name, instead of one line of numbers."""
    d, _a = _dialog(tmp_path, pages=("120363-Family-1.html",))
    g = d.summary.grid
    rows = [[g.itemAtPosition(r, c).widget() for c in range(3)] for r in range(g.rowCount()) if g.itemAtPosition(r, 0)]
    names = [r[1].findChildren(type(d.summary.head))[0].text() for r in rows]
    assert [r[0].text() for r in rows] == ["1.", "2.", "3.", "4."][:len(rows)]
    assert names[0] == "Size" and "Media missing from the archive itself" in names
    i = names.index("Media missing from the archive itself")
    assert rows[i][2].text().strip("\u200e") == "2"
    assert names[-1] == "Links that do not find their file" and rows[-1][2].text().strip("\u200e") == "1"
    d.stop_scan()


def test_number_columns_fit_kept_counts(tmp_path):
    """0.1.20: counts shown from before (no counting in this opening) were cut: "43,6…", "4.13 …"."""
    from awan_chat_archiver import export as ex, i18n
    i18n.set_lang("ar")
    try:
        d, _a = _dialog(tmp_path)
        d.stop_scan()
        big = ex.Chat("عدنان", ["x.html"], scanned=True, messages=43612, missing=4330,
                      files={"a": int(4.13e9)})
        d.fill([big])
        fm = d.table.fontMetrics()
        for col in (1, 2, 3):
            text = d.table.item(0, col).text()
            assert fm.horizontalAdvance(text) + 8 <= d.table.columnWidth(col), (col, text)
    finally:
        i18n.set_lang("en")


def test_box_drawn_again_when_its_text_changes(monkeypatch):
    """0.1.20: the reminder's box is drawn again whole when its text changes, not only the label."""
    from PySide6.QtWidgets import QApplication
    QApplication.instance() or QApplication([])
    from awan_chat_archiver.gui.widgets import Note
    n = Note("warn", "one")
    calls = []
    monkeypatch.setattr(n, "update", lambda *a: calls.append(1))
    n.set_text("one")
    n.set_text("two")
    assert calls == [1] and n.text.text() == "two"
