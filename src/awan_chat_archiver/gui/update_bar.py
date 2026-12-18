"""Updates in the window: the check and the download in the background, and the bar under the tabs.

The Updater lives as long as the window (the bar is made anew when the language changes, and shows
its state). Nothing starts by itself unless the user turned the settings on; the About window's
button checks at any time. While an archive is being made nothing is checked or downloaded, and a
downloaded setup program waits until the archive finishes.
"""
import os

from PySide6.QtCore import QObject, QProcess, QThread, QUrl, Signal
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import QFrame, QHBoxLayout, QProgressBar

from .. import APP_VERSION, update
from ..i18n import tr
from .widgets import BAD_BG, BAD_BORDER, INFO_BG, INFO_BORDER, OK_BG, OK_BORDER, button, label, ltr

VERSION = "1.0.0"


class _Job(QObject):
    """Runs fn(job) in a thread; result(value) or failed(kind, text). kind: "verify", "nodigest",
    "cancel" or "error"."""
    result = Signal(object)
    failed = Signal(str, str)
    progress = Signal(int, int)

    def __init__(self, fn):
        super().__init__()
        self.fn = fn
        self.stop = False

    def run(self):
        try:
            self.result.emit(self.fn(self))
        except InterruptedError:
            self.failed.emit("cancel", "")
        except update.VerifyError as e:
            self.failed.emit("verify", str(e))
        except update.NoDigestError as e:
            self.failed.emit("nodigest", str(e))
        except Exception as e:                  # noqa: BLE001 - shown as "could not", never raised in the window
            self.failed.emit("error", str(e))


class Updater(QObject):
    """State: "none" (nothing to show), "available", "downloading", "ready", "mismatch" (the file did
    not match and was deleted), "nodigest" (no SHA-256 to check it with) or "failed" (it stopped)."""
    changed = Signal()
    checked = Signal(str)        # for the About window: "latest", "available", "error"

    def __init__(self, settings, parent=None):
        super().__init__(parent)
        self.s = settings
        self.state = "none"
        self.info = None
        self.path = None
        self.done = self.total = 0
        self.busy = False            # an archive is being made
        self._thread = self._job = None
        self.setup = self._installed()

    @staticmethod
    def _installed():
        try:
            return update.installed()
        except OSError:
            return False

    # -------------------------------------------------------------- background
    def _start(self, fn, on_result, on_failed):
        if self._thread is not None:
            return False
        self._thread = QThread()
        self._job = _Job(fn)
        self._job.moveToThread(self._thread)
        self._thread.started.connect(self._job.run)
        self._job.result.connect(self._end)        # first, so a handler may start the next job (the download)
        self._job.failed.connect(self._end)
        self._job.result.connect(on_result)
        self._job.failed.connect(on_failed)
        self._job.progress.connect(self._on_progress)
        self._thread.start()
        return True

    def _end(self, *_a):
        if self._thread is not None:
            self._thread.quit()
            self._thread.wait()
        self._thread = self._job = None

    # -------------------------------------------------------------- check
    def check_at_start(self):
        if self.s.get("update_check") and not self.busy:
            self.check(manual=False)

    def check(self, manual=True):
        self._manual = manual
        if self.busy or not self._start(lambda job: update.latest(), self._found, self._not_found):
            self.checked.emit("busy")

    def _found(self, info):
        if not update.is_newer(info["version"], APP_VERSION):
            self.checked.emit("latest")
            return
        self.info = info
        self.path = update.downloaded(info, self.setup)
        self.state = "ready" if self.path else "available"
        self.checked.emit("available")
        self.changed.emit()
        if self.state == "available" and self.s.get("update_check") and self.s.get("update_download") \
                and not self._manual:
            self.download()

    def _not_found(self, _kind, _text):
        self.checked.emit("error")             # the bar stays quiet; the About window says it

    # -------------------------------------------------------------- download
    def download(self):
        if not self.info or self.busy:
            return
        info, setup = self.info, self.setup

        def fn(job):
            return update.download(info, setup, lambda d, t: job.progress.emit(d, t), lambda: job.stop)
        if self._start(fn, self._downloaded, self._download_failed):
            self.state, self.done, self.total = "downloading", 0, 0
            self.changed.emit()

    def cancel(self):
        if self._job is not None:
            self._job.stop = True

    def _on_progress(self, done, total):
        self.done, self.total = done, total
        self.changed.emit()

    def _downloaded(self, path):
        self.path, self.state = path, "ready"
        self.changed.emit()

    def _download_failed(self, kind, _text):
        self.state = {"verify": "mismatch", "nodigest": "nodigest", "cancel": "available"}.get(kind, "failed")
        self.changed.emit()

    # -------------------------------------------------------------- actions
    def later(self):
        self.state = "none"
        self.changed.emit()

    def open_notes(self):
        QDesktopServices.openUrl(QUrl(self.info["page"] if self.info else update.RELEASES))

    def open_folder(self):
        QDesktopServices.openUrl(QUrl.fromLocalFile(os.path.dirname(self.path or update.updates_dir())))

    def install(self, window):
        """Start the downloaded setup program and close the window (the setup also closes it if needed)."""
        if self.busy or not self.path or not self.setup:
            return
        if QProcess.startDetached(self.path, []):
            window.close()

    def shutdown(self):
        """The window closes: stop a download (its partial file is removed) and wait briefly."""
        if self._job is not None:
            self._job.stop = True
        if self._thread is not None:
            self._thread.quit()
            self._thread.wait(3000)

    def set_busy(self, busy):
        self.busy = busy
        self.changed.emit()


