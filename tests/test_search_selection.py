"""A selected search result stays readable: dark text on a light fill in every column (0.1.13).

On Windows 11 the style marks a selected row with a light fill, but the message column (drawn as rich
text) took the style's "highlighted text" colour, white, so it could not be read.
"""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "src"))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")


def _dark_pixels(img, rect):
    n = 0
    for x in range(rect.left() + 2, rect.right() - 2):
        for y in range(rect.top() + 2, rect.bottom() - 2):
            if img.pixelColor(x, y).lightness() < 90:
                n += 1
    return n


def test_selected_message_text_is_dark():
    from PySide6.QtWidgets import QAbstractItemView, QApplication, QTableWidget, QTableWidgetItem
    app = QApplication.instance() or QApplication([])
    app.setStyle("Fusion")                     # its own highlight is dark blue with white text
    from awan_chat_archiver.gui.widgets import STYLE
    from awan_chat_archiver.gui.search_page import HtmlDelegate
    app.setStyleSheet(STYLE)
    t = QTableWidget(2, 2)
    t.setSelectionBehavior(QAbstractItemView.SelectRows)
    t.setItemDelegateForColumn(1, HtmlDelegate(t))
    for r in range(2):
        t.setItem(r, 0, QTableWidgetItem("plain text cell"))
        t.setItem(r, 1, QTableWidgetItem("<div>rich text message cell</div>"))
    t.resize(500, 160)
    t.setColumnWidth(0, 200)
    t.setColumnWidth(1, 280)
    t.show()
    t.setCurrentCell(0, 0)
    app.processEvents()
    img = t.viewport().grab().toImage()
    selected = _dark_pixels(img, t.visualRect(t.model().index(0, 1)))
    normal = _dark_pixels(img, t.visualRect(t.model().index(1, 1)))
    assert normal > 50
    assert selected > normal * 0.6, (selected, normal)       # the selected message is as dark as the others
    fill = img.pixelColor(t.visualRect(t.model().index(0, 0)).right() - 3, t.visualRect(t.model().index(0, 0)).top() + 3)
    assert fill.lightness() > 180                               # on a light fill
    t.close()
