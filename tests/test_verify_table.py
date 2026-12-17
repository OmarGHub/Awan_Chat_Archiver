"""The status column of the verification table fits its longest name in both languages (0.1.27: on
a 1300-point window it showed "Matched by number and ..." when sized to its contents)."""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "src"))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")


def test_status_column_fits_every_name():
    from PySide6.QtWidgets import QApplication
    app = QApplication.instance() or QApplication([])
    from awan_chat_archiver import i18n, verify
    from awan_chat_archiver.gui import pages
    from awan_chat_archiver.gui.widgets import STYLE
    app.setStyleSheet(STYLE)
    widths = {}
    for lang in ("en", "ar"):
        i18n.set_lang(lang)
        t = pages.verify_table(verify.Result())
        t.show()
        app.processEvents()
        fm = t.fontMetrics()
        names = [t.item(r, 1).text() for r in range(t.rowCount())]
        assert all(fm.horizontalAdvance(n) + 12 <= t.columnWidth(1) for n in names), (lang, names)
        widths[lang] = t.columnWidth(1)
        t.close()
    i18n.set_lang("en")
    assert widths["en"] == widths["ar"]          # one width for both: the layout does not move with the language
