"""The main window: tabs (New archive, Search, Settings), language switch, About, one window only.

1.4.0: leaving Settings with unsaved changes asks first (tabs, language button, closing the window),
and a run that ends while another tab is open no longer pulls the window away from it."""
import os
import sys

from PySide6.QtCore import QObject, Qt, QThread, QTimer, QUrl, Signal
from PySide6.QtGui import QDesktopServices, QFont, QIcon
from PySide6.QtNetwork import QLocalServer, QLocalSocket
from PySide6.QtWidgets import (QApplication, QDialog, QFrame, QHBoxLayout, QLabel, QMainWindow, QPushButton,
                               QStackedWidget, QVBoxLayout, QWidget)

from .. import APP_ID, APP_NAME, APP_VERSION, AUTHOR, AUTHOR_AR, HOMEPAGE, LICENSE_ID, config, engine, i18n, update
from ..i18n import tr
from .pages import ResultPage, RunPage, SetupPage
from .search_page import SearchPage, add_archive
from .update_bar import UpdateBar, Updater
from .settings_page import SettingsPage
from .widgets import STYLE, ask, button, h1, hint, label, ltr, message

VERSION = "1.7.0"

try:
    from .. import _build_info
    PUBLIC_BUILD = bool(getattr(_build_info, "PUBLIC", False))
    BUILD_DATE = getattr(_build_info, "BUILD_DATE", "")
except ImportError:
    PUBLIC_BUILD = False
    BUILD_DATE = ""


def resource(*parts):
    base = getattr(sys, "_MEIPASS", None) or os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..")
    return os.path.join(base, *parts)


def open_path(path):
    QDesktopServices.openUrl(QUrl.fromLocalFile(path))


def open_message(archive_dir, page, key_id):
    """Open a page at a message. Windows drops the #part of a local file opened through its default
    program, so a tiny page that forwards to the full address is opened instead."""
    from ..search import open_target
    target = open_target(archive_dir, page, key_id)
    fwd = os.path.join(config.local_dir(), "open-message.html")
    with open(fwd, "w", encoding="utf-8") as fh:
        fh.write(f'<!doctype html><meta charset="utf-8"><meta http-equiv="refresh" content="0;url={target}">'
                 f'<a href="{target}">{target}</a>')
    open_path(fwd)


class Worker(QObject):
    event = Signal(str, dict)
    finished = Signal(object)

    def __init__(self, opts):
        super().__init__()
        from ..pipeline import Pipeline
        self.p = Pipeline(opts, lambda kind, **d: self.event.emit(kind, d))

    def run(self):
        out = self.p.run()
        self.finished.emit(out)


class AboutDialog(QDialog):
    def __init__(self, parent=None, updater=None):
        super().__init__(parent)
        self.setWindowTitle(tr("About"))
        lay = QVBoxLayout(self)
        lay.setSpacing(8)
        lay.addWidget(h1(APP_NAME))
        lay.addWidget(label(tr("Version {v}").format(v=ltr(APP_VERSION))
                            + (" · " + tr("built {d}").format(d=ltr(BUILD_DATE)) if BUILD_DATE else ""), wrap=False))
        lay.addWidget(label(tr("Engine: WhatsApp Chat Exporter {v}").format(v=ltr(engine.engine_version())), wrap=False))
        lay.addWidget(label(tr("Developed by {name}").format(name=AUTHOR_AR if i18n.is_rtl() else AUTHOR), wrap=False))
        lay.addWidget(hint(tr("Free software under the GNU General Public License, version 3 or later ({id}).")
                           .format(id=LICENSE_ID)))
        lay.addWidget(hint(tr("WhatsApp is a trademark of WhatsApp LLC. This program is not affiliated with, "
                               "sponsored or endorsed by WhatsApp or Meta.")))
        lay.addWidget(hint(tr("Works offline and never saves the key. It contacts GitHub only to check for "
                               "updates.")))
        if updater is not None:
            up = QHBoxLayout()
            check = button(tr("Check for updates"))
            status = label("", wrap=False)
            releases = QLabel(f'<a href="{update.RELEASES}">{tr("Releases page")}</a>')
            releases.setOpenExternalLinks(True)
            texts = {"latest": tr("You have the latest version."), "available": tr("A newer version is available."),
                     "error": tr("GitHub could not be reached."), "busy": tr("Not while an archive is being made.")}

            def ask_github():
                status.setText(tr("Checking…"))
                check.setEnabled(False)
                updater.check(manual=True)

            def answer(kind):
                status.setText(texts.get(kind, ""))
                check.setEnabled(True)
            check.clicked.connect(ask_github)
            updater.checked.connect(answer)
            self.finished.connect(lambda _r: updater.checked.disconnect(answer))
            up.addWidget(check)
            up.addWidget(status)
            up.addStretch(1)
            up.addWidget(releases)
            lay.addLayout(up)
        row = QHBoxLayout()
        b = button(tr("Licenses"))
        b.clicked.connect(lambda: open_path(resource("THIRD_PARTY_NOTICES.md")))
        row.addWidget(b)
        b = button(tr("Project page"))
        b.clicked.connect(lambda: QDesktopServices.openUrl(QUrl(HOMEPAGE)))
        row.addWidget(b)
        row.addStretch(1)
        b = button(tr("Close"), primary=True)
        b.clicked.connect(self.accept)
        row.addWidget(b)
        lay.addLayout(row)


