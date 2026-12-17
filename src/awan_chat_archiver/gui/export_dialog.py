"""Export chats: choose the chats of an archive, then save each in its own zip file, or all of them in
one. Opened from the Search tab (its selected result or chosen chat comes selected) and from Manage
archives. The privacy reminder is shown every time, in the window itself.

1.1.0: the window opens at once. The chats are listed and counted in the background (they were listed
on the window's own thread, and each big page held it up), the counts are kept per archive so the
next opening is immediate, and the columns fit their numbers when the counting ends.

1.2.0: the summary is a numbered list, one number per line with its name and what it means, instead of
one line of numbers whose order the right-to-left text made unclear.

1.3.0: the number columns are as wide as their largest possible value from the start (they fitted
only when counting ended, so counts kept from before were cut: "43,6…"), and the summary and the
reminder are drawn again whole when they change (a letter's edge from the old text stayed)."""
import os

from PySide6.QtCore import QObject, Qt, QThread, Signal
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (QAbstractItemView, QButtonGroup, QComboBox, QDialog, QFrame, QGridLayout, QHeaderView,
                               QLineEdit, QProgressBar, QRadioButton, QStackedWidget, QTableWidget,
                               QTableWidgetItem, QVBoxLayout, QWidget)

from .. import export as ex
from ..i18n import tr
from .widgets import BAD_TEXT, MUTED, Note, PathField, ask, button, hint, hrow, label, ltr, message

VERSION = "1.3.0"


def size_text(n):
    if n >= 1e9:
        return tr("{s} GB").format(s=ltr(f"{n / 1e9:.2f}"))
    if n >= 1e6:
        return tr("{s} MB").format(s=ltr(f"{n / 1e6:.0f}"))
    return tr("{s} KB").format(s=ltr(f"{max(1, round(n / 1e3))}"))


def privacy_text(count):
    if count == 1:
        return tr("Reminder: this chat also belongs to other people. Make sure it reaches only those "
                  "entitled to see it. This responsibility is yours alone.")
    return tr("Reminder: these chats also belong to other people. Make sure they reach only those "
              "entitled to see them. This responsibility is yours alone.")


class SummaryBox(QFrame):
    """The summary under the list: a heading, a note, and numbered rows of name (with a short
    explanation under it) and value."""

    def __init__(self):
        super().__init__()
        self.setObjectName("summary")
        self.setStyleSheet("QFrame#summary { background: #FFFFFF; border: 1px solid #E5E5E5; border-radius: 6px; }"
                           "QLabel { border: 0; background: transparent; }")
        lay = QVBoxLayout(self)
        lay.setContentsMargins(12, 8, 12, 8)
        lay.setSpacing(4)
        self.head = label("")
        self.head.setStyleSheet("font-weight: 600;")
        self.note = hint("")
        self.grid = QGridLayout()
        self.grid.setHorizontalSpacing(10)
        self.grid.setVerticalSpacing(4)
        self.grid.setColumnStretch(1, 1)
        lay.addWidget(self.head)
        lay.addWidget(self.note)
        lay.addLayout(self.grid)

    def show_rows(self, head, note="", rows=()):
        """rows: [(name, explanation, value, bad)]."""
        self.head.setText(head)
        self.note.setText(note)
        self.note.setVisible(bool(note))
        while self.grid.count():
            w = self.grid.takeAt(0).widget()
            if w:
                w.hide()
                w.deleteLater()
        for i, (name, explain, value, bad) in enumerate(rows):
            colour = f"color: {BAD_TEXT};" if bad else ""
            num = label(f"{i + 1}.", wrap=False)
            num.setStyleSheet(f"color: {BAD_TEXT if bad else MUTED};")
            text = QWidget()
            tl = QVBoxLayout(text)
            tl.setContentsMargins(0, 0, 0, 0)
            tl.setSpacing(0)
            n = label(name)
            n.setStyleSheet(colour)
            tl.addWidget(n)
            if explain:
                e = hint(explain)
                e.setStyleSheet(colour + "font-size: 8pt;")
                tl.addWidget(e)
            val = label(value, wrap=False)
            val.setStyleSheet(colour + "font-weight: 600;")
            self.grid.addWidget(num, i, 0, Qt.AlignTop)
            self.grid.addWidget(text, i, 1)
            self.grid.addWidget(val, i, 2, Qt.AlignTop | Qt.AlignTrailing)
        self.update()                                     # the whole box: no edge of old text left

    def plain(self):
        """All the summary's text, for tests."""
        parts = [self.head.text(), self.note.text()]
        for i in range(self.grid.count()):
            w = self.grid.itemAt(i).widget()
            parts += [lb.text() for lb in ([w] if hasattr(w, "text") else w.findChildren(type(self.head)))]
        return " | ".join(p for p in parts if p)


