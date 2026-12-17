"""Export chats: the pages, the stylesheet and only the files the pages link to; missing media counted
and listed; a zip per chat or one for all; never a half-written zip, never an overwritten file."""
import os
import sys
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "src"))

from awan_chat_archiver import export as ex, i18n  # noqa: E402
from datetime import datetime  # noqa: E402

NOW = datetime(2026, 12, 11, 9, 30)


def msg(key, side, body, sender="", time="10:00"):
    return (f'<div class="flex justify-{side} items-center group" id="{key}"><div class="bg-white">'
            f'<p class="text-[#111b21] text-sm">{body}</p>'
            f'<div class="flex items-baseline text-[10px] text-[#667781] mt-1 gap-2">'
            f'<span class="flex-shrink-0">\n{sender}\n</span>\n<span class="flex-grow min-w-[4px]"></span>\n'
            f'<span class="flex-shrink-0">{time}</span></div></div></div>\n')


def missing(name=""):
    return ('<div class="flex justify-center mb-2"><div class="bg-[#FFF3C5] rounded-lg px-3 py-2 text-sm '
            'text-[#856404] flex items-center">\n The media is missing' + (f": {name}" if name else "") + "\n</div></div>")


def day(d):
    return (f'<div class="flex justify-center date-separator">\n<div class="bg-[#e1f2fb] rounded-lg">\n{d}\n'
            f'</div>\n</div>\n')


def page(title, body, nxt=None):
    return (f'<html><head><meta charset="UTF-8"><title>Whatsapp - {title}</title>'
            f'<link rel="stylesheet" href="Static/tailwind.css"></head><body>'
            f'<a href="https://example.com/x">x</a><svg><use href="#info-icon"></use></svg>'
            + (f'<a href="./{nxt}">next</a>' if nxt else "") + body + "</body></html>")


def put(root, rel, data=b"x"):
    p = os.path.join(root, *rel.split("/"))
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "wb" if isinstance(data, bytes) else "w", **({} if isinstance(data, bytes) else {"encoding": "utf-8"})) as fh:
        fh.write(data)


def archive(tmp_path):
    a = str(tmp_path / "Archives" / "Output")
    put(a, "Awan/archive.json", "{}")
    put(a, "Static/tailwind.css", b"css" * 100)
    put(a, "WhatsApp/Media/WhatsApp Images/a & b.jpg", b"A" * 1000)
    put(a, "WhatsApp/Media/WhatsApp Images/shared.jpg", b"S" * 500)
    put(a, "WhatsApp/Media/WhatsApp Documents/عقد.pdf", b"P" * 300)
    put(a, "WhatsApp/Media/WhatsApp Images/other.jpg", b"O" * 700)
    put(tmp_path / "Archives", "secret.txt", b"not to be taken")
    # a group split over two pages: a missing photo and a missing document, a broken link, an escaped
    # name, an encoded name, a link outside the archive
    p1 = (day("2024-05-01") + msg("K1", "start", '<img src="WhatsApp/Media/WhatsApp Images/a &amp; b.jpg">', "Sara", "09:15")
          + msg("K2", "start", missing(), "Ali", "09:20")
          + day("2024-05-02") + msg("K3", "end", '<a href="WhatsApp/Media/WhatsApp%20Images/shared.jpg">s</a>', "", "11:00"))
    p2 = (msg("K4", "start", missing("Contract 2024.pdf"), "Sara", "12:05")
          + msg("K5", "start", '<a href="./WhatsApp/Media/WhatsApp Documents/عقد.pdf">عقد</a>', "Ali")
          + msg("K6", "end", '<img src="WhatsApp/Media/WhatsApp Images/gone.jpg">')
          + msg("K7", "end", '<a href="../secret.txt">s</a><a href="/etc/passwd">p</a>'))
    put(a, "120363-Family-1.html", page("Family &amp; friends", p1, "120363-Family-2.html"))
    put(a, "120363-Family-2.html", page("Family &amp; friends", p2))
    put(a, "1555-Sara.html", page("Sara", msg("S1", "start", '<img src="WhatsApp/Media/WhatsApp Images/shared.jpg">')))
    put(a, "1556-Room-2.html", page("Room: 2", msg("R1", "start", '<img src="WhatsApp/Media/WhatsApp Images/other.jpg">')))
    put(a, "notes.html", "<html><body>not a chat page</body></html>")
    return a


def test_chats_and_their_files(tmp_path):
    a = archive(tmp_path)
    chats = {c.name: c for c in ex.list_chats(a)}
    assert sorted(chats) == ["Family & friends", "Room: 2", "Sara"]
    fam = chats["Family & friends"]
    assert fam.pages == ["120363-Family-1.html", "120363-Family-2.html"]
    assert chats["Room: 2"].pages == ["1556-Room-2.html"]           # -2 without a -1: a chat of its own
    ex.scan(a, fam)
    assert fam.messages == 7 and fam.missing == 2
    assert sorted(fam.files) == ["Static/tailwind.css", "WhatsApp/Media/WhatsApp Documents/عقد.pdf",
                                 "WhatsApp/Media/WhatsApp Images/a & b.jpg", "WhatsApp/Media/WhatsApp Images/shared.jpg"]
    assert fam.broken == ["WhatsApp/Media/WhatsApp Images/gone.jpg"]   # nothing outside the archive
    assert ex.missing_items(a, fam) == [("2024-05-01", "09:20", "Ali", ""),
                                        ("2024-05-02", "12:05", "Sara", "Contract 2024.pdf")]
    assert ex.chat_of_page(ex.list_chats(a), "120363-Family-2.html").name == "Family & friends"


