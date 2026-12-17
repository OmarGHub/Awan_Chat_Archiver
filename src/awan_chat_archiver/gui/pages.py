"""The archiving pages: setup, running (eight numbered stages) and the result (OK or failed)."""
import os
import time

from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtWidgets import (QAbstractItemView, QCheckBox, QFrame, QGridLayout, QHBoxLayout, QHeaderView,
                               QLabel, QLineEdit, QPlainTextEdit, QProgressBar, QRadioButton, QScrollArea,
                               QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget)

from .. import config, engine, i18n, pipeline, sources, verify
from ..i18n import is_rtl, tr
from .widgets import (BAD_TEXT, MUTED, OK_TEXT, Card, Note, PathField, button, h1, hint, hrow, label, ltr)

VERSION = "1.1.3"


def page_frame():
    """A page: scrollable content on top, footer row at the bottom. Returns (page, content_layout, footer_layout)."""
    page = QWidget()
    page.setObjectName("page")
    outer = QVBoxLayout(page)
    outer.setContentsMargins(0, 0, 0, 0)
    outer.setSpacing(0)
    scroll = QScrollArea()
    scroll.setWidgetResizable(True)
    scroll.setFrameShape(QFrame.NoFrame)
    inner = QWidget()
    inner.setObjectName("page")
    content = QVBoxLayout(inner)
    content.setContentsMargins(24, 18, 24, 16)
    content.setSpacing(14)
    scroll.setWidget(inner)
    outer.addWidget(scroll, 1)
    foot = QFrame()
    foot.setObjectName("footer")
    footer = QHBoxLayout(foot)
    footer.setContentsMargins(24, 12, 24, 12)
    footer.setSpacing(8)
    outer.addWidget(foot)
    return page, content, footer


def filter_text(filters):
    lines = []
    for i, (kind, val) in enumerate(filters, 1):
        if kind == "hidden":
            t = tr("Hidden chats excluded (on this screen)")
        elif kind == "dates":
            t = tr("Date range only: {a} to {b} (in Settings)").format(a=ltr(val[0] or "…"), b=ltr(val[1] or "…"))
        elif kind == "include":
            t = tr("Only chats of these numbers: {n} (in Settings)").format(n=ltr(", ".join(val)))
        else:
            t = tr("Excluded numbers: {n} (in Settings)").format(n=ltr(", ".join(val)))
        lines.append(f"{i}. {t}")
    return lines


def settings_summary(s):
    parts = [tr("HTML pages")]
    if s.get("out_txt"):
        parts[0] = tr("HTML pages and text copy")
    if s.get("out_json"):
        parts[0] += " + JSON"
    parts.append({"none": tr("No splitting"), "auto": tr("Automatic splitting")}.get(
        s.get("split_mode"), tr("Pages of {n} MB").format(n=s.get("split_mb"))))
    # media options change what is written (and the space needed), so they are shown too
    if s.get("separate_media"):
        parts.append(tr("Separate copy per chat"))
    if s.get("embed_exif"):
        parts.append(tr("Message date inside photo data (EXIF)"))
    if s.get("rename_media"):
        parts.append(tr("Date in media file names"))
    return " · ".join(parts)


