"""--selftest: checks that the built program has everything it needs. Prints English only."""
import sys

VERSION = "1.5.0"


def run():
    ok = True

    def check(name, fn):
        nonlocal ok
        try:
            detail = fn()
            print(f"OK   {name}" + (f": {detail}" if detail else ""))
        except Exception as e:
            ok = False
            print(f"FAIL {name}: {type(e).__name__}: {e}")

    from . import APP_VERSION
    print(f"Awan Chat Archiver {APP_VERSION} self-test")
    check("engine", lambda: __import__("awan_chat_archiver.engine", fromlist=["x"]).engine_version())
    check("engine package", lambda: __import__("Whatsapp_Chat_Exporter.__main__", fromlist=["x"]) and "")
    check("crypt15", lambda: __import__("Crypto.Cipher.AES", fromlist=["x"]) and __import__("javaobj") and "")
    check("media timestamps", lambda: __import__("piexif") and __import__("PIL") and "")

    def fts5():
        import sqlite3
        db = sqlite3.connect(":memory:")
        db.execute("CREATE VIRTUAL TABLE t USING fts5(x)")
        return sqlite3.sqlite_version
    check("sqlite fts5", fts5)

    def qt():
        import PySide6
        from PySide6.QtWidgets import QStyleFactory
        return f"PySide6 {PySide6.__version__}, styles {', '.join(QStyleFactory.keys())}"
    check("Qt", qt)

    def lang():
        from . import i18n
        i18n.set_lang("ar")
        t = i18n.tr("New archive")
        if t == "New archive" or not t.endswith("أرشفة جديدة"):
            raise RuntimeError("Arabic translations not found")
        return "ar"
    check("translations", lang)

    def icon():
        import os
        from PIL import Image
        base = getattr(sys, "_MEIPASS", None) or os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..")
        sizes = sorted(Image.open(os.path.join(base, "build", "awan.ico")).info["sizes"])
        if (16, 16) not in sizes or (256, 256) not in sizes:
            raise RuntimeError(f"awan.ico lacks 16 or 256: {sizes}")
        return f"awan.ico, {len(sizes)} sizes"
    check("icon", icon)

    def utf8():
        # The engine's files (JSON, debug log) and everything else are written as UTF-8 whatever the
        # Windows code page is: the program runs in Python's UTF-8 mode (set in the spec file).
        import locale
        mode, enc = sys.flags.utf8_mode, locale.getpreferredencoding(False)
        if getattr(sys, "frozen", False) and mode != 1:
            raise RuntimeError(f"UTF-8 mode is off (default encoding {enc})")
        return f"Python {sys.version.split()[0]}, UTF-8 mode {mode}, default encoding {enc}"
    check("utf-8", utf8)

    def stylesheet():
        # the pages' prebuilt stylesheet (Tailwind 4, Awan's own engine change), copied into
        # every archive by --offline Static, so nothing is downloaded and the pages need no script
        import os
        import Whatsapp_Chat_Exporter
        path = os.path.join(os.path.dirname(Whatsapp_Chat_Exporter.__file__), "static", "tailwind.css")
        size = os.path.getsize(path)
        if size < 5000:
            raise RuntimeError(f"tailwind.css is only {size} bytes")
        with open(path, encoding="utf-8") as fh:
            head = fh.read(60)
        if not head.startswith("/*! tailwindcss v4"):
            raise RuntimeError("tailwind.css is not the Tailwind 4 build the template needs")
        return f"tailwind.css, {size // 1024} KB, {head[4:22]}"
    check("pages stylesheet", stylesheet)

    def export_chats():
        # 0.1.16: the export window and the zip writer it uses (deflate for pages, stored media)
        import io
        import zipfile
        from . import export
        from .gui import export_dialog  # noqa: F401
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
            zf.writestr("a.html", "x" * 1000)
        return f"export {export.VERSION}, zip {len(buf.getvalue())} bytes"
    check("export chats", export_chats)
    print("RESULT: OK" if ok else "RESULT: FAILED")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(run())