class LoadWorker(QObject):
    """Lists the archive's chats, then counts each one, in the background. What was counted is kept
    (even when stopped half way), so counting goes on from there the next time."""
    listed = Signal(list)
    scanned = Signal(int)
    finished = Signal()

    def __init__(self, archive_dir):
        super().__init__()
        self.archive_dir, self.stop, self.chats = archive_dir, False, []

    def run(self):
        stop = lambda: self.stop    # noqa: E731
        try:
            self.chats = ex.load_cache(self.archive_dir) or ex.list_chats(self.archive_dir, stop)
        except (InterruptedError, OSError):
            self.finished.emit()
            return
        self.listed.emit(self.chats)
        todo = [i for i, c in enumerate(self.chats) if not c.scanned]
        for i in todo:
            if self.stop:
                break
            try:
                ex.scan(self.archive_dir, self.chats[i], stop)
                self.scanned.emit(i)
            except InterruptedError:
                break
            except OSError:
                pass
        if todo and any(c.scanned for c in self.chats):
            ex.save_cache(self.archive_dir, self.chats)
        self.finished.emit()


class ExportWorker(QObject):
    progress = Signal(int, int, str, float, float)
    finished = Signal(list)

    def __init__(self, args, kwargs):
        super().__init__()
        self.args, self.kwargs, self.stop = args, kwargs, False

    def run(self):
        try:
            res = ex.export(*self.args, **self.kwargs, cancelled=lambda: self.stop,
                            progress=lambda *a: self.progress.emit(*a))
        except InterruptedError:
            res = []
        except OSError as e:
            res = [ex.Result(tr("Export"), "failed", error=e.strerror or str(e))]
        self.finished.emit(res)


