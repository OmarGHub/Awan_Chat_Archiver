"""Search across the archives: Arabic spelling variants match, results are numbered, and opening one
shows its page in the browser at that message."""
import os
from datetime import datetime

from PySide6.QtCore import QSize, Signal
from PySide6.QtGui import QAbstractTextDocumentLayout, QColor, QPalette, QTextDocument
from PySide6.QtWidgets import (QAbstractItemView, QCheckBox, QComboBox, QDialog, QDialogButtonBox, QGridLayout,
                               QHeaderView, QLineEdit, QListWidget, QListWidgetItem, QStyle, QStyledItemDelegate,
                               QStyleOptionViewItem, QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget,
                               QInputDialog, QFileDialog)

from .. import config, search
from ..i18n import is_rtl, tr
from .pages import _esc, page_frame
from .widgets import SELECTED_TEXT, Card, DateField, date_range_error, button, h1, hint, hrow, label, ltr, message

VERSION = "1.3.0"


class HtmlDelegate(QStyledItemDelegate):
    """Draws a cell's rich text (the highlighted match)."""

    def paint(self, painter, option, index):
        opt = QStyleOptionViewItem(option)
        self.initStyleOption(opt, index)
        doc = QTextDocument()
        doc.setDefaultFont(opt.font)
        doc.setHtml(opt.text)
        doc.setTextWidth(opt.rect.width() - 8)
        opt.text = ""
        opt.widget.style().drawControl(QStyle.CE_ItemViewItem, opt, painter, opt.widget)
        painter.save()
        painter.translate(opt.rect.left() + 4, opt.rect.top() + 4)
        ctx = QAbstractTextDocumentLayout.PaintContext()
        # the row is drawn by the stylesheet (QTableView::item:selected): dark text on a light fill
        ctx.palette.setColor(QPalette.Text, QColor(SELECTED_TEXT if opt.state & QStyle.State_Selected
                                                   else opt.palette.color(QPalette.Text)))
        doc.documentLayout().draw(painter, ctx)
        painter.restore()

    def sizeHint(self, option, index):
        doc = QTextDocument()
        doc.setDefaultFont(option.font)
        doc.setHtml(index.data())
        doc.setTextWidth(max(200, option.rect.width() - 8))
        return QSize(int(doc.idealWidth()), int(doc.size().height()) + 8)


def highlighted(text, query):
    spans = search.highlight_spans(text, query)
    out, last = [], 0
    for s, e in spans:
        out.append(_esc(text[last:s]))
        out.append(f"<span style='background:#FFF0B3'>{_esc(text[s:e])}</span>")
        last = e
    out.append(_esc(text[last:]))
    html = "".join(out).replace("\n", " ")
    return f"<div dir='{'rtl' if is_rtl() else 'ltr'}'>{html}</div>"


