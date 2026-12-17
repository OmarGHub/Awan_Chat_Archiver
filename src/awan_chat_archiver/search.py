"""Search index of one archive (Awan/search.db) and searching across several archives.

The index is built after verification passed, from the engine's per-chat JSON output (names already
resolved, captions included) and the archive's HTML pages (to know which page holds each message:
every message in the pages carries id="<key_id>"). Opening a result opens that page at the message.

Then it is completed from the database: every text message the archive was asked to include, whose
page is in the archive, and which the JSON did not bring, is added with what the database holds (chat
name from its page's title; a group sender by number). So a search covers all that the pages show,
even when the engine's JSON falls short: the engine before 0.14.0 wrote chats of the same name to one
JSON file, each overwriting the last, and whole chats were left out of the search.
"""
import json
import os
import re
import sqlite3
from datetime import datetime

from . import APP_VERSION
from .arabic import index_text, normalize, normalize_map, variants

VERSION = "1.3.0"
DOCUMENT = 9  # message_type of a document

INDEX_NAME = "search.db"
_LINK = re.compile(r"</?a(\s[^>]*)?>", re.I)
_ID = re.compile(rb'\bid="([^"<>]{6,})"')


def _plain(text):
    """Message text as typed: the engine's <br> and link tags removed, nothing else touched."""
    text = re.sub(r"<br\s*/?>", "\n", text or "", flags=re.I)
    return _LINK.sub("", text).strip()


def _message_text(m):
    """The searchable text of one message from the engine's JSON: what its page shows. For a
    document, its name (file_name, engine change 6, pull request #296) is searchable too, even when the file is missing."""
    name = m.get("file_name") if m.get("message_type") == DOCUMENT else None
    name = name if isinstance(name, str) else ""
    if m.get("meta") and not (name and m.get("mime") == "media"):
        return ""
    text = m.get("caption") if m.get("media") else m.get("data")
    text = _plain(text if isinstance(text, str) else "")
    return "\n".join(t for t in (name.strip(), text) if t)


def _page_title(path):
    """Chat name in a page's <title> ("Whatsapp - <name>"), None if it has none."""
    import html
    with open(path, "rb") as fh:
        m = re.search(rb"<title>\s*Whatsapp - (.*?)\s*</title>", fh.read(8192), re.S)
    return html.unescape(m.group(1).decode("utf-8", "replace")) if m else None


