"""Shared window parts: cards, path fields, buttons, message boxes, and the colors used everywhere."""
import os

from PySide6.QtCore import QDate, QPoint, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QFont, QIcon, QPainter, QPen, QPixmap, QTextCharFormat
from PySide6.QtWidgets import (QCalendarWidget, QFileDialog, QFrame, QHBoxLayout, QLabel, QLineEdit, QMessageBox,
                               QPushButton, QToolButton, QVBoxLayout, QWidget)

from ..i18n import tr

VERSION = "1.6.0"

ACCENT = "#005FB8"
OK_BG, OK_BORDER, OK_TEXT = "#DFF6DD", "#9FD89F", "#0B5A0B"
BAD_BG, BAD_BORDER, BAD_TEXT = "#FDE7E9", "#F1BBBC", "#A4262C"
WARN_BG, WARN_BORDER = "#FFF4CE", "#F2D36B"
INFO_BG, INFO_BORDER = "#F0F6FC", "#C7DCF0"
MUTED = "#5C5C5C"
# A selected table row: the light fill Windows 11 uses (File Explorer), with the normal dark text. The
# search results draw their message column themselves (rich text) and use the same colours, so the
# text stays readable whatever the style's own highlight colours are (1.1.0: it was white on light).
SELECTED_BG, SELECTED_TEXT = "#CCE8FF", "#1A1A1A"

STYLE = f"""
QMainWindow, QWidget#page {{ background: #F3F3F3; }}
QFrame#card {{ background: #FFFFFF; border: 1px solid #E5E5E5; border-radius: 8px; }}
QFrame#bar {{ background: #EDEDED; border-bottom: 1px solid #E0E0E0; }}
QFrame#footer {{ background: #EDEDED; border-top: 1px solid #E0E0E0; }}
QLabel#h1 {{ font-size: 16pt; font-weight: 600; }}
QLabel#h2 {{ font-size: 11pt; font-weight: 600; }}
QLabel#hint {{ color: {MUTED}; }}
QPushButton#primary {{ background: {ACCENT}; color: white; border: 0; border-radius: 4px;
                      padding: 7px 22px; font-weight: 600; }}
QPushButton#primary:disabled {{ background: #9DB8D4; }}
QPushButton#tab {{ border: 0; border-bottom: 3px solid transparent; padding: 9px 14px; background: transparent;
                  color: #4A4A4A; }}
QPushButton#tab:checked {{ border-bottom: 3px solid {ACCENT}; color: #1A1A1A; font-weight: 600; }}
QPushButton#tab:hover {{ color: #1A1A1A; }}
QTableView::item:selected {{ background: {SELECTED_BG}; color: {SELECTED_TEXT}; }}
QPlainTextEdit#log {{ background: #1E1E1E; color: #D4D4D4; border-radius: 8px; padding: 6px;
                     font-family: Consolas, "Cascadia Mono", monospace; }}
"""


WRAP_MARGIN = 6   # 1.4.0: room on both sides of wrapped text


def label(text, name=None, wrap=True, rich=False):
    lb = QLabel(text)
    if name:
        lb.setObjectName(name)
    lb.setWordWrap(wrap)
    if wrap:
        # Qt wraps Arabic lines to a width the shaped line can still pass by a few pixels, and the
        # part past the label's edge is cut ("أنت" at the end of a line in the export reminder, at
        # some window widths). The margin keeps the line inside, whatever the window's width.
        lb.setContentsMargins(WRAP_MARGIN, 0, WRAP_MARGIN, 0)
    if rich:
        lb.setTextFormat(Qt.RichText)
        lb.setOpenExternalLinks(False)
    else:
        lb.setTextFormat(Qt.PlainText)
    return lb


def h1(text):
    return label(text, "h1", wrap=False)


def hint(text):
    return label(text, "hint")


def button(text, primary=False):
    b = QPushButton(text)
    if primary:
        b.setObjectName("primary")
    b.setCursor(Qt.PointingHandCursor)
    return b


def ltr(text):
    """Wrap a path or number so it keeps left-to-right order inside right-to-left text."""
    # Left-to-right marks on both sides: leading and trailing neutrals (/ \\ _ .) stay in place.
    # (Isolates and embeddings are not applied by every Qt version; marks always are.)
    return "\u200e" + str(text) + "\u200e"


class Card(QFrame):
    def __init__(self, title=None, parent=None):
        super().__init__(parent)
        self.setObjectName("card")
        self.lay = QVBoxLayout(self)
        self.lay.setContentsMargins(18, 14, 18, 14)
        self.lay.setSpacing(10)
        if title:
            self.lay.addWidget(label(title, "h2", wrap=False))

    def add(self, w):
        if isinstance(w, QWidget):
            self.lay.addWidget(w)
        else:
            self.lay.addLayout(w)
        return w