class MainWindow(QMainWindow):
    def __init__(self, settings):
        super().__init__()
        self.s = settings
        self.thread = None
        self.worker = None
        self.updater = Updater(settings, self)     # lives with the window; the bar is made anew with it
        self.setWindowTitle(APP_NAME)
        self.resize(1040, 860)
        self.build()
        QTimer.singleShot(1500, self.updater.check_at_start)   # only if the user turned it on

    # ------------------------------------------------------------------ layout
    def build(self, keep_tab=0):
        app = QApplication.instance()
        app.setLayoutDirection(Qt.RightToLeft if i18n.is_rtl() else Qt.LeftToRight)
        root = QWidget()
        lay = QVBoxLayout(root)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(0)
        bar = QFrame()
        bar.setObjectName("bar")
        bl = QHBoxLayout(bar)
        bl.setContentsMargins(16, 0, 16, 0)
        bl.setSpacing(0)
        self.tabs = []
        for i, name in enumerate((tr("New archive"), tr("Search"), tr("Settings"))):
            b = QPushButton(name)
            b.setObjectName("tab")
            b.setCheckable(True)
            b.setCursor(Qt.PointingHandCursor)
            b.clicked.connect(lambda _c=False, i=i: self.show_tab(i))
            bold = QFont(b.font())
            bold.setBold(True)
            from PySide6.QtGui import QFontMetrics
            b.setMinimumWidth(QFontMetrics(bold).horizontalAdvance(name) + 36)
            bl.addWidget(b)
            self.tabs.append(b)
        bl.addStretch(1)
        other = "English" if i18n.lang() == "ar" else "عربي"
        self.lang_btn = QPushButton(other)
        self.lang_btn.setObjectName("tab")
        self.lang_btn.clicked.connect(self.switch_lang)
        about = QPushButton(tr("About"))
        about.setObjectName("tab")
        about.clicked.connect(lambda: AboutDialog(self, self.updater).exec())
        bl.addWidget(self.lang_btn)
        bl.addWidget(about)
        lay.addWidget(bar)
        lay.addWidget(UpdateBar(self.updater, self))

        self.stack = QStackedWidget()
        lay.addWidget(self.stack, 1)
        self.setup = SetupPage(self.s)
        self.run_page = RunPage()
        self.result = ResultPage()
        self.search = SearchPage(self.s)
        self.settings = SettingsPage(self.s)
        for w in (self.setup, self.run_page, self.result, self.search, self.settings):
            self.stack.addWidget(w)
        self.setup.start_requested.connect(self.start_run)
        self.setup.open_settings.connect(lambda: self.show_tab(2))
        self.run_page.stop_requested.connect(self.stop_run)
        self.result.back.connect(lambda: self.stack.setCurrentWidget(self.setup))
        self.result.search_requested.connect(lambda: self.show_tab(1))
        self.settings.saved.connect(self.setup.update_filters)
        if not PUBLIC_BUILD:
            def version_note():
                v = hint(f"{APP_NAME} {APP_VERSION} · WhatsApp Chat Exporter {engine.engine_version()}")
                v.setWordWrap(False)
                v.setLayoutDirection(Qt.LeftToRight)
                return v
            for page in (self.setup, self.run_page, self.search, self.settings):
                page.footer.addWidget(version_note())
            self.result.footer_note = version_note    # its footer is made anew for every outcome
        self.setCentralWidget(root)
        self.show_tab(keep_tab)

    def _leave_settings(self):
        """True if the window may leave the Settings tab (asks when changes are not saved)."""
        return self.stack.currentWidget() is not self.settings or self.settings.confirm_leave()

    def show_tab(self, i):
        if i != 2 and not self._leave_settings():
            i = 2
        for j, b in enumerate(self.tabs):
            b.setChecked(i == j)
        if i == 0:
            busy = self.thread is not None
            self.stack.setCurrentWidget(self.run_page if busy else
                                        (self.result if getattr(self, "_show_result", False) else self.setup))
        elif i == 1:
            self.search.reload_archives()
            self.stack.setCurrentWidget(self.search)
        else:
            self.stack.setCurrentWidget(self.settings)

    def switch_lang(self):
        if self.thread is not None or not self._leave_settings():
            return
        i18n.set_lang("en" if i18n.lang() == "ar" else "ar")
        self.s["ui_lang"] = i18n.lang()
        config.save(self.s)
        tab = next((i for i, b in enumerate(self.tabs) if b.isChecked()), 0)
        self._show_result = False
        self.build(tab)

    # ------------------------------------------------------------------ run
    def start_run(self, opts):
        self._show_result = False
        self.lang_btn.setEnabled(False)
        self.updater.set_busy(True)
        self.run_page.begin()
        self.stack.setCurrentWidget(self.run_page)
        self.thread = QThread()
        self.worker = Worker(opts)
        self.worker.moveToThread(self.thread)
        self.thread.started.connect(self.worker.run)
        self.worker.event.connect(self.run_page.on_event)
        self.worker.finished.connect(self.run_done)
        self.thread.start()

    def stop_run(self):
        if self.worker and ask(self, tr("Stop"), tr("Stop archiving? The partial output will be moved to _Failed "
                                                     "and the previous archive put back.")):
            self.run_page.stop.setEnabled(False)
            self.worker.p.stop()

    def run_done(self, out):
        self.thread.quit()
        self.thread.wait()
        log_path = self.worker.p.log_path or ""
        self.thread = self.worker = None
        self.lang_btn.setEnabled(True)
        self.updater.set_busy(False)
        self.setup.clear_key()
        self.run_page.finish(out)
        if out.ok and out.indexed is not None:
            add_archive(self.s.setdefault("archives", []), os.path.basename(out.output), out.output)
            config.save(self.s)
        self.result.show_outcome(out, log_path)
        self._show_result = True
        self.setup.update_output_info()
        if self.stack.currentWidget() is self.run_page:   # on another tab, the result waits under New archive
            self.stack.setCurrentWidget(self.result)
        QApplication.alert(self)

    def closeEvent(self, e):
        if not self._leave_settings():
            e.ignore()
            return
        if self.thread is not None:
            if not ask(self, tr("Stop"), tr("Archiving is running. Stop it and close? The partial output will be "
                                            "moved to _Failed and the previous archive put back.")):
                e.ignore()
                return
            self.worker.p.stop()
            self.thread.quit()
            self.thread.wait(120000)
        self.updater.shutdown()
        e.accept()