def test_one_zip_per_chat(tmp_path):
    a = archive(tmp_path)
    out = str(tmp_path / "Exports")
    chats = ex.list_chats(a)
    res = ex.export(a, "Output", chats, out, now=NOW)
    assert [r.status for r in res] == ["done"] * 3
    names = sorted(os.listdir(out))
    assert names == ["Family & friends_2026-12-11.zip", "Room 2_2026-12-11.zip", "Sara_2026-12-11.zip"]
    z = zipfile.ZipFile(os.path.join(out, "Family & friends_2026-12-11.zip"))
    top = "Family & friends_2026-12-11/"
    assert sorted(n[len(top):] for n in z.namelist()) == sorted([
        "120363-Family-1.html", "120363-Family-2.html", "Static/tailwind.css",
        "WhatsApp/Media/WhatsApp Documents/عقد.pdf", "WhatsApp/Media/WhatsApp Images/a & b.jpg",
        "WhatsApp/Media/WhatsApp Images/shared.jpg", "Missing media.txt"])
    assert z.read(top + "WhatsApp/Media/WhatsApp Images/a & b.jpg") == b"A" * 1000
    assert z.getinfo(top + "WhatsApp/Media/WhatsApp Images/a & b.jpg").compress_type == zipfile.ZIP_STORED
    assert z.getinfo(top + "120363-Family-1.html").compress_type == zipfile.ZIP_DEFLATED
    report = z.read(top + "Missing media.txt").decode("utf-8")
    assert "1. 2024-05-01 09:20 · Ali" in report and "2. 2024-05-02 12:05 · Sara · Document: Contract 2024.pdf" in report
    assert "1. WhatsApp/Media/WhatsApp Images/gone.jpg" in report
    sara = zipfile.ZipFile(os.path.join(out, "Sara_2026-12-11.zip")).namelist()
    assert not any("Missing media" in n or "other.jpg" in n or "a & b" in n for n in sara)
    assert res[0].missing == 2 and res[0].broken == 1
    # the archive is untouched, and a second export does not overwrite the first
    assert os.path.isfile(os.path.join(a, "WhatsApp/Media/WhatsApp Images/shared.jpg"))
    res = ex.export(a, "Output", chats[:1], out, now=NOW)
    assert os.path.basename(res[0].path) == "Family & friends_2026-12-11_2.zip"
    assert not [n for n in os.listdir(out) if n.endswith(ex.PARTIAL)]


def test_one_zip_for_all(tmp_path):
    a = archive(tmp_path)
    out = str(tmp_path / "Exports")
    res = ex.export(a, "Output", ex.list_chats(a), out, combined=True, now=NOW)
    assert len(res) == 1 and res[0].status == "done" and res[0].missing == 2
    z = zipfile.ZipFile(res[0].path)
    names = z.namelist()
    assert os.path.basename(res[0].path) == "Awan_Chats_2026-12-11.zip"
    assert sum(n.endswith("shared.jpg") for n in names) == 1        # shared by two chats, stored once
    index = z.read("Awan_Chats_2026-12-11/index.html").decode("utf-8")
    assert 'href="120363-Family-1.html"' in index and "Family &amp; friends" in index and 'href="1555-Sara.html"' in index
    assert "== Family & friends ==" in z.read("Awan_Chats_2026-12-11/Missing media.txt").decode("utf-8")


def test_stopped_export_leaves_nothing(tmp_path):
    a = archive(tmp_path)
    out = str(tmp_path / "Exports")
    calls = []

    def cancelled():
        calls.append(1)
        return len(calls) > 3
    res = ex.export(a, "Output", ex.list_chats(a), out, cancelled=cancelled, now=NOW)
    assert [r.status for r in res] == ["stopped"] * 3
    assert os.listdir(out) == []


def test_names_valid_on_windows():
    assert ex.safe_name('* Office: A/B? *') == "Office AB"
    assert ex.safe_name("con") == "_con" and ex.safe_name("...") == "chat"
    assert ex.safe_name("‏الوسائط المفقودة") == "الوسائط المفقودة"
    assert ex.default_folder(os.path.join("D:", "Awan", "Output")).endswith(os.path.join("Awan", "Exports"))


def test_arabic_report(tmp_path):
    a = archive(tmp_path)
    i18n.set_lang("ar")
    try:
        res = ex.export(a, "Output", ex.list_chats(a)[:1], str(tmp_path / "E"), now=NOW)
        names = zipfile.ZipFile(res[0].path).namelist()
        assert any(n.endswith("/الوسائط المفقودة.txt") for n in names)
    finally:
        i18n.set_lang("en")