class Note(QFrame):
    """A colored box with text: kind is "ok", "bad", "warn" or "info"."""

    COLORS = {"ok": (OK_BG, OK_BORDER), "bad": (BAD_BG, BAD_BORDER), "warn": (WARN_BG, WARN_BORDER),
              "info": (INFO_BG, INFO_BORDER), "plain": ("#FFFFFF", "#E5E5E5")}

    def __init__(self, kind="warn", text="", rich=False):
        super().__init__()
        bg, border = self.COLORS[kind]
        self.setStyleSheet(f"QFrame {{ background: {bg}; border: 1px solid {border}; border-radius: 6px; }}"
                           f"QLabel {{ border: 0; background: transparent; }}")
        lay = QVBoxLayout(self)
        lay.setContentsMargins(12, 8, 12, 8)
        self.text = label(text, rich=rich)
        lay.addWidget(self.text)

    def set_text(self, text):
        """1.5.0: the whole box is drawn again when its text changes. Drawing only the label left
        the ClearType edge of a letter from the previous text on the screen (a thin orange line
        seen by Omar after the export reminder changed from plural to singular)."""
        if text == self.text.text():
            return
        self.text.setText(text)
        self.update()


class PathField(QWidget):
    """A path box with a Browse button. mode: "dir", "file" (open) ."""

    def __init__(self, mode="dir", filters="", parent=None):
        super().__init__(parent)
        self.mode, self.filters = mode, filters
        lay = QHBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(8)
        self.edit = QLineEdit()
        self.edit.setLayoutDirection(Qt.LeftToRight)
        self.edit.setAlignment(Qt.AlignLeft | Qt.AlignVCenter)
        f = QFont("Consolas")
        f.setStyleHint(QFont.Monospace)
        self.edit.setFont(f)
        self.browse = button(tr("Browse…"))
        self.browse.clicked.connect(self.pick)
        lay.addWidget(self.edit, 1)
        lay.addWidget(self.browse)

    def path(self):
        return self.edit.text().strip().strip('"')

    def set_path(self, p):
        self.edit.setText(os.path.normpath(p) if p else "")
        self.edit.setCursorPosition(0)

    def pick(self):
        start = self.path() or os.path.expanduser("~")
        if self.mode == "dir":
            p = QFileDialog.getExistingDirectory(self, tr("Choose a folder"), start)
        else:
            p, _ = QFileDialog.getOpenFileName(self, tr("Choose a file"), start, self.filters)
        if p:
            self.set_path(p)


def calendar_icon(size=16, color=MUTED):
    """A small calendar drawn in code (no image file): the button that opens the date picker."""
    pm = QPixmap(size, size)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing)
    pen = QPen(QColor(color), max(1.0, size / 13))
    p.setPen(pen)
    s = size / 16
    p.drawRoundedRect(QRectF(2 * s, 3 * s, 12 * s, 11 * s), 1.5 * s, 1.5 * s)
    p.drawLine(QPoint(round(2 * s), round(6.5 * s)), QPoint(round(14 * s), round(6.5 * s)))
    p.drawLine(QPoint(round(5 * s), round(1.5 * s)), QPoint(round(5 * s), round(4 * s)))
    p.drawLine(QPoint(round(11 * s), round(1.5 * s)), QPoint(round(11 * s), round(4 * s)))
    p.setBrush(QColor(color))
    for x in (5, 8, 11):
        for y in (9, 11.5):
            p.drawRect(QRectF((x - 0.6) * s, (y - 0.6) * s, 1.2 * s, 1.2 * s))
    p.end()
    return QIcon(pm)


DATE_FORMAT = "yyyy-MM-dd"


def date_range_error(d1, d2):
    """The message to show for a period, or None: each date YYYY-MM-DD, and the first not after the second."""
    from datetime import datetime
    vals = []
    for d in (d1, d2):
        t = d.text().strip()
        if t:
            try:
                vals.append(datetime.strptime(t, "%Y-%m-%d"))
            except ValueError:
                return tr("Write dates as YYYY-MM-DD, for example 2024-01-31.")
    if len(vals) == 2 and vals[0] > vals[1]:
        return tr("The first date is after the second. Swap them, or pick them again.")
    return None