class SearchPage(QWidget):
    archives_changed = Signal()

    def __init__(self, settings, parent=None):
        super().__init__(parent)
        self.s = settings
        self.rows = []
        page, c, f = page_frame()
        QVBoxLayout(self).addWidget(page)
        self.layout().setContentsMargins(0, 0, 0, 0)
        c.addWidget(h1(tr("Search the archives")))
        self.q = QLineEdit()
        self.q.setPlaceholderText(tr("Words to find"))
        self.q.returnPressed.connect(self.run)
        go = button(tr("Search"), primary=True)
        go.clicked.connect(self.run)
        c.addLayout(hrow(self.q, go))
        c.addWidget(hint(tr("Arabic text matches across hamza forms, taa marbuta and alef maqsura, "
                            "ignoring diacritics and tatweel.")))

        card = Card()
        grid = QGridLayout()
        grid.setHorizontalSpacing(24)
        grid.setVerticalSpacing(10)
        card.add(grid)
        self.arch_box = QWidget()
        self.arch_lay = hrow(spacing=14)
        self.arch_box.setLayout(self.arch_lay)
        grid.addWidget(label(tr("Archives"), "h2", wrap=False), 0, 0)
        grid.addWidget(self.arch_box, 0, 1)
        self.d1, self.d2 = DateField(), DateField()          # 1.1.0: typed or picked from a calendar
        DateField.period(self.d1, self.d2)
        grid.addWidget(label(tr("Period"), "h2", wrap=False), 0, 2)
        grid.addLayout(hrow(self.d1, label(tr("to"), wrap=False), self.d2, "stretch"), 0, 3)
        self.chat, self.sender = QComboBox(), QComboBox()
        grid.addWidget(label(tr("Chat"), "h2", wrap=False), 1, 0)
        grid.addWidget(self.chat, 1, 1)
        grid.addWidget(label(tr("Sender"), "h2", wrap=False), 1, 2)
        grid.addWidget(self.sender, 1, 3)
        grid.setColumnStretch(1, 1)
        grid.setColumnStretch(3, 1)
        c.addWidget(card)

        self.summary = label("", wrap=False)
        self.summary.setStyleSheet("font-weight: 600;")
        tip = hint(tr("Double-click a result to open its page in the browser at that message."))
        tip.setWordWrap(False)
        c.addLayout(hrow(self.summary, "stretch", tip))
        self.table = QTableWidget(0, 6)
        self.table.setHorizontalHeaderLabels(["#", tr("Archive"), tr("Chat"), tr("Date"), tr("Sender"), tr("Message")])
        self.table.verticalHeader().hide()
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SingleSelection)
        self.table.setWordWrap(True)
        self.table.setItemDelegateForColumn(5, HtmlDelegate(self.table))
        h = self.table.horizontalHeader()
        h.setSectionResizeMode(0, QHeaderView.ResizeToContents)
        for i in range(1, 5):
            h.setSectionResizeMode(i, QHeaderView.Fixed)        # fitted to their texts in fit_columns()
        h.setSectionResizeMode(5, QHeaderView.Stretch)
        self.fit_columns()
        self.table.doubleClicked.connect(lambda _i: self.open_selected())
        self.table.setMinimumHeight(260)
        c.addWidget(self.table, 1)

        b = button(tr("Open at message"), primary=True)
        b.clicked.connect(self.open_selected)
        f.addWidget(b)
        b = button(tr("Export chats…"))                  # 1.2.0
        b.clicked.connect(self.export_chats)
        f.addWidget(b)
        b = button(tr("Manage archives"))
        b.clicked.connect(self.manage)
        f.addWidget(b)
        f.addStretch(1)
        self.footer = f
        self.reload_archives()

    # ------------------------------------------------------------- archives
    def archives(self):
        return [a for a in self.s.get("archives", []) if os.path.isfile(os.path.join(a["path"], "Awan", search.INDEX_NAME))]

    def reload_archives(self):
        while self.arch_lay.count():
            w = self.arch_lay.takeAt(0).widget()
            if w:
                w.hide()
                w.setParent(None)
                w.deleteLater()
        self.arch_checks = []
        for a in self.archives():
            cb = QCheckBox(a["name"])
            cb.setChecked(True)
            cb.toggled.connect(self.reload_facets)
            self.arch_lay.addWidget(cb)
            self.arch_checks.append((cb, a))
        if not self.arch_checks:
            self.arch_lay.addWidget(hint(tr("No archive with a search index yet.")))
        self.arch_lay.addStretch(1)
        self.reload_facets()

    def selected(self):
        return [(a["name"], a["path"]) for cb, a in self.arch_checks if cb.isChecked()]

    def reload_facets(self):
        newest = search.last_date(self.selected())         # the calendars open on the newest message
        for d in (self.d1, self.d2):
            d.set_default_date(newest)
        chats, senders = search.facets(self.selected())
        for combo, items in ((self.chat, chats), (self.sender, senders)):
            cur = combo.currentData()
            combo.clear()
            combo.addItem(tr("All"), None)
            for it in items:
                combo.addItem(it, it)
            i = combo.findData(cur)
            combo.setCurrentIndex(max(0, i))

    def manage(self):
        dlg = ArchivesDialog(self.s, self)
        if dlg.exec():
            config.save(self.s)
            self.reload_archives()

    # ------------------------------------------------------------- search
    def run(self):
        q = self.q.text().strip()
        if not q:
            return
        err = date_range_error(self.d1, self.d2)           # 1.1.1: also a period given backwards (0 results before)
        if err:
            message(self, "warn", tr("Search"), err)
            return
        self.rows, total = search.search(self.selected(), q, self.chat.currentData(), self.sender.currentData(),
                                         self.d1.text().strip() or None, self.d2.text().strip() or None)
        chats = len({(r["archive"], r["chat"]) for r in self.rows})
        self.summary.setText(tr("{n} results in {c} chats · newest first").format(n=ltr(f"{total:,}"), c=ltr(chats))
                             + (" · " + tr("showing the first {n}").format(n=ltr(len(self.rows))) if total > len(self.rows) else ""))
        self.table.setRowCount(len(self.rows))
        for i, r in enumerate(self.rows):
            when = datetime.fromtimestamp(r["ts"]).strftime("%Y-%m-%d") if r["ts"] else ""
            cells = [str(i + 1), r["archive"], r["chat_name"], ltr(when), tr("Me") if r["from_me"] else r["sender"],
                     highlighted(r["text"], q)]
            for j, v in enumerate(cells):
                self.table.setItem(i, j, QTableWidgetItem(v))
        self.fit_columns()
        self.table.resizeRowsToContents()
        if self.rows:
            self.table.selectRow(0)

    FIT_MAX = 320        # a longer archive, chat or sender name wraps rather than squeeze the messages

    def fit_columns(self):
        """Archive, chat, date and sender columns as wide as their longest text (heading included),
        measured with the table's own font after the style sheet applies, so the date is never cut
        and a name does not wrap (sized by Qt to their contents, they were measured too narrow)."""
        t = self.table
        t.ensurePolished()
        fm = t.fontMetrics()
        for col in range(1, 5):
            texts = [t.horizontalHeaderItem(col).text()] + [t.item(r, col).text() for r in range(t.rowCount())
                                                            if t.item(r, col)]
            width = max(fm.horizontalAdvance(x) for x in texts) + 28
            t.setColumnWidth(col, width if col == 3 else min(width, self.FIT_MAX))

    def open_selected(self):
        from .app import open_message
        i = self.table.currentRow()
        if 0 <= i < len(self.rows):
            r = self.rows[i]
            if not r["page"]:
                message(self, "warn", tr("Search"), tr("The page of this message was not found in the archive."))
                return
            open_message(r["archive_dir"], r["page"], r["key_id"])


    def export_chats(self):
        """The selected result's chat comes selected; without one, the chat chosen in the filter."""
        from .export_dialog import ExportDialog
        i = self.table.currentRow()
        pages, names, archive = (), (), None
        if 0 <= i < len(self.rows) and self.rows[i]["page"]:
            r = self.rows[i]
            archive, pages = r["archive_dir"], (r["page"],)
        else:
            if self.chat.currentData():
                names = (self.chat.currentData(),)
            sel = self.selected()
            archive = sel[0][1] if sel else None
        ExportDialog(self.s.get("archives", []), archive, pages, names, self).exec()


