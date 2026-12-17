"""Orphaned media: files in the media folder that no message in the database points to.

Some are left over from deleted messages, some from chats that were deleted. The report lists them
(numbered) so the user can look at them; nothing is moved or deleted.
"""
import csv
import os
import sqlite3
from datetime import datetime

VERSION = "1.0.0"

SKIP_DIRS = {"whatsapp profile photos", "wallpaper", "separated", "thumbnails"}


def find(db_path, wa_dir):
    db = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True)
    try:
        refs = {p.replace("\\", "/").lower().lstrip("/")
                for (p,) in db.execute("SELECT file_path FROM message_media WHERE file_path IS NOT NULL")}
    finally:
        db.close()
    media = os.path.join(wa_dir, "Media")
    out = []
    for dirpath, dirnames, filenames in os.walk(media):
        dirnames[:] = [d for d in dirnames if not d.startswith(".") and d.lower() not in SKIP_DIRS]
        for f in filenames:
            if f.startswith(".") or f.lower() == ".nomedia":
                continue
            full = os.path.join(dirpath, f)
            rel = os.path.relpath(full, wa_dir).replace(os.sep, "/")
            if rel.lower() not in refs:
                st = os.stat(full)
                out.append((rel, st.st_size, datetime.fromtimestamp(st.st_mtime).strftime("%Y-%m-%d %H:%M")))
    out.sort()
    return out


def write_report(items, report_dir):
    os.makedirs(report_dir, exist_ok=True)
    path = os.path.join(report_dir, "orphaned-media.csv")
    with open(path, "w", newline="", encoding="utf-8-sig") as fh:
        w = csv.writer(fh)
        w.writerow(["No", "file (inside the WhatsApp folder)", "bytes", "modified"])
        for i, (rel, size, mod) in enumerate(items, 1):
            w.writerow([i, rel, size, mod])
    return path