class UpdateBar(QFrame):
    """The bar under the tabs; hidden when there is nothing to show."""

    def __init__(self, updater, window, parent=None):
        super().__init__(parent)
        self.u = updater
        self.window_ = window
        self.setObjectName("updatebar")
        self.lay = QHBoxLayout(self)
        self.lay.setContentsMargins(16, 8, 16, 8)
        self.lay.setSpacing(8)
        self.u.changed.connect(self.render)
        self.render()

    def _clear(self):
        while self.lay.count():
            w = self.lay.takeAt(0).widget()
            if w is not None:
                w.hide()                         # at once: deleteLater alone leaves it drawn until the next loop
                w.setParent(None)
                w.deleteLater()

    def _btn(self, text, slot, primary=False, enabled=True):
        b = button(text, primary=primary)
        b.clicked.connect(slot)
        b.setEnabled(enabled)
        self.lay.addWidget(b)

    def render(self):
        self._clear()
        u = self.u
        if u.state == "none" or not u.info:
            self.hide()
            return
        v = ltr(u.info["version"])
        bg, border = {"ready": (OK_BG, OK_BORDER), "mismatch": (BAD_BG, BAD_BORDER), "nodigest": (BAD_BG, BAD_BORDER),
                      "failed": (BAD_BG, BAD_BORDER)}.get(u.state, (INFO_BG, INFO_BORDER))
        self.setStyleSheet(f"#updatebar {{ background: {bg}; border-bottom: 1px solid {border}; }}")
        if u.state == "available":
            self.lay.addWidget(label(tr("Version {v} is available").format(v=v), wrap=False))
            self.lay.addStretch(1)
            self._btn(tr("Release notes"), u.open_notes)
            self._btn(tr("Download the update"), u.download, primary=True, enabled=not u.busy)
            self._btn(tr("Later"), u.later)
        elif u.state == "downloading":
            self.lay.addWidget(label(tr("Downloading {v}…").format(v=v), wrap=False))
            bar = QProgressBar()
            bar.setTextVisible(False)
            bar.setFixedHeight(8)
            bar.setRange(0, max(1, u.total))
            bar.setValue(min(u.done, max(1, u.total)))
            self.lay.addWidget(bar, 1)
            mb = (lambda n: f"{n / 1e6:.0f}")
            self.lay.addWidget(label(ltr(f"{mb(u.done)} / {mb(u.total)} MB") if u.total else "", wrap=False))
            self._btn(tr("Cancel"), u.cancel)
        elif u.state == "ready":
            self.lay.addWidget(label(tr("{v} downloaded and its fingerprint matches").format(v=v), wrap=False))
            self.lay.addStretch(1)
            if u.setup:
                self._btn(tr("Install after the archive finishes") if u.busy else tr("Close the program and install"),
                          lambda: u.install(self.window_), primary=True, enabled=not u.busy)
            self._btn(tr("Open the folder"), u.open_folder)
        elif u.state == "mismatch":
            self.lay.addWidget(label(tr("The file's fingerprint did not match, so it was deleted"), wrap=False))
            self.lay.addStretch(1)
            self._btn(tr("Release notes"), u.open_notes)
            self._btn(tr("Close"), u.later)
        elif u.state == "nodigest":
            self.lay.addWidget(label(tr("The file could not be checked, so it was not downloaded"), wrap=False))
            self.lay.addStretch(1)
            self._btn(tr("Release notes"), u.open_notes)
            self._btn(tr("Close"), u.later)
        else:                                   # failed: the download stopped (no internet, the page moved)
            self.lay.addWidget(label(tr("The update could not be downloaded"), wrap=False))
            self.lay.addStretch(1)
            self._btn(tr("Try again"), u.download, enabled=not u.busy)
            self._btn(tr("Release notes"), u.open_notes)
            self._btn(tr("Close"), u.later)
        self.show()