# ---------------------------------------------------------------------- one window only
def _server_name():
    user = os.environ.get("USERNAME") or os.environ.get("USER") or "user"
    return f"{APP_ID}-{user}"


def already_running():
    """If another window is open, ask it to come to the front and return True."""
    sock = QLocalSocket()
    sock.connectToServer(_server_name())
    if not sock.waitForConnected(500):
        return False
    if os.name == "nt":
        try:
            import ctypes
            ctypes.windll.user32.AllowSetForegroundWindow(-1)
        except Exception:
            pass
    sock.write(b"show")
    sock.flush()
    sock.waitForBytesWritten(1000)
    sock.disconnectFromServer()
    return True


def listen(current):
    """current(): the window to bring to the front (the terms window first, then the main window)."""
    QLocalServer.removeServer(_server_name())
    server = QLocalServer()
    server.setSocketOptions(QLocalServer.UserAccessOption)

    def bring():
        c = server.nextPendingConnection()
        if c:
            c.readAll()
            c.disconnectFromServer()
        window = current()
        if window is None:
            return
        window.setWindowState((window.windowState() & ~Qt.WindowMinimized) | Qt.WindowActive)
        window.show()
        window.raise_()
        window.activateWindow()
    server.newConnection.connect(bring)
    server.listen(_server_name())
    return server