class ArchivesDialog(QDialog):
    """Archives known to search: add an archive folder, rename, remove from the list (files untouched)."""

    def __init__(self, settings, parent=None):
        super().__init__(parent)
        self.s = settings
        self.setWindowTitle(tr("Manage archives"))
        self.resize(560, 360)
        lay = QVBoxLayout(self)
        lay.addWidget(hint(tr("Removing an archive from this list does not delete any file.")))
        self.list = QListWidget()
        lay.addWidget(self.list, 1)
        add, ren, rem = button(tr("Add archive folder…")), button(tr("Rename")), button(tr("Remove from list"))
        exp = button(tr("Export chats…"))
        add.clicked.connect(self.add)
        ren.clicked.connect(self.rename)
        rem.clicked.connect(self.remove)
        exp.clicked.connect(self.export_chats)
        lay.addLayout(hrow(add, ren, rem, "stretch", exp))
        bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        bb.accepted.connect(self.accept)
        bb.rejected.connect(self.reject)
        lay.addWidget(bb)
        self.items = [dict(a) for a in settings.get("archives", [])]
        self.refresh()

    def refresh(self):
        self.list.clear()
        for a in self.items:
            ok = os.path.isfile(os.path.join(a["path"], "Awan", search.INDEX_NAME))
            it = QListWidgetItem(f"{a['name']}   —   {ltr(a['path'])}" + ("" if ok else "   (" + tr("no index") + ")"))
            self.list.addItem(it)

    def add(self):
        p = QFileDialog.getExistingDirectory(self, tr("Choose an archive folder"))
        if not p:
            return
        if not os.path.isfile(os.path.join(p, "Awan", search.INDEX_NAME)):
            message(self, "warn", tr("Manage archives"), tr("This folder has no search index. Archive it again "
                                                            "with \"Build the search index\" on."))
            return
        add_archive(self.items, os.path.basename(os.path.normpath(p)), p)
        self.refresh()

    def rename(self):
        i = self.list.currentRow()
        if i < 0:
            return
        name, ok = QInputDialog.getText(self, tr("Rename"), tr("Name"), text=self.items[i]["name"])
        if ok and name.strip():
            self.items[i]["name"] = name.strip()
            self.refresh()

    def remove(self):
        i = self.list.currentRow()
        if i >= 0:
            del self.items[i]
            self.refresh()

    def export_chats(self):
        from .export_dialog import ExportDialog
        i = self.list.currentRow()
        ExportDialog(self.items, self.items[i]["path"] if i >= 0 else None, parent=self).exec()

    def accept(self):
        self.s["archives"] = self.items
        super().accept()


def add_archive(items, name, path):
    path = os.path.normpath(os.path.abspath(path))
    for a in items:
        if os.path.normcase(os.path.normpath(a["path"])) == os.path.normcase(path):
            return
    names = {a["name"] for a in items}
    base, n = name, 2
    while name in names:
        name = f"{base} ({n})"
        n += 1
    items.append({"name": name, "path": path})
