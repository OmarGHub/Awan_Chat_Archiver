"""Settings tab: seven numbered groups, saved per Windows user and applied to every new archive.

Leaving the tab with changes not saved (another tab, the language button, closing the window) asks
first: Save, Don't save or Cancel, the buttons Windows uses for unsaved changes."""
from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (QButtonGroup, QCheckBox, QComboBox, QGridLayout, QLineEdit, QMessageBox,
                               QRadioButton, QSpinBox, QVBoxLayout, QWidget)

from .. import config
from ..i18n import is_rtl, tr
from .pages import page_frame
from .widgets import Card, DateField, Note, date_range_error, button, h1, hint, hrow, label, message

VERSION = "1.3.0"


class SettingsPage(QWidget):
    saved = Signal()

    def __init__(self, settings, parent=None):
        super().__init__(parent)
        self.s = settings
        page, c, f = page_frame()
        QVBoxLayout(self).addWidget(page)
        self.layout().setContentsMargins(0, 0, 0, 0)
        c.addWidget(h1(tr("Settings")))
        c.addWidget(hint(tr("Saved for the current Windows user and applied to every new archive.")))
        grid = QGridLayout()
        grid.setHorizontalSpacing(14)
        left, right = QVBoxLayout(), QVBoxLayout()
        left.setSpacing(14)
        right.setSpacing(14)
        grid.addLayout(left, 0, 0, Qt.AlignTop)
        grid.addLayout(right, 0, 1, Qt.AlignTop)
        grid.setColumnStretch(0, 1)
        grid.setColumnStretch(1, 1)
        c.addLayout(grid)

        card = Card(tr("1. Output formats"))
        html = self._check(card, tr("HTML pages"), tr("The archive's main format; it cannot be turned off."), True)
        html.setEnabled(False)
        self.out_txt = self._check(card, tr("Plain text copy (.txt)"),
                                   tr("Raw text any program can read many years from now. Recommended."))
        self.out_json = self._check(card, tr("JSON copy"),
                                    tr("One file per chat, for developers or moving to other programs."))
        left.addWidget(card)

        card = Card(tr("2. Page splitting"))
        self.split = QButtonGroup(self)
        self.sp_none = QRadioButton(tr("No splitting: one page per chat"))
        self.sp_auto = QRadioButton(tr("Automatic: about 4 MB per page, with previous and next links"))
        self.sp_size = QRadioButton(tr("Fixed size"))
        self.split_mb = QSpinBox()
        self.split_mb.setRange(1, 500)
        self.split_mb.setSuffix(" MB")
        self.split_mb.setLayoutDirection(Qt.LeftToRight)
        for i, r in enumerate((self.sp_none, self.sp_auto, self.sp_size)):
            self.split.addButton(r, i)
        card.add(self.sp_none)
        card.add(self.sp_auto)
        card.add(hrow(self.sp_size, self.split_mb, "stretch"))
        self.sp_size.toggled.connect(self.split_mb.setEnabled)
        card.add(hint(tr("Modern browsers open pages over 100 MB; splitting helps weaker computers.")))
        left.addWidget(card)

        card = Card(tr("3. Pages"))
        self.hide_avatars = self._check(card, tr("Hide profile pictures"), None)
        self.headline = QLineEdit()
        self.headline.setPlaceholderText(tr("Chat name"))
        card.add(hrow(label(tr("Headline at the top of each page"), wrap=False), self.headline))
        card.add(hint(tr("Type ?? where the chat name should appear.")))
        left.addWidget(card)

        card = Card(tr("6. Compatibility"))
        self.fix_dot = self._check(card, tr("Fix names ending with a dot"),
                                   tr("For keeping the archive on a USB stick or a FAT drive."))
        left.addWidget(card)

        card = Card(tr("4. Media"))
        self.separate = self._check(card, tr("Separate copy per chat"),
                                    tr("A folder per chat with its media, in addition to the original folder."))
        self.exif = self._check(card, tr("Message date inside photo data (EXIF)"),
                                tr("Photos show their real date in photo apps."))
        self.rename = self._check(card, tr("Date in media file names"), tr("Changes the file names inside the archive."))
        right.addWidget(card)

        card = Card(tr("5. Filtering"))
        self.tz = QComboBox()
        self.tz.addItem(tr("This computer's zone"), "system")
        for h in range(-12, 15):
            self.tz.addItem(f"UTC{h:+03d}:00", str(h))
        card.add(hrow(label(tr("Time zone"), wrap=False), self.tz, "stretch"))
        self.date_on = QCheckBox(tr("Archive a date range only"))
        card.add(self.date_on)
        self.d1, self.d2 = DateField(), DateField()          # 1.2.0: typed or picked from a calendar
        DateField.period(self.d1, self.d2)
        self.date_row = QWidget()
        self.date_row.setLayout(hrow(label(tr("From"), wrap=False), self.d1, label(tr("to"), wrap=False), self.d2,
                                     "stretch"))
        card.add(self.date_row)
        self.date_on.toggled.connect(self.date_row.setEnabled)
        self.inc, self.exc = QLineEdit(), QLineEdit()
        for e in (self.inc, self.exc):
            e.setPlaceholderText(tr("None"))
            e.setLayoutDirection(Qt.LeftToRight)
        card.add(hrow(label(tr("Include only these numbers"), wrap=False), self.inc))
        card.add(hrow(label(tr("Exclude these numbers"), wrap=False), self.exc))
        card.add(hint(tr("Numbers with the country code, separated by commas, for example 9665xxxxxxxx, 9665yyyyyyyy.")))
        card.add(Note("warn", tr("Any filter makes the archive incomplete on purpose. Verification takes it into "
                                 "account, and the report states how the archive was filtered.")))
        right.addWidget(card)

        card = Card(tr("7. Diagnostics"))
        self.debug = self._check(card, tr("Detailed log"), tr("Helps when reporting a problem; the log grows larger."))
        right.addWidget(card)

        card = Card(tr("8. Updates"))
        self.up_check = self._check(card, tr("Check for updates at start"), tr("Asks GitHub for the latest version number only"))
        # under the first, indented: it can be chosen only with it
        self.up_download = QCheckBox(tr("Download the update automatically"))
        self.up_download.setStyleSheet("QCheckBox { margin-%s: 26px; }" % ("right" if is_rtl() else "left"))
        card.add(self.up_download)
        h = hint(tr("Downloads the new version's file and checks its fingerprint"))
        h.setContentsMargins(0, 0, 52, 4) if is_rtl() else h.setContentsMargins(52, 0, 0, 4)
        card.add(h)
        self.up_check.toggled.connect(self._update_options)
        right.addWidget(card)
        c.addStretch(1)

        self.save_btn = button(tr("Save"), primary=True)
        self.save_btn.clicked.connect(self.save)
        reset = button(tr("Restore defaults"))
        reset.clicked.connect(self.reset)
        f.addWidget(self.save_btn)
        f.addWidget(reset)
        f.addStretch(1)
        self.footer = f
        self.load(self.s)

    def _check(self, card, text, sub, on=False):
        box = QCheckBox(text)
        box.setChecked(on)
        card.add(box)
        if sub:
            h = hint(sub)
            h.setContentsMargins(0, 0, 26, 4) if is_rtl() else h.setContentsMargins(26, 0, 0, 4)
            card.add(h)
        return box

    def load(self, s):
        self._fill(s)
        self._clean = self._values()

    def _fill(self, s):
        self.out_txt.setChecked(s["out_txt"])
        self.out_json.setChecked(s["out_json"])
        {"none": self.sp_none, "auto": self.sp_auto}.get(s["split_mode"], self.sp_size).setChecked(True)
        self.split_mb.setValue(int(s["split_mb"] or 10))
        self.split_mb.setEnabled(s["split_mode"] == "size")
        self.hide_avatars.setChecked(s["hide_avatars"])
        self.headline.setText(s["headline"])
        self.separate.setChecked(s["separate_media"])
        self.exif.setChecked(s["embed_exif"])
        self.rename.setChecked(s["rename_media"])
        self.tz.setCurrentIndex(max(0, self.tz.findData(str(s["tz_mode"]))))
        self.date_on.setChecked(s["date_filter"])
        self.date_row.setEnabled(s["date_filter"])
        self.d1.setText(s["date_from"])
        self.d2.setText(s["date_to"])
        self.inc.setText(s["include_numbers"])
        self.exc.setText(s["exclude_numbers"])
        self.fix_dot.setChecked(s["fix_dot_files"])
        self.debug.setChecked(s["debug_log"])
        self.up_check.setChecked(s["update_check"])
        self.up_download.setChecked(s["update_check"] and s["update_download"])
        self._update_options()

    def _update_options(self):
        """Downloading by itself only with checking by itself."""
        on = self.up_check.isChecked()
        self.up_download.setEnabled(on)
        if not on:
            self.up_download.setChecked(False)

    def _values(self):
        """What the form holds, as it would be saved."""
        return {
            "out_txt": self.out_txt.isChecked(), "out_json": self.out_json.isChecked(),
            "split_mode": ("none", "auto", "size")[self.split.checkedId()],
            "split_mb": self.split_mb.value(),
            "hide_avatars": self.hide_avatars.isChecked(), "headline": self.headline.text().strip(),
            "separate_media": self.separate.isChecked(), "embed_exif": self.exif.isChecked(),
            "rename_media": self.rename.isChecked(),
            "tz_mode": self.tz.currentData(),
            "date_filter": self.date_on.isChecked(),
            "date_from": self.d1.text().strip(), "date_to": self.d2.text().strip(),
            "include_numbers": self.inc.text().strip(), "exclude_numbers": self.exc.text().strip(),
            "fix_dot_files": self.fix_dot.isChecked(), "debug_log": self.debug.isChecked(),
            "update_check": self.up_check.isChecked(),
            "update_download": self.up_check.isChecked() and self.up_download.isChecked(),
        }

    def has_changes(self):
        """True if the form holds something not saved (Restore defaults included)."""
        return self._values() != self._clean

    def _error(self):
        err = date_range_error(self.d1, self.d2)
        if err:
            return err
        if self.date_on.isChecked() and not (self.d1.text().strip() or self.d2.text().strip()):
            return tr("Write at least one date for the date range, or turn it off.")
        return None

    def save(self, quiet=False):
        """Save the form. Returns False (and says why) if a value is not valid. quiet: no "Settings
        saved." message, when saving on the way out of the tab."""
        err = self._error()
        if err:
            message(self, "warn", tr("Settings"), err)
            return False
        values = self._values()
        self.s.update(values)
        config.save(self.s)
        self._clean = values
        self.saved.emit()
        if not quiet:
            message(self, "info", tr("Settings"), tr("Settings saved."))
        return True

    def confirm_leave(self):
        """Before leaving the tab: True to go on. With unsaved changes, asks Save / Don't save / Cancel."""
        if not self.has_changes():
            return True
        box = QMessageBox(self)
        box.setIcon(QMessageBox.NoIcon)
        box.setWindowTitle(tr("Settings"))
        box.setText(tr("Do you want to save your changes to the settings?"))
        box.setInformativeText(tr("If you don't save them, the settings stay as they were before you changed them."))
        save = box.addButton(tr("Save"), QMessageBox.AcceptRole)
        discard = box.addButton(tr("Don't save"), QMessageBox.DestructiveRole)
        cancel = box.addButton(tr("Cancel"), QMessageBox.RejectRole)
        box.setDefaultButton(save)
        box.setEscapeButton(cancel)
        box.exec()
        clicked = box.clickedButton()
        if clicked is save:
            return self.save(quiet=True)
        if clicked is discard:
            self.load(self.s)
            return True
        return False

    def reset(self):
        d = dict(config.DEFAULTS)
        self._fill(d)          # not saved until Save; leaving the tab asks
