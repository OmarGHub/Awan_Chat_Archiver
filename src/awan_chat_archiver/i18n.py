"""Translations.

The source language is English: every user-visible text is written in English inside tr("...").
Other languages live in locale/<lang>.po (standard gettext format) and are read at run time, so no
compile step is needed. A text without a translation falls back to English.
"""
import ast
import os
import sys

VERSION = "1.1.0"

LANGS = {"en": "English", "ar": "العربية"}
RTL = {"ar"}

_lang = "en"
_catalogs = {}


def locale_dir():
    base = getattr(sys, "_MEIPASS", None)
    if base:                                   # frozen (PyInstaller)
        return os.path.join(base, "locale")
    return os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "locale")


def _unquote(s):
    return ast.literal_eval(s) if s else ""


def parse_po(path):
    """Read a .po file into {msgid: msgstr}. Untranslated and fuzzy entries are skipped."""
    out, msgid, msgstr, cur, fuzzy = {}, None, None, None, False

    def flush():
        if msgid and msgstr and not fuzzy:
            out[msgid] = msgstr

    with open(path, encoding="utf-8") as fh:
        for raw in fh:
            line = raw.strip()
            if line.startswith("#,") and "fuzzy" in line:
                fuzzy = True
            elif line.startswith("msgid "):
                flush()
                msgid, msgstr, cur = _unquote(line[6:]), None, "id"
            elif line.startswith("msgstr "):
                msgstr, cur = _unquote(line[7:]), "str"
            elif line.startswith('"') and cur:
                if cur == "id":
                    msgid += _unquote(line)
                else:
                    msgstr += _unquote(line)
            elif not line:
                flush()
                msgid = msgstr = cur = None
                fuzzy = False
    flush()
    return out


def set_lang(lang):
    global _lang
    _lang = lang if lang in LANGS else "en"
    if _lang != "en" and _lang not in _catalogs:
        path = os.path.join(locale_dir(), f"{_lang}.po")
        _catalogs[_lang] = parse_po(path) if os.path.isfile(path) else {}
    return _lang


def lang():
    return _lang


def is_rtl():
    return _lang in RTL


def tr(text):
    if _lang == "en":
        return text
    t = _catalogs.get(_lang, {}).get(text)
    if t is None:
        return text
    # A right-to-left mark first: a translation that starts with a number or a path (filled in by
    # .format) still reads as a right-to-left paragraph.
    return "\u200f" + t if _lang in RTL else t


def translations(text):
    """The text in every language of the program (English first), for sizing a column to fit all."""
    out = [text]
    for code in sorted(n[:-3] for n in os.listdir(locale_dir()) if n.endswith(".po")) if os.path.isdir(locale_dir()) else []:
        if code not in _catalogs:
            _catalogs[code] = parse_po(os.path.join(locale_dir(), code + ".po"))
        if _catalogs[code].get(text):
            out.append(_catalogs[code][text])
    return out


def system_lang():
    """Windows display language: Arabic in any country -> ar, anything else -> en."""
    try:
        if os.name == "nt":
            import ctypes
            return "ar" if (ctypes.windll.kernel32.GetUserDefaultUILanguage() & 0x3FF) == 0x01 else "en"
        v = os.environ.get("LC_ALL") or os.environ.get("LC_MESSAGES") or os.environ.get("LANG") or ""
        return "ar" if v.lower().startswith("ar") else "en"
    except Exception:
        return "en"