# ===================================================================== setup
class SetupPage(QWidget):
    start_requested = Signal(object)        # pipeline.Options
    open_settings = Signal()

    def __init__(self, settings, parent=None):
        super().__init__(parent)
        self.s = settings
        page, c, f = page_frame()
        QVBoxLayout(self).addWidget(page)
        self.layout().setContentsMargins(0, 0, 0, 0)

        c.addWidget(h1(tr("New archive")))
        c.addWidget(hint(tr("Choose the backup, the key and the output folder, then start. "
                            "Nothing is deleted while it runs.")))
        grid = QGridLayout()
        grid.setHorizontalSpacing(14)
        grid.setVerticalSpacing(14)
        c.addLayout(grid)
        left, right = QVBoxLayout(), QVBoxLayout()
        left.setSpacing(14)
        right.setSpacing(14)
        grid.addLayout(left, 0, 0, Qt.AlignTop)
        grid.addLayout(right, 0, 1, Qt.AlignTop)
        grid.setColumnStretch(0, 1)
        grid.setColumnStretch(1, 1)

        # 1 backup
        card = Card(tr("1. WhatsApp backup (Android)"))
        self.r_file = QRadioButton(tr("Compressed file (zip / tar)"))
        self.r_folder = QRadioButton(tr("Folder"))
        card.add(hrow(self.r_folder, self.r_file, "stretch", spacing=18))
        self.src = PathField("file", "Zip / Tar (*.zip *.tar *.tar.gz *.tgz *.tar.xz *.tar.bz2)")
        card.add(self.src)
        self.src_info = hint("")
        card.add(self.src_info)
        (self.r_file if settings.get("source_kind") != "folder" else self.r_folder).setChecked(True)
        self.r_file.toggled.connect(self._kind_changed)
        self._kind_changed()
        self.src.set_path(settings.get("source", ""))
        self.src.edit.editingFinished.connect(self.update_source_info)
        self.src.browse.clicked.connect(self.update_source_info)
        left.addWidget(card)

        # 2 key
        card = Card(tr("2. Encryption key"))
        self.key = QLineEdit()
        self.key.setEchoMode(QLineEdit.Password)
        self.key.setLayoutDirection(Qt.LeftToRight)
        self.key.setAlignment(Qt.AlignLeft | Qt.AlignVCenter)
        self.key.setMaxLength(100)
        self.key.textChanged.connect(self._key_changed)
        self.show_key = button(tr("Show"))
        self.show_key.setCheckable(True)
        self.show_key.toggled.connect(lambda on: self.key.setEchoMode(QLineEdit.Normal if on else QLineEdit.Password))
        card.add(hrow(self.key, self.show_key))
        self.key_hint = hint("")
        card.add(self.key_hint)
        self._key_changed()
        left.addWidget(card)

        # 3 output
        card = Card(tr("3. Output folder"))
        self.out = PathField("dir")
        self.out.set_path(settings.get("output", ""))
        self.out.edit.textChanged.connect(self.update_output_info)
        card.add(self.out)
        self.out_note = Note("warn")
        card.add(self.out_note)
        left.addWidget(card)

        # 4 contacts
        card = Card(tr("4. Contacts"))
        self.vcf = PathField("file", "vCard (*.vcf)")
        self.vcf.set_path(settings.get("vcf", ""))
        card.add(self.vcf)
        self.cc = QLineEdit(settings.get("country_code", ""))
        self.cc.setLayoutDirection(Qt.LeftToRight)
        self.cc.setAlignment(Qt.AlignCenter)
        self.cc.setFixedWidth(80)
        card.add(hrow(label(tr("Country code for numbers without one"), wrap=False), "stretch", self.cc))
        card.add(hint(tr("Optional: a contacts file (.vcf) exported from the phone or Google Contacts "
                         "adds names that WhatsApp does not hold.")))
        right.addWidget(card)

        # 5 options
        card = Card(tr("5. Options"))
        self.o_hidden = self._option(card, tr("Include hidden chats"),
                                     tr("Chats archived or hidden in WhatsApp. Not saved: it is on again for every archive."),
                                     True)
        self.o_orphans = self._option(card, tr("Orphaned media report"),
                                      tr("Files no message points to, some of them from deleted messages."),
                                      settings.get("orphan_report", True))
        self.o_index = self._option(card, tr("Build the search index"),
                                    tr("Built after verification passes, to search this archive with the others."),
                                    settings.get("build_index", True))
        self.o_hidden.toggled.connect(self.update_filters)
        right.addWidget(card)

        card = Card(tr("Verification"))
        card.setStyleSheet("QFrame#card { background: #F0F6FC; border-color: #C7DCF0; }")
        card.add(hint(tr("Runs automatically after the export and compares the database with the archive pages, "
                         "chat by chat. It cannot be skipped, and an archive that fails it is not kept.")))
        right.addWidget(card)

        c.addStretch(1)
        # current settings / filters, right above the start button
        self.summary = Note("plain", rich=True)
        self.summary.text.linkActivated.connect(lambda _l: self.open_settings.emit())
        c.addWidget(self.summary)

        self.start = button(tr("Start archiving"), primary=True)
        self.start.clicked.connect(self._start)
        self.save = button(tr("Save settings"))
        self.save.clicked.connect(self.remember)
        f.addWidget(self.start)
        f.addWidget(self.save)
        f.addStretch(1)
        self.footer = f
        self.update_output_info()
        self.update_filters()
        self.update_source_info()

    def _option(self, card, text, sub, on):
        box = QCheckBox(text)
        box.setChecked(bool(on))
        card.add(box)
        h = hint(sub)
        h.setContentsMargins(26, 0, 0, 4) if not is_rtl() else h.setContentsMargins(0, 0, 26, 4)
        card.add(h)
        return box

    def _kind_changed(self):
        self.src.mode = "file" if self.r_file.isChecked() else "dir"

    def _key_changed(self):
        k = engine.clean_key(self.key.text())
        self.key_hint.setText(tr("{n} / 64 digits · The key is never saved to a file and is cleared after "
                                 "every run.").format(n=ltr(len(k))))

    def update_source_info(self):
        p = self.src.path()
        if not p:
            self.src_info.setText("")
            return
        if os.path.isfile(p) and p.lower().endswith(".zip"):
            try:
                src = sources.inspect(p, tr)
            except sources.SourceError as e:
                self.src_info.setText(str(e))
                return
            self.src_info.setText(tr("Size {s} GB · {f} files").format(s=ltr(f"{src.size / 1e9:.1f}"),
                                                                       f=ltr(f"{src.files:,}")))
        elif os.path.exists(p):
            self.src_info.setText(tr("The size and the key are checked when you start."))
        else:
            self.src_info.setText(tr("The backup was not found."))

    def update_output_info(self):
        p = self.out.path()
        if p and os.path.isdir(p) and pipeline.is_archive(os.path.abspath(p)):
            ap = os.path.abspath(p)
            n = pipeline.run_number(os.path.dirname(ap), os.path.basename(ap))
            where = os.path.join("_Previous", os.path.basename(ap), f"Run-{n:02d}")
            self.out_note.set_text(tr("This folder holds a previous archive. It will be moved to {p} before "
                                      "starting, never deleted.").format(p=ltr(where)))
            self.out_note.show()
        elif p and os.path.isdir(p) and pipeline.is_unfinished(os.path.abspath(p)):
            self.out_note.set_text(tr("This folder holds the output of a run that did not succeed. Rename or move "
                                      "it first, then start again."))
            self.out_note.show()
        elif p and os.path.isdir(p) and os.listdir(p):
            self.out_note.set_text(tr("This folder is not empty and holds no archive. Choose an empty folder."))
            self.out_note.show()
        else:
            self.out_note.hide()

    def update_filters(self):
        filters = config.active_filters(self.s, self.o_hidden.isChecked())
        link = f'<a href="settings" style="color:#005FB8">{{}}</a>'
        if filters:
            self.summary.setStyleSheet("QFrame { background: #FFF4CE; border: 1px solid #F2D36B; border-radius: 8px; }"
                                       "QLabel { border: 0; background: transparent; }")
            body = "<br>".join(_esc(x) for x in filter_text(filters))
            self.summary.set_text(
                f"<b>{_esc(tr('This archive is filtered, so it will not be complete:'))}</b><br>{body}<br>"
                f"<span style='color:#4A4A4A'>{_esc(tr('Current settings:'))} {_esc(settings_summary(self.s))} · "
                + link.format(_esc(tr("Change settings"))) + "</span>")
        else:
            self.summary.setStyleSheet("QFrame { background: #FFFFFF; border: 1px solid #E5E5E5; border-radius: 8px; }"
                                       "QLabel { border: 0; background: transparent; }")
            self.summary.set_text(f"{_esc(tr('Current settings:'))} {_esc(settings_summary(self.s))} · "
                                  f"{_esc(tr('No filters'))} · " + link.format(_esc(tr("Change"))))

    def remember(self):
        s = self.s
        s["source_kind"] = "file" if self.r_file.isChecked() else "folder"
        s["source"], s["output"], s["vcf"] = self.src.path(), self.out.path(), self.vcf.path()
        s["country_code"] = "".join(ch for ch in self.cc.text() if ch.isdigit())
        s["orphan_report"], s["build_index"] = self.o_orphans.isChecked(), self.o_index.isChecked()
        config.save(s)

    def _start(self):
        self.remember()
        opts = pipeline.Options(self.src.path(), self.key.text(), self.out.path(), self.vcf.path(),
                                self.s["country_code"], self.o_hidden.isChecked(), self.o_orphans.isChecked(),
                                self.o_index.isChecked(), dict(self.s))
        self.start_requested.emit(opts)

    def clear_key(self):
        self.key.clear()