class DateField(QWidget):
    """A date typed as YYYY-MM-DD, or picked from a calendar (Windows 11 CalendarDatePicker). Empty
    means no limit. The calendar opens on the field's date, else on default_date (for search: the
    newest message), marked in bold; it has Today and Clear."""
    textChanged = Signal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        lay = QHBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(2)
        self.edit = QLineEdit()
        self.edit.setPlaceholderText("YYYY-MM-DD")
        self.edit.setLayoutDirection(Qt.LeftToRight)
        self.edit.setAlignment(Qt.AlignCenter)
        self.edit.textChanged.connect(self.textChanged)
        self.btn = QToolButton()
        self.btn.setIcon(calendar_icon())
        self.btn.setToolTip(tr("Choose a date"))
        self.btn.setAccessibleName(tr("Choose a date"))
        self.btn.setCursor(Qt.PointingHandCursor)
        self.btn.clicked.connect(self.open_calendar)
        lay.addWidget(self.edit, 1)
        lay.addWidget(self.btn)
        self.setFixedWidth(150)
        self.default_date = None
        self.popup = self.calendar = None
        self.after = self.before = None       # the other field of a period: this date is not before / after it

    def text(self):
        return self.edit.text()

    def setText(self, text):
        self.edit.setText(text or "")

    def set_default_date(self, text):
        d = QDate.fromString(text or "", DATE_FORMAT)
        self.default_date = d if d.isValid() else None

    def open_calendar(self):
        from ..i18n import lang
        popup = QFrame(self, Qt.Popup)
        popup.setObjectName("card")
        v = QVBoxLayout(popup)
        v.setContentsMargins(8, 8, 8, 8)
        cal = QCalendarWidget()
        cal.setVerticalHeaderFormat(QCalendarWidget.NoVerticalHeader)
        cal.setGridVisible(False)
        if lang() == "ar":
            from PySide6.QtCore import QLocale
            cal.setLocale(QLocale(QLocale.Arabic, QLocale.UnitedArabEmirates))   # Arabic names, digits 0-9
            cal.setFirstDayOfWeek(Qt.Sunday)
        plain = QTextCharFormat()                      # no red weekend: which days are the weekend differs by country
        plain.setForeground(self.palette().text())
        for day in (Qt.Saturday, Qt.Sunday):
            cal.setWeekdayTextFormat(day, plain)
        for other, limit in ((self.after, cal.setMinimumDate), (self.before, cal.setMaximumDate)):
            d = QDate.fromString(other.text().strip(), DATE_FORMAT) if other else QDate()
            if d.isValid():
                limit(d)                           # a period cannot be picked backwards
        current = QDate.fromString(self.text().strip(), DATE_FORMAT)
        if self.default_date:
            mark = QTextCharFormat()
            mark.setFontWeight(QFont.Bold)
            mark.setFontUnderline(True)
            cal.setDateTextFormat(self.default_date, mark)
        if current.isValid():
            cal.setSelectedDate(current)
        elif self.default_date:
            cal.setCurrentPage(self.default_date.year(), self.default_date.month())
        cal.clicked.connect(lambda d: self._pick(d.toString(DATE_FORMAT)))
        v.addWidget(cal)
        today, clear = button(tr("Today")), button(tr("Clear"))
        today.clicked.connect(lambda: self._pick(QDate.currentDate().toString(DATE_FORMAT)))
        clear.clicked.connect(lambda: self._pick(""))
        v.addLayout(hrow(today, "stretch", clear))
        popup.adjustSize()
        rtl = self.layoutDirection() == Qt.RightToLeft
        anchor = self.mapToGlobal(QPoint(self.width() if rtl else 0, self.height() + 2))
        popup.move(anchor.x() - (popup.width() if rtl else 0), anchor.y())
        self.popup, self.calendar = popup, cal
        popup.show()

    @staticmethod
    def period(first, second):
        """Link two fields as one period (from, to): each calendar keeps to its side of the other date."""
        first.before, second.after = second, first

    def _pick(self, text):
        self.setText(text)
        if self.popup:
            self.popup.close()
        self.popup = self.calendar = None


def message(parent, kind, title, text, buttons=QMessageBox.Ok, default=QMessageBox.Ok):
    box = QMessageBox(parent)
    box.setIcon({"info": QMessageBox.Information, "warn": QMessageBox.Warning,
                 "error": QMessageBox.Critical, "ask": QMessageBox.Question}[kind])
    box.setWindowTitle(title)
    box.setText(text)
    box.setStandardButtons(buttons)
    box.setDefaultButton(default)
    return box.exec()


def ask(parent, title, text):
    return message(parent, "ask", title, text, QMessageBox.Yes | QMessageBox.No, QMessageBox.No) == QMessageBox.Yes


def hrow(*items, spacing=8, stretch_last=False):
    lay = QHBoxLayout()
    lay.setSpacing(spacing)
    lay.setContentsMargins(0, 0, 0, 0)
    for it in items:
        if it == "stretch":
            lay.addStretch(1)
        elif isinstance(it, QWidget):
            lay.addWidget(it)
        else:
            lay.addLayout(it)
    return lay


def size_text(n):
    """A size in the unit that fits it: "1.15 GB", "33 MB", "12 KB"."""
    if n >= 1e9:
        return tr("{s} GB").format(s=ltr(f"{n / 1e9:.2f}"))
    if n >= 1e6:
        return tr("{s} MB").format(s=ltr(f"{n / 1e6:.0f}"))
    return tr("{s} KB").format(s=ltr(f"{max(1, round(n / 1e3))}"))


def files_text(n):
    """A number of files, with the counted form each language needs (Arabic: ملف واحد، ملفان،
    3 to 10 ملفات، 11 to 99 ملفاً، and a round hundred ملف)."""
    if n == 1:
        return tr("1 file")
    if n == 2:
        return tr("2 files")
    num = ltr(f"{n:,}")
    if 3 <= n % 100 <= 10:
        text = tr("{n} files (3 to 10)")
    elif n % 100 in (0, 1, 2):
        text = tr("{n} files (hundreds)")
    else:
        text = tr("{n} files")
    if text in ("{n} files (3 to 10)", "{n} files (hundreds)"):   # one plural form (English): the plain one
        text = tr("{n} files")
    return text.format(n=num)
