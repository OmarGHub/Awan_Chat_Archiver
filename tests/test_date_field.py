"""The date fields (search period, archive date range): typed, or picked from a calendar (0.1.14)."""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "src"))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")


def _field():
    from PySide6.QtWidgets import QApplication
    QApplication.instance() or QApplication([])
    from awan_chat_archiver.gui.widgets import DateField
    f = DateField()
    f.show()
    return f


def test_pick_a_day():
    from PySide6.QtCore import QDate
    f = _field()
    f.open_calendar()
    assert f.popup.isVisible()
    f.calendar.clicked.emit(QDate(2023, 11, 5))
    assert f.text() == "2023-11-05" and f.popup is None


def test_opens_on_the_typed_date_else_on_the_newest_message():
    f = _field()
    f.set_default_date("2023-11-14")
    f.open_calendar()
    assert (f.calendar.yearShown(), f.calendar.monthShown()) == (2023, 11)
    f._pick("")
    f.setText("2021-02-03")
    f.open_calendar()
    assert (f.calendar.yearShown(), f.calendar.monthShown()) == (2021, 2)
    assert f.calendar.selectedDate().toString("yyyy-MM-dd") == "2021-02-03"


def test_today_and_clear():
    from PySide6.QtCore import QDate
    from PySide6.QtWidgets import QPushButton
    from awan_chat_archiver.i18n import tr
    f = _field()
    f.open_calendar()
    buttons = {b.text(): b for b in f.popup.findChildren(QPushButton)}
    buttons[tr("Today")].click()
    assert f.text() == QDate.currentDate().toString("yyyy-MM-dd")
    f.open_calendar()
    {b.text(): b for b in f.popup.findChildren(QPushButton)}[tr("Clear")].click()
    assert f.text() == ""


def test_still_typed():
    f = _field()
    f.edit.setText("2024-01-31")
    assert f.text() == "2024-01-31"


def test_arabic_calendar_has_latin_digits_and_starts_on_sunday():
    from PySide6.QtCore import Qt
    from awan_chat_archiver import i18n
    old = i18n.lang()
    i18n.set_lang("ar")
    try:
        f = _field()
        f.open_calendar()
        loc = f.calendar.locale()
        assert loc.toString(15) == "15" and loc.monthName(1) == "يناير"
        assert f.calendar.firstDayOfWeek() == Qt.Sunday
        f._pick("")
    finally:
        i18n.set_lang(old)


def test_backwards_period_is_refused():
    from awan_chat_archiver.gui.widgets import DateField, date_range_error
    from awan_chat_archiver.i18n import tr
    a, b = _field(), DateField()
    a.setText("2026-09-15")
    b.setText("2026-09-13")
    assert date_range_error(a, b) == tr("The first date is after the second. Swap them, or pick them again.")
    b.setText("2026-09-15")
    assert date_range_error(a, b) is None                 # one day is a valid period
    b.setText("")
    assert date_range_error(a, b) is None
    a.setText("15/09/2026")
    assert date_range_error(a, b) == tr("Write dates as YYYY-MM-DD, for example 2024-01-31.")


def test_calendars_keep_to_their_side_of_the_period():
    from PySide6.QtCore import QDate
    from awan_chat_archiver.gui.widgets import DateField
    a, b = _field(), DateField()
    DateField.period(a, b)
    a.setText("2026-09-15")
    b.open_calendar()
    assert b.calendar.minimumDate() == QDate(2026, 9, 15)
    b._pick("2026-09-20")
    a.open_calendar()
    assert a.calendar.maximumDate() == QDate(2026, 9, 20)
    a._pick("")


def test_search_warns_instead_of_finding_nothing(tmp_path, monkeypatch):
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("APPDATA", str(tmp_path))
    _field()
    from awan_chat_archiver.gui import search_page
    shown = []
    monkeypatch.setattr(search_page, "message", lambda parent, kind, title, text, *a, **k: shown.append(text))
    monkeypatch.setattr(search_page.search, "search", lambda *a, **k: (_ for _ in ()).throw(AssertionError("searched")))
    page = search_page.SearchPage({"archives": []})
    page.q.setText("word")
    page.d1.setText("2026-09-15")
    page.d2.setText("2026-09-13")
    page.run()
    assert len(shown) == 1 and "second" in shown[0]