def test_pages_read_in_pieces(tmp_path, monkeypatch):
    """A page is read in pieces cut before a message: same counts and missing list as in one piece."""
    a = archive(tmp_path)
    whole = [ex.scan(a, c) for c in ex.list_chats(a)]
    whole_missing = ex.missing_items(a, whole[0])
    monkeypatch.setattr(ex, "PIECE", 300)
    parts = [ex.scan(a, c) for c in ex.list_chats(a)]
    assert [(c.messages, c.missing, c.files, c.broken) for c in parts] == \
           [(c.messages, c.missing, c.files, c.broken) for c in whole]
    assert ex.missing_items(a, parts[0]) == whole_missing


def test_window_thread_keeps_running_during_a_big_page(tmp_path):
    """0.1.17: counting a 60 MB page in the background held the window thread for a second or more."""
    import threading
    import time
    a = archive(tmp_path)
    block = "".join(msg(f"B{j}", "start", "text " * 150) for j in range(400))
    put(a, "999-Big.html", page("Big", block * 160))
    big = [c for c in ex.list_chats(a) if c.name == "Big"][0]
    th = threading.Thread(target=ex.scan, args=(a, big))
    gaps, last = [], time.time()
    th.start()
    while th.is_alive():
        time.sleep(0.005)
        now = time.time()
        gaps.append(now - last)
        last = now
    assert big.messages == 64000 and max(gaps) < 0.4, max(gaps)


def test_file_name_with_hash(tmp_path):
    """0.1.19: "Invoice #12.pdf" is a file's name; it was cut at the # and left out of the export."""
    a = archive(tmp_path)
    put(a, "WhatsApp/Media/WhatsApp Documents/Invoice #12.pdf", b"I" * 10)
    put(a, "1557-Shop.html", page("Shop", msg("H1", "start",
        '<a href="./WhatsApp/Media/WhatsApp Documents/Invoice #12.pdf">Invoice #12.pdf</a>')))
    shop = ex.scan(a, [c for c in ex.list_chats(a) if c.name == "Shop"][0])
    assert "WhatsApp/Media/WhatsApp Documents/Invoice #12.pdf" in shop.files and shop.broken == []


def test_not_downloaded_counts_as_missing(tmp_path):
    """Engine dev after #300 writes "The media has not been downloaded" for a row with no path."""
    a = archive(tmp_path)
    box = ('<div class="flex justify-center mb-2"><div class="bg-[#FFF3C5] rounded-lg px-3 py-2 text-sm '
           'text-[#856404] flex items-center">\n The media has not been downloaded\n</div></div>')
    put(a, "1558-Nada.html", page("Nada", day("2024-06-01") + msg("N1", "start", box, "", "08:00")))
    nada = ex.scan(a, [c for c in ex.list_chats(a) if c.name == "Nada"][0])
    assert nada.missing == 1 and ex.missing_items(a, nada) == [("2024-06-01", "08:00", "Nada", "")]


def _base_page(title, base, body):
    return (f'<html><head><meta charset="UTF-8"><title>Whatsapp - {title}</title>'
            f'<link rel="stylesheet" href="Static/tailwind.css"><base href="{base}" target="_blank"></head><body>'
            f'<a href="#K1" class="no-base">reply</a><a href="./{title}-2.html" class="no-base">next</a>'
            + body + "</body></html>")


def test_links_after_base_href(tmp_path):
    """1.4.0 (engine dev after #274): media links are relative to <base href="WhatsApp/">; the
    stylesheet before <base> stays the page's own, as a browser fetches it."""
    import pathlib
    a = archive(tmp_path)
    put(a, "WhatsApp/vCards/Laila.vcf", b"BEGIN:VCARD")
    body = (msg("V1", "start", '<img src="Media/WhatsApp Images/a &amp; b.jpg">')
            + msg("V2", "start", '<a href="./Media/WhatsApp Documents/عقد.pdf">عقد</a>')
            + msg("V3", "start", '<a href="vCards/Laila.vcf">Laila</a>')
            + msg("V4", "start", '<img src="Media/WhatsApp Images/gone.jpg">'))
    put(a, "1600-Base.html", _base_page("Base", "WhatsApp/", body))
    uri = pathlib.Path(a, "WhatsApp").as_uri() + "/"
    put(a, "1601-Uri.html", _base_page("Uri", uri, body))
    put(a, "1602-Out.html", _base_page("Out", pathlib.Path(tmp_path).as_uri() + "/", body))
    chats = {c.name: ex.scan(a, c) for c in ex.list_chats(a)}
    want = ["Static/tailwind.css", "WhatsApp/Media/WhatsApp Documents/عقد.pdf",
            "WhatsApp/Media/WhatsApp Images/a & b.jpg", "WhatsApp/vCards/Laila.vcf"]
    for name in ("Base", "Uri"):
        assert sorted(chats[name].files) == want, name
        assert chats[name].broken == ["WhatsApp/Media/WhatsApp Images/gone.jpg"], name
    # a base outside the archive: nothing of it can be exported, and it is not counted as broken
    assert sorted(chats["Out"].files) == ["Static/tailwind.css"] and chats["Out"].broken == []
