"""WhatsApp Chat Exporter (the engine): decryption, the export arguments, and the export process.

Decryption runs inside this app, so the key never leaves this process: the engine only reads the
already decrypted databases. The export itself runs in a child process (this program started again
with --engine), whose output goes to a log file that the window follows for progress.
"""
import json
import os
import re
import subprocess
import sys

VERSION = "1.1.0"

# The pages' stylesheet goes in this folder of the archive (--offline; engine change 8, Awan's own:
# a stylesheet built ahead, so nothing is downloaded when archiving or opening a page)
STYLE_FOLDER = "Static"

ENGINE_FLAG = "--engine"


def engine_version():
    try:
        import importlib.metadata
        return importlib.metadata.version("whatsapp_chat_exporter")
    except Exception:
        return "?"


class KeyError_(Exception):
    """The 64-digit key does not open this backup."""


def clean_key(text):
    """The 64-digit key as typed: spaces, dashes and new lines removed, lower case."""
    return re.sub(r"[\s\-]", "", text or "").lower()


def key_is_well_formed(text):
    k = clean_key(text)
    return len(k) == 64 and all(c in "0123456789abcdef" for c in k)


def decrypt(data, key_text, out_path, contact=False):
    """Decrypt crypt15 bytes with the 64-digit key into out_path. Raises KeyError_ on a wrong key."""
    from Whatsapp_Chat_Exporter import android_crypt
    from Whatsapp_Chat_Exporter.utility import Crypt, DbType
    key = bytes.fromhex(clean_key(key_text))
    try:
        rc = android_crypt.decrypt_backup(
            data, key, out_path, Crypt.CRYPT15, False,
            DbType.CONTACT if contact else DbType.MESSAGE)
    except Exception as e:            # DecryptionError, ValueError, zlib errors ...
        raise KeyError_(type(e).__name__) from e
    if rc != 0:
        raise KeyError_(f"code {rc}")


def build_args(s, *, has_wa, db_path, wa_path, json_dir, include_hidden, vcf, country_code):
    """Engine arguments for one run. The working folder is the archive folder, and the media folder
    is its WhatsApp subfolder, which already holds the copied backup (so the engine does not copy it)."""
    a = ["-a", "--no-banner", "-d", db_path, "-m", "WhatsApp", "-o", ".", "--offline", STYLE_FOLDER]
    if has_wa and wa_path and os.path.isfile(wa_path):
        a += ["-w", wa_path]
    if vcf:
        a += ["--enrich-from-vcards", vcf]
        if country_code:
            a += ["--default-country-code", country_code]
    if include_hidden:
        a.append("--dont-filter-empty")
    if s.get("split_mode") == "auto":
        a += ["--size", "0"]
    elif s.get("split_mode") == "size":
        a += ["--size", f"{max(1, int(s.get('split_mb') or 10))}MB"]
    if s.get("out_txt"):
        a += ["--txt", "Text"]
    a += ["-j", json_dir, "--per-chat", "--avoid-encoding-json"]
    if s.get("hide_avatars"):
        a.append("--no-avatar")
    if (s.get("headline") or "").strip():
        a += ["--headline", s["headline"].strip()]
    if s.get("separate_media"):
        a.append("--create-separated-media")
    if s.get("embed_exif"):
        a.append("--embed-exif")
    if s.get("rename_media"):
        a.append("--rename-media")
    tz = str(s.get("tz_mode", "system"))
    if tz != "system":
        a += ["--time-offset", tz]
    if s.get("date_filter"):
        d1, d2 = (s.get("date_from") or "").strip(), (s.get("date_to") or "").strip()
        fmt = ["--date-format", "%Y-%m-%d %H:%M:%S"]
        if d1 and d2:
            a += ["--date", f"{d1} 00:00:00 - {d2} 23:59:59"] + fmt
        elif d1:
            a += ["--date", f"> {d1} 00:00:00"] + fmt
        elif d2:
            a += ["--date", f"< {d2} 23:59:59"] + fmt
    from .config import numbers
    inc, exc = numbers(s.get("include_numbers", "")), numbers(s.get("exclude_numbers", ""))
    if inc:
        a += ["--include", *inc]
    if exc:
        a += ["--exclude", *exc]
    if s.get("fix_dot_files"):
        a.append("--fix-dot-files")
    if s.get("debug_log"):
        a.append("--debug")
    return a


def child_command():
    if getattr(sys, "frozen", False):
        return [sys.executable, ENGINE_FLAG]
    return [sys.executable, "-m", "awan_chat_archiver", ENGINE_FLAG]


def start(cwd, args, log_path):
    """Start the engine in a child process. Its arguments go in a small JSON file next to the log
    (no secret in it: decryption is already done), and its output goes to log_path."""
    cfg_path = log_path + ".args.json"
    with open(cfg_path, "w", encoding="utf-8") as fh:
        json.dump({"cwd": cwd, "args": args, "log": log_path}, fh, ensure_ascii=False, indent=1)
    env = dict(os.environ, PYTHONUTF8="1", PYTHONIOENCODING="utf-8")
    if not getattr(sys, "frozen", False):
        src = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        env["PYTHONPATH"] = src + os.pathsep + env.get("PYTHONPATH", "")
    flags = 0x08000000 if os.name == "nt" else 0          # CREATE_NO_WINDOW
    return subprocess.Popen(child_command() + [cfg_path], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                            stderr=subprocess.DEVNULL, cwd=cwd, env=env, creationflags=flags)


def child_main():
    """Entry point of the child process (this program run with --engine)."""
    with open(sys.argv[2], encoding="utf-8") as fh:
        cfg = json.load(fh)
    log = open(cfg["log"], "a", encoding="utf-8", buffering=1, errors="replace")
    sys.stdout = sys.stderr = log
    os.chdir(cfg["cwd"])
    code = 0
    try:
        from Whatsapp_Chat_Exporter import __main__ as E
        sys.argv = ["wtsexporter"] + cfg["args"]
        E.main()
    except SystemExit as e:
        code = e.code if isinstance(e.code, int) else (0 if e.code is None else 1)
    except BaseException:
        import traceback
        traceback.print_exc(file=log)
        code = 70
    log.write(f"\n[AWAN] engine exit code {code}\n")
    log.flush()
    os._exit(code)


_PROG = re.compile(r"^([A-Za-z][A-Za-z ]+?):\s+\d+%\|.*?\|\s*(\d+)/(\d+)")


class LogFollower:
    """Reads new text from the engine log and reports progress lines."""

    def __init__(self, path):
        self.path, self.pos, self.buf = path, 0, ""

    def read(self):
        """Return (progress, lines): progress is (label, done, total) or None; lines are new
        complete log lines (progress bar redraws excluded)."""
        try:
            with open(self.path, encoding="utf-8", errors="replace") as fh:
                fh.seek(self.pos)
                chunk = fh.read()
                self.pos = fh.tell()
        except OSError:
            return None, []
        self.buf += chunk
        parts = re.split(r"[\r\n]", self.buf)
        self.buf = parts.pop()
        progress, lines = None, []
        for p in parts:
            p = p.strip()
            if not p:
                continue
            m = _PROG.match(p)
            if m:
                progress = (m.group(1).strip(), int(m.group(2)), int(m.group(3)))
            elif "%|" not in p:
                lines.append(p)
        if self.buf:
            m = _PROG.match(self.buf.strip())
            if m:
                progress = (m.group(1).strip(), int(m.group(2)), int(m.group(3)))
        return progress, lines
