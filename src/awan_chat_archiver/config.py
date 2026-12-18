"""Settings and per-user folders.

Settings are a JSON file in %APPDATA%\\Awan\\Awan_Chat_Archiver (per Windows user), written atomically.
The encryption key is never part of the settings and is never written anywhere.
"""
import json
import os
import re
import tempfile

from . import APP_ID

VERSION = "1.2.0"

DEFAULTS = {
    "ui_lang": None,              # None: follow Windows on first start
    # setup screen (remembered paths, not filters)
    "source_kind": "file",        # "file" (zip/tar) or "folder"
    "source": "",
    "output": "",
    "vcf": "",
    "country_code": "",
    "orphan_report": True,
    "build_index": True,
    # settings tab
    "out_txt": True,
    "out_json": False,
    "split_mode": "none",         # none | auto | size
    "split_mb": 10,
    "hide_avatars": False,
    "headline": "",
    "separate_media": False,
    "embed_exif": False,
    "rename_media": False,
    "tz_mode": "system",          # "system" or an hour offset like "3" / "-5"
    "date_filter": False,
    "date_from": "",
    "date_to": "",
    "include_numbers": "",
    "exclude_numbers": "",
    "fix_dot_files": False,
    "debug_log": False,
    "update_check": False,        # off unless the user turns it on: the program contacts nothing by itself
    "update_download": False,     # only with update_check
    # known archives for search: [{"name": ..., "path": ...}]
    "archives": [],
}

# Keys of DEFAULTS that change WHAT is archived (shown as filters before every run).
FILTER_KEYS = ("date_filter", "include_numbers", "exclude_numbers")


def appdata_dir():
    base = os.environ.get("APPDATA") if os.name == "nt" else os.path.join(os.path.expanduser("~"), ".config")
    path = os.path.join(base or os.path.expanduser("~"), "Awan", APP_ID)
    os.makedirs(path, exist_ok=True)
    return path


def local_dir():
    base = os.environ.get("LOCALAPPDATA") if os.name == "nt" else os.path.join(os.path.expanduser("~"), ".cache")
    path = os.path.join(base or os.path.expanduser("~"), "Awan", APP_ID)
    os.makedirs(path, exist_ok=True)
    return path


def settings_path():
    return os.path.join(appdata_dir(), "settings.json")


def load():
    data = dict(DEFAULTS)
    try:
        with open(settings_path(), encoding="utf-8") as fh:
            saved = json.load(fh)
        for k, v in saved.items():
            if k in DEFAULTS and (DEFAULTS[k] is None or isinstance(v, type(DEFAULTS[k]))):
                data[k] = v
    except (OSError, ValueError):
        pass
    data.pop("key", None)
    return data


def write_json_atomic(path, obj):
    folder = os.path.dirname(path)
    os.makedirs(folder, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix=".tmp_", dir=folder)
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as fh:
            json.dump(obj, fh, ensure_ascii=False, indent=2)
        os.replace(tmp, path)
    except BaseException:
        try:
            os.remove(tmp)
        except OSError:
            pass
        raise


def save(data):
    clean = {k: data.get(k, v) for k, v in DEFAULTS.items()}
    write_json_atomic(settings_path(), clean)


def active_filters(s, include_hidden):
    """Filters that make the archive incomplete on purpose, as (kind, value) pairs.

    kind: "hidden" (setup screen), "dates", "include", "exclude" (settings tab).
    """
    out = []
    if not include_hidden:
        out.append(("hidden", ""))
    if s.get("date_filter") and (s.get("date_from") or s.get("date_to")):
        out.append(("dates", (s.get("date_from") or "", s.get("date_to") or "")))
    inc = numbers(s.get("include_numbers", ""))
    if inc:
        out.append(("include", inc))
    exc = numbers(s.get("exclude_numbers", ""))
    if exc:
        out.append(("exclude", exc))
    return out


def numbers(text):
    """Phone numbers typed by the user, separated by commas, semicolons or new lines.
    Spaces, + and - inside a number are ignored; only numbers of 6 digits or more count, because the
    engine matches them as part of a chat id (a short number would match many chats)."""
    out = []
    for part in re.split(r"[,;\n،؛]+", text or ""):
        digits = "".join(ch for ch in part if ch.isdigit())
        if len(digits) >= 6:
            out.append(digits)
    return out


USER_FOLDERS = ("TEMP", "LOCALAPPDATA", "APPDATA", "USERPROFILE")   # inner folders first


def hide_user_paths(text, env=None):
    """Text with the user's own folders written as %NAME% (%USERPROFILE%\\Documents\\..., %LOCALAPPDATA%\\...),
    so a path no longer shows the Windows user name. For text the user may paste in public, such as
    "Copy run details" in a bug report. Paths elsewhere (another drive, a folder outside the user's)
    stay as they are: they hold no user name by themselves."""
    env = os.environ if env is None else env
    for name in USER_FOLDERS:
        value = (env.get(name) or "").rstrip("\\/")
        if len(value) < 4:              # unset, or a bare drive: nothing of the user's in it
            continue
        for v in {value, value.replace("\\", "/")}:
            text = re.sub(re.escape(v) + r"(?=[\\/]|$|[\s\"'])", "%" + name + "%", text, flags=re.I | re.M)
    return text