def build(archive_dir, json_dir, archive_name, progress=None, cancelled=lambda: False, db_texts=None):
    """Create <archive>/Awan/search.db. db_texts: rows of verify.text_messages, to complete the index
    with. Returns (indexed messages, of them added from the database)."""
    awan = os.path.join(archive_dir, "Awan")
    tmp = os.path.join(awan, INDEX_NAME + ".building")
    if os.path.exists(tmp):
        os.remove(tmp)

    pages = sorted(f for f in os.listdir(archive_dir) if f.lower().endswith(".html"))
    page_of = {}
    for i, f in enumerate(pages, 1):
        if cancelled():
            raise InterruptedError
        with open(os.path.join(archive_dir, f), "rb") as fh:
            for m in _ID.finditer(fh.read()):
                page_of.setdefault(m.group(1).decode("utf-8", "replace"), f)
        if progress and i % 20 == 0:
            progress(i, len(pages) * 2)

    db = sqlite3.connect(tmp)
    db.executescript("""
        PRAGMA journal_mode=OFF; PRAGMA synchronous=OFF;
        CREATE TABLE meta(k TEXT PRIMARY KEY, v TEXT);
        CREATE TABLE msg(id INTEGER PRIMARY KEY, chat TEXT, chat_name TEXT, page TEXT, key_id TEXT,
                         ts REAL, from_me INTEGER, sender TEXT, text TEXT);
        CREATE VIRTUAL TABLE fts USING fts5(norm, content='', tokenize='unicode61 remove_diacritics 2');
    """)
    files = sorted(f for f in os.listdir(json_dir) if f.lower().endswith(".json")) if os.path.isdir(json_dir) else []
    n = 0
    keys, names = set(), {}
    for i, f in enumerate(files, 1):
        if cancelled():
            db.close()
            raise InterruptedError
        with open(os.path.join(json_dir, f), encoding="utf-8") as fh:
            data = json.load(fh)
        rows = []
        for jid, chat in data.items():
            names.setdefault(jid, chat.get("name"))
            msgs = chat.get("messages") or {}
            if not msgs:
                continue
            name = chat.get("name") or jid.partition("@")[0]
            for m in msgs.values():
                key = m.get("key_id") or ""
                keys.add(key)                          # in the JSON: never taken again from the database
                text = _message_text(m)
                if not text:
                    continue
                sender = "" if m.get("from_me") else (m.get("sender") or name)
                rows.append((jid, name, page_of.get(key, ""), key, m.get("timestamp") or 0,
                             1 if m.get("from_me") else 0, sender, text))
        for r in rows:
            cur = db.execute("INSERT INTO msg(chat, chat_name, page, key_id, ts, from_me, sender, text) "
                             "VALUES (?,?,?,?,?,?,?,?)", r)
            db.execute("INSERT INTO fts(rowid, norm) VALUES (?, ?)", (cur.lastrowid, index_text(r[7])))
        n += len(rows)
        if progress:
            progress(len(pages) + i * len(pages) // max(1, len(files)), len(pages) * 2)

    added = 0
    titles = {}
    for j, (jid, key, ts, from_me, text, group) in enumerate(db_texts or ()):
        if j % 2000 == 0 and cancelled():
            db.close()
            raise InterruptedError
        page = page_of.get(key or "")
        text = (text or "").strip()
        if not page or key in keys or not text:
            continue                                   # not in the archive's pages, already indexed, or blank
        keys.add(key)
        if page not in titles:
            titles[page] = _page_title(os.path.join(archive_dir, page))
        name = names.get(jid) or titles[page] or (jid or "").partition("@")[0]
        sender = "" if from_me else ((group or "").partition("@")[0] or name)
        cur = db.execute("INSERT INTO msg(chat, chat_name, page, key_id, ts, from_me, sender, text) "
                         "VALUES (?,?,?,?,?,?,?,?)", (jid, name, page, key, (ts or 0) / 1000, 1 if from_me else 0,
                                                     sender, text))
        db.execute("INSERT INTO fts(rowid, norm) VALUES (?, ?)", (cur.lastrowid, index_text(text)))
        added += 1
    n += added
    db.executemany("INSERT INTO meta VALUES (?, ?)", [
        ("name", archive_name), ("built", datetime.now().isoformat(timespec="seconds")),
        ("app_version", APP_VERSION), ("messages", str(n)), ("added_from_database", str(added))])
    db.execute("CREATE INDEX msg_chat ON msg(chat_name)")
    db.commit()
    db.close()
    final = os.path.join(awan, INDEX_NAME)
    os.replace(tmp, final)
    return n, added


def _fts_query(q):
    terms = [t for t in re.split(r"\s+", normalize(q).strip()) if t]
    parts = []
    for t in terms:
        t = t.strip(".,!?؟،؛:()[]{}\"'«»*")
        if not t:
            continue
        alts = {v.replace('"', '""') for v in variants(t)}
        parts.append("(" + " OR ".join(f'"{a}"*' for a in sorted(alts)) + ")")
    return " AND ".join(parts), terms


def search(archives, query, chat=None, sender=None, date_from=None, date_to=None, limit=500):
    """archives: [(name, archive_dir)]. Returns (rows, total) newest first; each row is a dict."""
    fq, terms = _fts_query(query)
    if not fq:
        return [], 0
    out, total = [], 0
    for name, path in archives:
        idx = os.path.join(path, "Awan", INDEX_NAME)
        if not os.path.isfile(idx):
            continue
        db = sqlite3.connect(f"file:{idx}?mode=ro", uri=True)
        try:
            where, args = ["fts MATCH ?"], [fq]
            if chat:
                where.append("m.chat_name = ?"); args.append(chat)
            if sender:
                where.append("m.sender = ?"); args.append(sender)
            if date_from:
                where.append("m.ts >= ?"); args.append(datetime.strptime(date_from, "%Y-%m-%d").timestamp())
            if date_to:
                where.append("m.ts < ?"); args.append(datetime.strptime(date_to, "%Y-%m-%d").timestamp() + 86400)
            sql = (f"SELECT m.chat, m.chat_name, m.page, m.key_id, m.ts, m.from_me, m.sender, m.text "
                   f"FROM fts JOIN msg m ON m.id = fts.rowid WHERE {' AND '.join(where)}")
            total += db.execute(f"SELECT COUNT(*) FROM ({sql})", args).fetchone()[0]
            for r in db.execute(sql + " ORDER BY m.ts DESC LIMIT ?", args + [limit]):
                out.append({"archive": name, "archive_dir": path, "chat": r[0], "chat_name": r[1], "page": r[2],
                            "key_id": r[3], "ts": r[4], "from_me": bool(r[5]), "sender": r[6], "text": r[7]})
        except sqlite3.OperationalError:
            continue
        finally:
            db.close()
    out.sort(key=lambda r: r["ts"], reverse=True)
    return out[:limit], total


def facets(archives):
    """Chat names and senders available for the filters."""
    chats, senders = set(), set()
    for _name, path in archives:
        idx = os.path.join(path, "Awan", INDEX_NAME)
        if not os.path.isfile(idx):
            continue
        db = sqlite3.connect(f"file:{idx}?mode=ro", uri=True)
        try:
            chats.update(r[0] for r in db.execute("SELECT DISTINCT chat_name FROM msg"))
            senders.update(r[0] for r in db.execute("SELECT DISTINCT sender FROM msg WHERE sender != ''"))
        finally:
            db.close()
    return sorted(chats), sorted(senders)


def last_date(archives):
    """Date (YYYY-MM-DD, local time) of the newest indexed message in these archives, or None. The date
    picker opens on its month when its field is empty (1.2.0)."""
    newest = None
    for _name, path in archives:
        idx = os.path.join(path, "Awan", INDEX_NAME)
        if not os.path.isfile(idx):
            continue
        db = sqlite3.connect(f"file:{idx}?mode=ro", uri=True)
        try:
            ts = db.execute("SELECT MAX(ts) FROM msg").fetchone()[0]
        finally:
            db.close()
        if ts and (newest is None or ts > newest):
            newest = ts
    return datetime.fromtimestamp(newest).strftime("%Y-%m-%d") if newest else None


def highlight_spans(text, query):
    """(start, end) spans in the original text that match the query terms (after normalization)."""
    norm, pos = normalize_map(text)
    spans = []
    for t in {t for t in normalize(query).split() if t}:
        for v in variants(t):
            start = 0
            while (i := norm.find(v, start)) >= 0:
                spans.append((pos[i], pos[i + len(v) - 1] + 1))
                start = i + len(v)
    spans.sort()
    merged = []
    for s, e in spans:
        if merged and s <= merged[-1][1]:
            merged[-1] = (merged[-1][0], max(e, merged[-1][1]))
        else:
            merged.append((s, e))
    return merged


def open_target(archive_dir, page, key_id):
    """file:// URL of the page at the message."""
    from urllib.parse import quote
    p = os.path.abspath(os.path.join(archive_dir, page)).replace("\\", "/")
    if not p.startswith("/"):
        p = "/" + p
    return "file://" + quote(p) + ("#" + quote(key_id) if key_id else "")