# No explicit AppUserModelID: Windows then joins the window to its exe by path, so the taskbar shows the
# exe's icon and pinning works the same in the installed and the zip copy (an explicit ID needs every
# shortcut to carry it, and the zip copy has none). The program has one window, and the engine process
# has none, so an explicit ID would add nothing.


def app_icon():
    """The program's icon: build/awan.ico (every size, 16 to 256), else the icon inside the exe."""
    path = resource("build", "awan.ico")
    if os.path.isfile(path):
        icon = QIcon(path)
        if not icon.isNull():
            return icon
    if getattr(sys, "frozen", False):
        from PySide6.QtCore import QFileInfo
        from PySide6.QtWidgets import QFileIconProvider
        icon = QFileIconProvider().icon(QFileInfo(sys.executable))
        if not icon.isNull():
            return icon
    return QIcon()


def error_log_path():
    return os.path.join(config.local_dir(), "Logs", "errors.log")


def install_error_handler():
    """An error in the window (after a click) was silent in the built program, which has no console:
    the button seemed to do nothing. Now it is written to errors.log and shown (1.5.0)."""
    import traceback
    from datetime import datetime
    showing = {"now": False}

    def hook(etype, value, tb):
        if issubclass(etype, KeyboardInterrupt):
            return sys.__excepthook__(etype, value, tb)
        text = "".join(traceback.format_exception(etype, value, tb))
        path = error_log_path()
        try:
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, "a", encoding="utf-8") as fh:
                fh.write(f"[{datetime.now():%Y-%m-%d %H:%M:%S}] {APP_NAME} {APP_VERSION}\n{text}\n")
        except OSError:
            pass
        if showing["now"] or QApplication.instance() is None:
            return
        showing["now"] = True
        try:
            message(QApplication.activeWindow(), "error", APP_NAME,
                    tr("Something went wrong in the window. Nothing was deleted. The details are in:")
                    + "\n" + ltr(path) + "\n\n" + f"{etype.__name__}: {value}")
        except Exception:
            pass
        finally:
            showing["now"] = False

    sys.excepthook = hook
    return hook


def apply_look(app):
    """The program's look: Windows 11's own style where Qt has it (else Fusion), Segoe UI on Windows,
    and the program's style sheet. Also used by tests/screens.py, so screenshots look like the program."""
    from PySide6.QtWidgets import QStyleFactory
    app.setStyle("windows11" if "windows11" in [k.lower() for k in QStyleFactory.keys()] else "Fusion")
    if os.name == "nt":
        app.setFont(QFont("Segoe UI", 10))
    app.setStyleSheet(STYLE)


def run():
    app = QApplication(sys.argv)
    install_error_handler()
    app.setApplicationName(APP_ID)
    if already_running():
        return 0
    settings = config.load()
    i18n.set_lang(settings.get("ui_lang") or i18n.system_lang())
    apply_look(app)
    app.setWindowIcon(app_icon())
    try:
        from PySide6.QtCore import QLibraryInfo, QLocale, QTranslator
        tr_qt = QTranslator(app)
        if i18n.lang() == "ar" and tr_qt.load(QLocale("ar"), "qtbase", "_", QLibraryInfo.path(QLibraryInfo.TranslationsPath)):
            app.installTranslator(tr_qt)
    except Exception:
        pass
    from .. import terms
    holder = {"w": None}
    server = listen(lambda: holder["w"] or getattr(terms.show, "dialog", None))
    if not terms.is_accepted() and not terms.show(i18n.lang()):
        server.close()
        return 0
    w = MainWindow(settings)
    holder["w"] = w
    w.show()
    code = app.exec()
    server.close()
    return code