class ExportDialog(QDialog):
    def __init__(self, archives, archive_path=None, pages=(), chat_names=(), parent=None):
        """archives: [{"name", "path"}]. pages / chat_names: chats to select at first."""
        super().__init__(parent)
        self.setWindowTitle(tr("Export chats"))
        self.resize(760, 640)
        self.archives = [a for a in archives if ex.is_archive(a["path"])]
        self.want_pages, self.want_names = set(pages), set(chat_names)
        self.chats, self.thread, self.worker, self.results = [], None, None, []
        self.stack = QStackedWidget()
        QVBoxLayout(self).addWidget(self.stack)
        self.stack.addWidget(self._choose_page())
        self.stack.addWidget(self._progress_page())
        self.stack.addWidget(self._report_page())
        start = 0
        for i, a in enumerate(self.archives):
            if archive_path and os.path.normcase(os.path.normpath(a["path"])) == os.path.normcase(os.path.normpath(archive_path)):
                start = i
        for a in self.archives:
            self.arch.addItem(a["name"], a["path"])
        self.arch.setCurrentIndex(start)
        self.arch.currentIndexChanged.connect(self.load)
        self.load()

    # ------------------------------------------------------------- page 1: choose
    def _choose_page(self):
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setSpacing(10)
        self.arch = QComboBox()
        lay.addLayout(hrow(label(tr("Archive"), "h2", wrap=False), self.arch, "stretch"))
        self.one_per, self.together = QRadioButton(tr("One file per chat")), QRadioButton(tr("One file for all the selected chats"))
        self.one_per.setChecked(True)
        grp = QButtonGroup(w)
        grp.addButton(self.one_per)
        grp.addButton(self.together)
        self.one_per.toggled.connect(self.update_summary)
        lay.addLayout(hrow(self.one_per, self.together, "stretch", spacing=24))
        self.filter = QLineEdit()
        self.filter.setPlaceholderText(tr("Filter by name"))
        self.filter.textChanged.connect(self.apply_filter)
        all_, none = button(tr("Select all")), button(tr("Clear selection"))
        all_.clicked.connect(lambda: self.check_visible(True))
        none.clicked.connect(lambda: self.check_visible(False))
        lay.addLayout(hrow(self.filter, all_, none))
        self.table = QTableWidget(0, 4)
        self.table.setHorizontalHeaderLabels([tr("Chat"), tr("Messages"), tr("Size"), tr("Missing")])
        self.table.verticalHeader().hide()
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        h = self.table.horizontalHeader()
        h.setSectionResizeMode(0, QHeaderView.Stretch)
        fm = self.table.fontMetrics()
        widest = {1: ltr("9,999,999"), 2: size_text(999.99e9), 3: ltr("999,999")}
        for i, sample in widest.items():                  # the largest value fits, counted or not
            h.setSectionResizeMode(i, QHeaderView.Fixed)
            head = self.table.horizontalHeaderItem(i).text()
            self.table.setColumnWidth(i, max(fm.horizontalAdvance(sample), fm.horizontalAdvance(head)) + 24)
        self.table.itemChanged.connect(lambda _it: self.update_summary())
        self.table.cellDoubleClicked.connect(self.toggle_row)
        lay.addWidget(self.table, 1)
        self.status = hint("")
        lay.addWidget(self.status)
        self.folder = PathField("dir")
        self.folder.edit.textChanged.connect(lambda _t: self.update_summary())
        lay.addLayout(hrow(label(tr("Save in"), "h2", wrap=False), self.folder))
        self.summary = SummaryBox()
        lay.addWidget(self.summary)
        self.privacy = Note("warn")
        lay.addWidget(self.privacy)
        go, close = button(tr("Export"), primary=True), button(tr("Cancel"))
        go.clicked.connect(self.start)
        close.clicked.connect(self.reject)
        lay.addLayout(hrow(go, close, "stretch"))
        return w

    def load(self):
        self.stop_scan()
        a = self.archives[self.arch.currentIndex()] if self.archives else None
        self.archive, self.chats = a, []
        self.table.setRowCount(0)
        self.folder.set_path(ex.default_folder(a["path"]) if a else "")
        self.status.setText(tr("Reading the chats of the archive…") if a else "")
        self.update_summary()
        if a:
            self.scan_thread = QThread()
            self.scanner = LoadWorker(a["path"])
            self.scanner.moveToThread(self.scan_thread)
            self.scan_thread.started.connect(self.scanner.run)
            self.scanner.listed.connect(self.fill)
            self.scanner.scanned.connect(self.show_counts)
            self.scanner.finished.connect(self.counted)
            self.scanner.finished.connect(self.scan_thread.quit)
            self.scan_thread.start()

    def _stale(self):
        """A signal from the counting of an archive no longer shown (the archive was changed)."""
        return self.sender() is not None and self.sender() is not getattr(self, "scanner", None)

    def fill(self, chats):
        if self._stale():
            return
        self.chats = chats
        self.table.setUpdatesEnabled(False)               # thousands of rows: draw once, at the end
        self.table.blockSignals(True)
        self.table.setRowCount(len(self.chats))
        for i, c in enumerate(self.chats):
            it = QTableWidgetItem(c.name)
            it.setFlags(it.flags() | Qt.ItemIsUserCheckable)
            want = bool(set(c.pages) & self.want_pages) or c.name in self.want_names
            it.setCheckState(Qt.Checked if want else Qt.Unchecked)
            self.table.setItem(i, 0, it)
            for j in (1, 2, 3):
                cell = QTableWidgetItem("…")
                cell.setTextAlignment(Qt.AlignCenter)
                self.table.setItem(i, j, cell)
            if c.scanned:
                self.show_counts(i, quiet=True)
        self.table.blockSignals(False)
        self.table.setUpdatesEnabled(True)
        self.want_pages, self.want_names = set(), set()     # only for the archive it was opened on
        self.apply_filter(self.filter.text())
        self.progress_text()
        first = next((i for i, c in enumerate(self.chats) if self.table.item(i, 0).checkState() == Qt.Checked), None)
        if first is not None:
            self.table.scrollToItem(self.table.item(first, 0))
        self.update_summary()

    def progress_text(self):
        done = sum(c.scanned for c in self.chats)
        if done < len(self.chats):
            self.status.setText(tr("Counting messages and files: {i} of {n} chats. You can choose and export meanwhile.")
                                .format(i=ltr(f"{done:,}"), n=ltr(f"{len(self.chats):,}")))
        else:
            self.status.setText(tr("Chats: {n}").format(n=ltr(f"{len(self.chats):,}")))

    def counted(self):
        if self._stale():
            return
        if self.chats and all(c.scanned for c in self.chats):
            self.status.setText(tr("Chats: {n}").format(n=ltr(f"{len(self.chats):,}")))
        elif not self.chats and self.archive:
            self.status.setText("")
        self.update_summary()

    def stop_scan(self):
        if getattr(self, "scan_thread", None):
            self.scanner.stop = True
            self.scan_thread.quit()
            self.scan_thread.wait()
            self.scan_thread = None

    def show_counts(self, i, quiet=False):
        if not quiet and self._stale():
            return
        c = self.chats[i]
        if not quiet:
            self.table.blockSignals(True)
        for j, v in ((1, ltr(f"{c.messages:,}")), (2, size_text(c.size)), (3, ltr(f"{c.missing:,}") if c.missing else "0")):
            self.table.item(i, j).setText(v)
        if quiet:
            return
        self.table.blockSignals(False)
        if i % 25 == 0 or i == len(self.chats) - 1:
            self.progress_text()
        if self.table.item(i, 0).checkState() == Qt.Checked:
            self.update_summary()

    def apply_filter(self, text):
        t = text.strip().casefold()
        for i, c in enumerate(self.chats):
            self.table.setRowHidden(i, bool(t) and t not in c.name.casefold())

    def check_visible(self, on):
        self.table.blockSignals(True)
        for i in range(self.table.rowCount()):
            if not self.table.isRowHidden(i):
                self.table.item(i, 0).setCheckState(Qt.Checked if on else Qt.Unchecked)
        self.table.blockSignals(False)
        self.update_summary()

    def toggle_row(self, row, _col):
        it = self.table.item(row, 0)
        it.setCheckState(Qt.Unchecked if it.checkState() == Qt.Checked else Qt.Checked)

    def selected(self):
        items = [self.table.item(i, 0) for i in range(min(len(self.chats), self.table.rowCount()))]
        return [self.chats[i] for i, it in enumerate(items) if it is not None and it.checkState() == Qt.Checked]

    def update_summary(self):
        sel = self.selected()
        self.privacy.set_text(privacy_text(len(sel)))
        if not self.archives:
            self.summary.show_rows(tr("No archive to export from yet."))
            return
        if not sel:
            self.summary.show_rows(tr("Choose the chats to export."))
            return
        combined = self.together.isChecked() and len(sel) > 1
        head = (tr("{n} chats in one file").format(n=ltr(len(sel))) if combined else
                tr("{n} chats, {n} files").format(n=ltr(len(sel))) if len(sel) > 1 else tr("1 chat, 1 file"))
        note = (tr("A picture shared in two chats is saved once, and the file has an index page of the chats.")
                if combined else
                tr("A picture shared in two chats is copied into the file of each.") if len(sel) > 1 else "")
        if not all(c.scanned for c in sel):
            self.summary.show_rows(head, tr("Counting the files…"))
            return
        size = ex.export_size(self.archive["path"], sel, combined)
        need = ex.needed_bytes(self.archive["path"], sel, combined)
        missing, broken = sum(c.missing for c in sel), sum(len(c.broken) for c in sel)
        free = ex.free_bytes(self.folder.path()) if self.folder.path() else None
        rows = [(tr("Size"), "", size_text(size), False)]
        if free is not None:
            rows.append((tr("Free space on the drive"), tr("Not enough for the export.") if free < need else "",
                         size_text(free), free < need))
        rows.append((tr("Media missing from the archive itself"),
                     tr("It was not on the phone when the archive was made. It shows on the page as in your "
                        "archive, and is listed in a file inside the export."), ltr(f"{missing:,}"), False))
        if broken:
            rows.append((tr("Links that do not find their file"),
                         tr("The files were in the archive and then disappeared from its folder. They are listed "
                            "in the same file."), ltr(f"{broken:,}"), True))
        self.summary.show_rows(head, note, rows)

    # ------------------------------------------------------------- page 2: progress
    def _progress_page(self):
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.addStretch(1)
        self.p_head = label("", "h2")
        self.p_bar = QProgressBar()
        self.p_bar.setRange(0, 1000)
        self.p_bar.setTextVisible(False)
        self.p_bar.setFixedHeight(6)
        self.p_bar.setStyleSheet("QProgressBar { background: #E3E3E3; border: 0; border-radius: 3px; }"
                                 "QProgressBar::chunk { background: #005FB8; border-radius: 3px; }")
        self.p_detail = hint("")
        self.stop_btn = button(tr("Stop"))
        self.stop_btn.clicked.connect(self.stop_export)
        for x in (self.p_head, self.p_bar, self.p_detail):
            lay.addWidget(x)
        lay.addStretch(1)
        lay.addLayout(hrow(self.stop_btn, "stretch"))
        return w

    def start(self):
        sel = self.selected()
        if not sel:
            message(self, "warn", tr("Export chats"), tr("Choose the chats to export."))
            return
        folder = self.folder.path()
        if not folder:
            message(self, "warn", tr("Export chats"), tr("Choose the folder to save in."))
            return
        norm = lambda p: os.path.normcase(os.path.normpath(os.path.abspath(p)))   # noqa: E731
        if norm(folder) == norm(self.archive["path"]) or norm(folder).startswith(norm(self.archive["path"]) + os.sep):
            message(self, "warn", tr("Export chats"), tr("Save the export outside the archive folder: it is not part of the archive."))
            return
        combined = self.together.isChecked() and len(sel) > 1
        if all(c.scanned for c in sel):
            free, need = ex.free_bytes(folder), ex.needed_bytes(self.archive["path"], sel, combined)
            if free is not None and free < need:
                message(self, "warn", tr("Export chats"), tr("Not enough free space: the export needs {n}, the drive has {f}.")
                        .format(n=size_text(need), f=size_text(free)))
                return
        self.stop_scan()
        self.export_folder = folder
        self.stack.setCurrentIndex(1)
        self.p_head.setText(tr("Preparing…"))
        self.thread = QThread()
        self.worker = ExportWorker((self.archive["path"], self.archive["name"], sel, folder), {"combined": combined})
        self.worker.moveToThread(self.thread)
        self.thread.started.connect(self.worker.run)
        self.worker.progress.connect(self.on_progress)
        self.worker.finished.connect(self.show_report)
        self.thread.start()

    def on_progress(self, number, count, name, done, total):
        self.p_head.setText(tr("Chat {i} of {n}: {name}").format(i=ltr(number), n=ltr(count), name=name) if count > 1
                            else name)
        self.p_bar.setValue(int(done * 1000 / total) if total else 0)
        self.p_detail.setText(f"{size_text(done)} / {size_text(total)}")

    def stop_export(self):
        if self.worker and ask(self, tr("Stop"), tr("Stop the export? The chats already exported stay as they are; "
                                                     "the one being exported now is not kept.")):
            self.stop_btn.setEnabled(False)
            self.worker.stop = True

    # ------------------------------------------------------------- page 3: report
    def _report_page(self):
        w = QWidget()
        lay = QVBoxLayout(w)
        self.r_head = label("", "h2")
        self.r_list = QTableWidget(0, 3)
        self.r_list.horizontalHeader().hide()
        self.r_list.verticalHeader().hide()
        self.r_list.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.r_list.setSelectionMode(QAbstractItemView.NoSelection)
        self.r_list.setWordWrap(True)
        h = self.r_list.horizontalHeader()
        h.setSectionResizeMode(0, QHeaderView.ResizeToContents)
        h.setSectionResizeMode(1, QHeaderView.ResizeToContents)
        h.setSectionResizeMode(2, QHeaderView.Stretch)
        self.r_list.setShowGrid(False)
        self.r_list.setFocusPolicy(Qt.NoFocus)
        self.r_path = hint("")
        self.r_path.setTextInteractionFlags(Qt.TextSelectableByMouse)
        lay.addWidget(self.r_head)
        lay.addWidget(self.r_list, 1)
        lay.addWidget(self.r_path)
        opn, close = button(tr("Open the export folder"), primary=True), button(tr("Close"))
        opn.clicked.connect(self.open_folder)
        close.clicked.connect(self.accept)
        lay.addLayout(hrow(opn, close, "stretch"))
        return w

    def show_report(self, results):
        self.thread.quit()
        self.thread.wait()
        self.thread = self.worker = None
        self.stop_btn.setEnabled(True)
        self.results = results
        if not results:
            results = [ex.Result(tr("Export"), "stopped")]
        ok = sum(r.status == "done" for r in results)
        self.r_head.setText(tr("Export finished: {ok} of {n}").format(ok=ltr(ok), n=ltr(len(results))))
        self.r_list.setRowCount(len(results))
        for i, r in enumerate(results):
            if r.status == "done":
                parts = [tr("Done")]
                if r.missing:
                    parts.append(tr("{n} missing from the archive, listed in the file").format(n=ltr(r.missing)))
                if r.broken:
                    parts.append(tr("{n} links without a file").format(n=ltr(r.broken)))
                state = " · ".join(parts)
            elif r.status == "stopped":
                state = tr("Stopped, not kept")
            else:
                state = tr("Failed") + (f": {r.error}" if r.error else "")
            self.r_list.setItem(i, 0, QTableWidgetItem(str(i + 1)))
            self.r_list.setItem(i, 1, QTableWidgetItem(r.name))
            cell = QTableWidgetItem(state)
            if r.status != "done" or r.broken:
                cell.setForeground(QColor(BAD_TEXT))
            self.r_list.setItem(i, 2, cell)
        self.r_list.resizeRowsToContents()
        self.r_path.setText(ltr(self.export_folder))
        self.stack.setCurrentIndex(2)

    def open_folder(self):
        from .app import open_path
        open_path(self.export_folder)

    # ------------------------------------------------------------- closing
    def reject(self):
        if self.worker:
            self.stop_export()
            return
        self.stop_scan()
        super().reject()

    def accept(self):
        self.stop_scan()
        super().accept()

    def closeEvent(self, e):
        if self.worker:
            e.ignore()
            self.stop_export()
            return
        self.stop_scan()
        super().closeEvent(e)