def _esc(t):
    return (t.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;"))


# ===================================================================== running
class StageRow(QWidget):
    def __init__(self, n, text):
        super().__init__()
        lay = QHBoxLayout(self)
        lay.setContentsMargins(16, 5, 16, 5)
        lay.setSpacing(12)
        self.num = QLabel(str(n))
        self.num.setFixedSize(26, 26)
        self.num.setAlignment(Qt.AlignCenter)
        mid = QVBoxLayout()
        mid.setSpacing(6)
        self.text = label(text, wrap=False)
        self.bar = QProgressBar()
        self.bar.setFixedHeight(4)
        self.bar.setTextVisible(False)
        self.bar.setStyleSheet("QProgressBar { background: #E3E3E3; border: 0; border-radius: 2px; }"
                               "QProgressBar::chunk { background: #005FB8; border-radius: 2px; }")
        self.bar.hide()
        mid.addWidget(self.text)
        mid.addWidget(self.bar)
        self.state = label("", wrap=False)
        self.state.setMinimumWidth(170)
        self.state.setAlignment((Qt.AlignLeft if is_rtl() else Qt.AlignRight) | Qt.AlignVCenter)
        lay.addWidget(self.num)
        lay.addLayout(mid, 1)
        lay.addWidget(self.state)
        self.set("waiting")

    def set(self, state, detail=""):
        styles = {"waiting": ("#F0F0F0", MUTED, "1px solid #D6D6D6"), "running": ("#005FB8", "white", "0"),
                  "done": ("#DFF6DD", "#0E700E", "0"), "skipped": ("#F0F0F0", MUTED, "1px solid #D6D6D6"),
                  "failed": ("#FDE7E9", "#A4262C", "0")}
        bg, fg, border = styles[state]
        self.num.setStyleSheet(f"background: {bg}; color: {fg}; border: {border}; border-radius: 13px; font-weight: 600;")
        self.text.setStyleSheet("font-weight: 600;" if state == "running" else
                                (f"color: {MUTED};" if state in ("waiting", "skipped") else ""))
        words = {"waiting": tr("Waiting"), "running": tr("Running"), "done": tr("Done"),
                 "skipped": tr("Not requested"), "failed": tr("Failed")}
        self.state.setText(words[state] + (f" · {detail}" if detail else ""))
        self.state.setStyleSheet(f"color: {MUTED};" if state != "failed" else f"color: {BAD_TEXT};")
        self.bar.setVisible(state == "running")
        if state == "running":
            self.bar.setRange(0, 0)

    def progress(self, done, total, text=""):
        if total:
            self.bar.setRange(0, 1000)
            self.bar.setValue(int(done * 1000 / total))
        if text:
            self.state.setText(text)


class RunPage(QWidget):
    stop_requested = Signal()

    STAGE_TEXTS = None

    def __init__(self, parent=None):
        super().__init__(parent)
        page, c, f = page_frame()
        QVBoxLayout(self).addWidget(page)
        self.layout().setContentsMargins(0, 0, 0, 0)
        top = QHBoxLayout()
        col = QVBoxLayout()
        col.addWidget(h1(tr("Creating the archive")))
        col.addWidget(hint(tr("You can minimize the window and keep working.")))
        top.addLayout(col, 1)
        self.elapsed = label("", wrap=False)
        top.addWidget(self.elapsed, 0, Qt.AlignBottom)
        c.addLayout(top)
        card = Card(tr("Stages"))
        card.lay.setContentsMargins(0, 10, 0, 6)
        card.lay.setSpacing(0)
        card.lay.itemAt(0).widget().setContentsMargins(16, 0, 16, 8)
        texts = [tr("Check the backup, the key and the space"), tr("Move the previous archive"),
                 tr("Copy the backup into the archive"), tr("Decrypt the messages and contacts"),
                 tr("Export the chats"), tr("Verify the archive"), tr("Orphaned media report"),
                 tr("Build the search index")]
        self.rows = []
        for i, t in enumerate(texts, 1):
            r = StageRow(i, t)
            line = QFrame()
            line.setFrameShape(QFrame.HLine)
            line.setStyleSheet("color: #EFEFEF;")
            card.add(line)
            card.add(r)
            self.rows.append(r)
        c.addWidget(card)
        c.addWidget(label(tr("Log"), "h2", wrap=False))
        self.log = QPlainTextEdit()
        self.log.setObjectName("log")
        self.log.setReadOnly(True)
        self.log.setLayoutDirection(Qt.LeftToRight)
        self.log.setMaximumBlockCount(3000)
        self.log.setMinimumHeight(110)
        c.addWidget(self.log, 1)
        self.stop = button(tr("Stop"))
        self.stop.clicked.connect(self.stop_requested.emit)
        f.addWidget(self.stop)
        f.addWidget(hint(tr("Stopping moves the partial output to _Failed and puts the previous archive back.")), 1)
        self.footer = f
        self.t0 = time.time()
        self.timer = QTimer(self)
        self.timer.timeout.connect(self._tick)

    def begin(self):
        for r in self.rows:
            r.set("waiting")
        self.log.clear()
        self.t0 = time.time()
        self.stop.setEnabled(True)
        self.timer.start(1000)
        self._tick()

    def _tick(self):
        s = int(time.time() - self.t0)
        self.elapsed.setText(tr("Elapsed") + " " + ltr(f"{s // 3600:02d}:{s % 3600 // 60:02d}:{s % 60:02d}"))

    def on_event(self, kind, d):
        if kind == "stage":
            row = self.rows[d["n"] - 1]
            detail = d.get("detail", "")
            if d["n"] == pipeline.S_PREVIOUS and d["state"] == "skipped":
                row.set("skipped")
                row.state.setText(tr("No previous archive"))
            else:
                row.set(d["state"], ltr(detail) if detail else "")
        elif kind == "progress":
            row = self.rows[d["n"] - 1]
            done, total = d["done"], d["total"]
            text = ""
            if d["n"] == pipeline.S_EXTRACT:
                text = ltr(f"{done / 1e9:.1f} / {total / 1e9:.1f} GB")
            elif d["n"] == pipeline.S_EXPORT and d.get("label"):
                lbl = {"Processing messages": tr("Messages"), "Processing media": tr("Media"),
                       "Processing vCards": tr("Contact cards"), "Generating chats": tr("Chats"),
                       "Generating JSON files": tr("Index files"), "Processing calls": tr("Calls"),
                       "Processing contacts": tr("Contacts"), "Processing reactions": tr("Reactions"),
                       "Generating text files": tr("Text copies")}.get(d["label"], d["label"])
                text = f"{lbl} {ltr(f'{done:,} / {total:,}')}"
            row.progress(done, total, text)
        elif kind == "log":
            self.log.appendPlainText(d["line"])

    def finish(self, outcome):
        self.timer.stop()
        self.stop.setEnabled(False)
        if not outcome.ok:
            for r in self.rows:
                if r.state.text().startswith(tr("Running")):
                    r.set("failed")


# ===================================================================== result
class ResultPage(QWidget):
    back = Signal()
    search_requested = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.box = QVBoxLayout(self)
        self.box.setContentsMargins(0, 0, 0, 0)
        self.inner = None
        self.footer_note = None       # makes the version note of test builds (set by the window)

    def show_outcome(self, o, run_log=""):
        from .app import open_path
        if self.inner:
            self.inner.setParent(None)
        page, c, f = page_frame()
        self.inner = page
        self.box.addWidget(page)
        if o.ok:
            filtered = bool(o.filters)
            title = tr("Archive complete. Verification result: OK")
            sub = tr("No chat is missing and no content differs from the database.")
            c.addWidget(Note("ok", f"<span style='font-size:15pt; font-weight:600; color:{OK_TEXT}'>{_esc(title)}"
                                   f"</span><br>{_esc(sub)}", rich=True))
            if filtered:
                c.addWidget(Note("warn", "<b>" + _esc(tr("This archive is filtered, so it is not complete:")) +
                                 "</b><br>" + "<br>".join(_esc(x) for x in filter_text(o.filters)), rich=True))
            tiles = QGridLayout()
            tiles.setSpacing(12)
            vals = [(f"{o.messages:,}", tr("messages")), (f"{o.chats:,}", tr("chats with messages")),
                    (f"{o.vcards:,}", tr("contact cards")),
                    (f"{o.orphans:,}" if o.orphans is not None else "—", tr("orphaned media files"))]
            for i, (v, t) in enumerate(vals):
                card = Card()
                card.lay.setSpacing(2)
                big = label(ltr(v), wrap=False)
                big.setStyleSheet("font-size: 16pt; font-weight: 600;")
                card.add(big)
                card.add(hint(t))
                tiles.addWidget(card, 0, i)
            c.addLayout(tiles)
        else:
            title = (tr("The new archive was not kept") if (o.failed or o.previous or o.left_in_place)
                     else tr("The archive was not created"))
            kept = (tr("Nothing was deleted.") if o.left_in_place
                    else tr("Nothing was deleted, and your previous archive is where it was."))
            c.addWidget(Note("bad", f"<span style='font-size:15pt; font-weight:600; color:{BAD_TEXT}'>{_esc(title)}"
                                    f"</span><br>{_esc(o.error)}<br>" + _esc(kept), rich=True))
            card = Card(tr("What happened"))
            steps = []
            if o.failed:
                steps.append(tr("The new output was moved as it is to {p} for you to inspect.").format(p=ltr(o.failed)))
            elif o.left_in_place:
                steps.append(tr("Windows did not let the new output be moved (a program is using some of its files), "
                                "so it stays as it is in {p}. Rename or move it yourself before the next archive.")
                             .format(p=ltr(o.left_in_place)))
            else:
                steps.append(tr("The run stopped before anything was moved or written to the output folder."))
            if o.left_in_place and o.previous:
                steps.append(tr("Your previous archive stays in {p}: it could not go back while the new output "
                                "holds its place.").format(p=ltr(o.previous)))
            else:
                steps.append(tr("Your previous archive, if there was one, is in its place."))
            if o.reports and os.path.isdir(o.reports):
                steps.append(tr("The verification report and the log are in {p}.").format(p=ltr(o.reports)))
            else:
                steps.append(tr("The log is saved in {p}.").format(p=ltr(run_log)))
            for i, s in enumerate(steps, 1):
                card.add(label(f"{i}. {s}"))
            c.addWidget(card)

        if o.verify is not None:
            c.addWidget(label(tr("Verification details"), "h2", wrap=False))
            c.addWidget(verify_table(o.verify))
            c.addWidget(hint(tr("Hidden chats included: {n}").format(n=ltr(o.verify.hidden_included))))

        if o.ok:
            info = Card()
            info.add(label(tr("New archive: {p}").format(p=ltr(o.output))))
            if o.previous:
                info.add(label(tr("The previous archive is kept in {p}. Delete it yourself once you have checked "
                                  "the new one.").format(p=ltr(o.previous))))
            if o.indexed is not None:
                info.add(label(tr("Search index: ready, {n} messages.").format(n=ltr(f"{o.indexed:,}"))))
            c.addWidget(info)
        c.addStretch(1)

        if o.ok:
            b = button(tr("Open archive"), primary=True)
            b.clicked.connect(lambda: open_path(o.output))
            f.addWidget(b)
            if o.indexed is not None:
                b = button(tr("Search archive"))
                b.clicked.connect(self.search_requested.emit)
                f.addWidget(b)
            b = button(tr("Verification report"))
            b.clicked.connect(lambda: open_path(os.path.join(o.reports, "verify-summary.txt")))
            f.addWidget(b)
            if o.orphans is not None:
                b = button(tr("Orphaned media"))
                b.clicked.connect(lambda: open_path(os.path.join(o.reports, "orphaned-media.csv")))
                f.addWidget(b)
        else:
            if o.reports and os.path.isdir(o.reports):
                b = button(tr("Verification report"), primary=True)
                b.clicked.connect(lambda: open_path(o.reports))
                f.addWidget(b)
            if o.failed or o.left_in_place:
                b = button(tr("Open failed folder"))
                b.clicked.connect(lambda: open_path(o.failed or o.left_in_place))
                f.addWidget(b)
            b = button(tr("Copy run details"))
            b.clicked.connect(lambda: _copy_details(o, run_log))
            f.addWidget(b)
        b = button(tr("Back to setup"))
        b.clicked.connect(self.back.emit)
        f.addWidget(b)
        f.addStretch(1)
        if self.footer_note:
            f.addWidget(self.footer_note())
        self.footer = f


_STATUS_NAMES = ("Matched by number and content", "Found by content", "Name only", "Cannot be verified",
                 "Excluded by a filter", "Content mismatch", "Missing", "Status")
_SOURCE = {}   # shown name -> its English source, filled by verify_table


def verify_table(res):
    _SOURCE.update({tr(n): n for n in _STATUS_NAMES})
    rows = [("VERIFIED", tr("Matched by number and content"), tr("Page found and its texts match")),
            ("FOUND_BY_CONTENT", tr("Found by content"), tr("Found by searching their texts")),
            ("NAME_ONLY", tr("Name only"), tr("No unique text to compare; the page exists")),
            ("UNVERIFIABLE", tr("Cannot be verified"), tr("No text at all, such as media only")),
            ("EXCLUDED", tr("Excluded by a filter"), tr("Left out on purpose by this run's filters")),
            ("MISMATCH", tr("Content mismatch"), tr("Blocks the archive if it appears")),
            ("MISSING", tr("Missing"), tr("Blocks the archive if it appears"))]
    t = QTableWidget(len(rows), 4)
    t.setHorizontalHeaderLabels(["#", tr("Status"), tr("Chats"), tr("Meaning")])
    t.verticalHeader().hide()
    t.setEditTriggers(QAbstractItemView.NoEditTriggers)
    t.setSelectionMode(QAbstractItemView.NoSelection)
    t.setFocusPolicy(Qt.NoFocus)
    for i, (k, name, mean) in enumerate(rows):
        n = res.counts.get(k, 0)
        cells = [str(i + 1), name, str(n), mean]
        for j, v in enumerate(cells):
            it = QTableWidgetItem(v)
            if k in verify.PROBLEMS and n:
                it.setBackground(Qt.GlobalColor.transparent)
                it.setForeground(Qt.red)
            elif k in verify.PROBLEMS and j == 2:
                it.setForeground(Qt.darkGreen)
            t.setItem(i, j, it)
    h = t.horizontalHeader()
    h.setSectionResizeMode(0, QHeaderView.ResizeToContents)
    # the status column fits its longest name in every language, measured with the table's own font
    # (sized to its contents, it was measured before the style sheet applied and cut the longest one)
    t.ensurePolished()
    fm = t.fontMetrics()
    width = max(fm.horizontalAdvance(x) for _k, name, _m in rows + [("", "Status", "")]
                for x in i18n.translations(_SOURCE.get(name, name)))
    h.setSectionResizeMode(1, QHeaderView.Fixed)
    t.setColumnWidth(1, width + 28)
    h.setSectionResizeMode(2, QHeaderView.ResizeToContents)
    h.setSectionResizeMode(3, QHeaderView.Stretch)
    t.setFixedHeight(t.horizontalHeader().height() + sum(t.rowHeight(i) for i in range(len(rows))) + 4)
    return t


def _copy_details(o, run_log):
    from PySide6.QtWidgets import QApplication
    from .. import APP_VERSION
    from ..config import hide_user_paths
    lines = [f"Awan Chat Archiver {APP_VERSION}", f"Engine {engine.engine_version()}", f"Error: {o.error}"]
    if o.verify is not None:
        lines.append("Verification: " + ", ".join(f"{k}={o.verify.counts.get(k, 0)}" for k in verify.STATUSES))
    if o.left_in_place:
        lines.append(f"Output left in place: {o.left_in_place}")
    lines.append(f"Log: {run_log}")
    # pasted in public bug reports: no Windows user name (it is in every path under the user's folder)
    QApplication.clipboard().setText(hide_user_paths("\n".join(lines)))
