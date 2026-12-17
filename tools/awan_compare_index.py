"""Awan Compare Index 1.0.1 - compares the search indexes of two Awan Chat Archiver archives.

Shows which chats have more or fewer indexed messages in the new archive than in the old one, and
which messages those are, so a difference in the total can be explained.

Usage (PowerShell, from the folder that holds this file):

    py awan_compare_index.py <old archive folder> <new archive folder>

Reads both Awan\\search.db files read-only; changes nothing in either archive. Writes two reports,
numbered, UTF-8 for Excel, into the folder Awan_Compare next to the new archive:
  1. chats-<time>.csv     every chat whose count differs: old count, new count, difference
  2. messages-<time>.csv  every message found in one index only: chat, date, side, text (first 120 chars)
"""
import csv
import os
import sqlite3
import sys
from datetime import datetime

VERSION = "1.0.1"


def load(archive):
    path = os.path.join(archive, "Awan", "search.db")
    if not os.path.isfile(path):
        sys.exit(f"No search index in {archive} (expected {path})")
    db = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
    try:
        rows = db.execute("SELECT chat, chat_name, key_id, ts, from_me, sender, text FROM msg").fetchall()
    finally:
        db.close()
    return rows


def main():
    if len(sys.argv) != 3:
        sys.exit("Usage: py awan_compare_index.py <old archive folder> <new archive folder>")
    old_dir, new_dir = sys.argv[1], sys.argv[2]
    print(f"Awan Compare Index {VERSION}")
    print(f"Old archive: {old_dir}")
    print(f"New archive: {new_dir}")
    old, new = load(old_dir), load(new_dir)
    print(f"Indexed messages: old {len(old):,}, new {len(new):,}, difference {len(new) - len(old):+,}")

    def by_key(rows):
        return {(r[0], r[2]): r for r in rows}
    old_k, new_k = by_key(old), by_key(new)
    added = [new_k[k] for k in new_k.keys() - old_k.keys()]
    removed = [old_k[k] for k in old_k.keys() - new_k.keys()]

    names, old_n, new_n = {}, {}, {}
    for rows, counter in ((old, old_n), (new, new_n)):
        for r in rows:
            counter[r[0]] = counter.get(r[0], 0) + 1
            names[r[0]] = r[1]
    changed = sorted((c for c in set(old_n) | set(new_n) if old_n.get(c, 0) != new_n.get(c, 0)),
                     key=lambda c: -abs(new_n.get(c, 0) - old_n.get(c, 0)))

    out = os.path.join(os.path.dirname(os.path.normpath(new_dir)), "Awan_Compare")
    os.makedirs(out, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    chats_csv = os.path.join(out, f"chats-{stamp}.csv")
    msgs_csv = os.path.join(out, f"messages-{stamp}.csv")
    with open(chats_csv, "w", newline="", encoding="utf-8-sig") as fh:
        w = csv.writer(fh)
        w.writerow(["#", "Chat", "Chat ID", "Old", "New", "Difference"])
        for i, c in enumerate(changed, 1):
            w.writerow([i, names.get(c, ""), c, old_n.get(c, 0), new_n.get(c, 0), new_n.get(c, 0) - old_n.get(c, 0)])
    with open(msgs_csv, "w", newline="", encoding="utf-8-sig") as fh:
        w = csv.writer(fh)
        w.writerow(["#", "Side", "Chat", "Date", "From me", "Sender", "Message key", "Text (first 120 characters)"])
        rows = [("added in new", r) for r in added] + [("only in old", r) for r in removed]
        rows.sort(key=lambda x: (x[1][1] or "", x[1][3] or 0))
        for i, (side, r) in enumerate(rows, 1):
            when = datetime.fromtimestamp(r[3]).strftime("%Y-%m-%d %H:%M") if r[3] else ""
            text = (r[6] or "").replace("\n", " ")[:120]
            w.writerow([i, side, r[1], when, "yes" if r[4] else "no", r[5] or "", r[2], text])

    print(f"Chats with a different count: {len(changed):,}")
    print(f"Messages only in the new index: {len(added):,}; only in the old index: {len(removed):,}")
    print("Reports:")
    print(f"  1. {chats_csv}")
    print(f"  2. {msgs_csv}")


if __name__ == "__main__":
    main()
