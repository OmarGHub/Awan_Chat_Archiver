"""Verification: every chat that the export was asked to include has a page with its own messages.

Ported from Awan-WCE-Verify.py 1.1 (tested on two real phone backups), with the run's filters:
the expected messages are selected with the engine's own filter conditions (dates, numbers, hidden
chats), so a filtered archive is checked against what it was meant to contain.

Method:
  1. One-to-one chats: pages whose file name holds the phone number, confirmed by a text unique to
     the chat (it appears nowhere else in the database) found inside those pages.
  2. Groups (file names hold no id) and anything not confirmed by name: searched by unique text
     across all pages, each page read once per pass.
The database is opened read-only.
"""
import csv
import os
import sqlite3
from collections import Counter, defaultdict
from datetime import datetime

VERSION = "2.2.0"

BAD_CHARS = set('<>&"\'*_~`@')
BAD_PARTS = ("http", "www.", ".com", "  ")
NEEDLES_PER_CHAT = 5

STATUSES = ("VERIFIED", "FOUND_BY_CONTENT", "NAME_ONLY", "UNVERIFIABLE", "MISMATCH", "MISSING", "EXCLUDED")
PROBLEMS = ("MISMATCH", "MISSING")


def _day(ts):
    return datetime.fromtimestamp(ts / 1000).strftime("%Y-%m-%d") if ts else ""


def _has_table(db, name):
    return db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name=?", (name,)).fetchone() is not None


def _filter_sql(s, include_hidden, jid_map):
    """WHERE fragments equal to the engine's for the same options."""
    from Whatsapp_Chat_Exporter.utility import get_chat_condition, get_cond_for_empty
    from .config import numbers
    parts = []
    if not include_hidden:
        parts.append(get_cond_for_empty(True, "key_remote_jid", "message.broadcast"))
    if s.get("date_filter"):
        fmt = "%Y-%m-%d %H:%M:%S"
        d1, d2 = (s.get("date_from") or "").strip(), (s.get("date_to") or "").strip()
        if d1:
            parts.append(f"AND message.timestamp >= {int(datetime.strptime(d1 + ' 00:00:00', fmt).timestamp())}000")
        if d2:
            parts.append(f"AND message.timestamp <= {int(datetime.strptime(d2 + ' 23:59:59', fmt).timestamp())}000")
    inc, exc = numbers(s.get("include_numbers", "")), numbers(s.get("exclude_numbers", ""))
    cols = ["key_remote_jid", "group_sender_jid"]
    parts.append(get_chat_condition(inc or None, True, cols, "jid_global", "android"))
    parts.append(get_chat_condition(exc or None, False, cols, "jid_global", "android"))
    return "\n".join(p for p in parts if p)


DOCUMENT = 9   # message_type of a document: its text_data is the title (file name), not shown in pages


def _has_caption_column(db):
    return _has_table(db, "message_media") and any(
        r[1] == "media_caption" for r in db.execute("PRAGMA table_info(message_media)"))


def _messages(db, where, jid_map):
    """Rows of (chat, time, sample text, type, remote, group). The sample text is what the message says
    as its page shows it: text_data, except for documents, whose text_data is their title (the page
    shows it as the file's link) and whose message is the caption in message_media.media_caption."""
    from Whatsapp_Chat_Exporter.utility import get_jid_map_join, get_jid_map_selection
    remote, group = get_jid_map_selection(jid_map)
    if _has_caption_column(db):
        shown = f"CASE WHEN message.message_type = {DOCUMENT} THEN mm.media_caption ELSE message.text_data END"
        join = "LEFT JOIN message_media mm ON mm.message_row_id = message._id"
    else:
        shown = f"CASE WHEN message.message_type = {DOCUMENT} THEN NULL ELSE message.text_data END"
        join = ""
    return db.execute(f"""
        SELECT message.chat_row_id, message.timestamp, {shown} AS shown, message.message_type,
               {remote} AS key_remote_jid, {group} AS group_sender_jid
        FROM message
            LEFT JOIN chat ON chat._id = message.chat_row_id
            INNER JOIN jid jid_global ON jid_global._id = chat.jid_row_id
            LEFT JOIN jid jid_group ON jid_group._id = message.sender_jid_row_id
            {join}
            {get_jid_map_join(jid_map)}
        WHERE 1=1 {where}
        ORDER BY message._id DESC""")


class Result:
    def __init__(self):
        self.rows = []            # dicts, numbered in the report
        self.counts = Counter()   # status -> chats
        self.messages = Counter() # status -> messages
        self.hidden_included = 0
        self.pages = 0

    @property
    def problems(self):
        return sum(self.counts[k] for k in PROBLEMS)

    @property
    def ok(self):
        return self.problems == 0


def text_messages(db_path, s, include_hidden):
    """The text messages (type 0) the archive was asked to include, with the run's filters, for the
    search index to be completed from (search.build): (chat, key_id, time in ms, from_me, text,
    group sender). Chat and sender are the ids the engine uses, the phone-number id where known."""
    from Whatsapp_Chat_Exporter.utility import get_jid_map_join, get_jid_map_selection
    db = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True)
    try:
        jid_map = _has_table(db, "jid_map")
        remote, group = get_jid_map_selection(jid_map)
        yield from db.execute(f"""
            SELECT {remote} AS key_remote_jid, message.key_id, message.timestamp, message.from_me,
                   message.text_data, {group} AS group_sender_jid
            FROM message
                LEFT JOIN chat ON chat._id = message.chat_row_id
                INNER JOIN jid jid_global ON jid_global._id = chat.jid_row_id
                LEFT JOIN jid jid_group ON jid_group._id = message.sender_jid_row_id
                {get_jid_map_join(jid_map)}
            WHERE message.message_type = 0 AND message.text_data IS NOT NULL AND message.text_data != ''
                {_filter_sql(s, include_hidden, jid_map)}""")
    finally:
        db.close()


def verify(db_path, out_dir, s, include_hidden, progress=None, cancelled=lambda: False):
    db = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True)
    try:
        return _verify(db, out_dir, s, include_hidden, progress, cancelled)
    finally:
        db.close()


def _verify(db, out_dir, s, include_hidden, progress, cancelled):
    res = Result()
    html = sorted(f for f in os.listdir(out_dir) if f.lower().endswith(".html"))
    res.pages = len(html)
    jid_map = _has_table(db, "jid_map")

    # all real messages per chat (no filters), to tell "excluded by a filter" from "never had any"
    all_stats = {cid: n for cid, n in db.execute(
        "SELECT chat_row_id, COUNT(*) FROM message WHERE message_type != 7 GROUP BY chat_row_id")}

    # text frequency over the whole database, then the expected messages with the run's filters
    # (document titles are left out: they are file names, often the same in many chats, and samples
    # come from what a message says; document captions are counted in)
    freq = Counter(t for (t,) in db.execute(
        f"SELECT text_data FROM message WHERE text_data IS NOT NULL AND message_type != {DOCUMENT}"))
    if _has_caption_column(db):
        freq.update(t for (t,) in db.execute(
            "SELECT media_caption FROM message_media WHERE media_caption IS NOT NULL AND media_caption != ''"))
    stats, needles = {}, defaultdict(list)
    for cid, ts, text, mtype, _r, _g in _messages(db, _filter_sql(s, include_hidden, jid_map), jid_map):
        if mtype == 7:
            continue
        n, f, l = stats.get(cid, (0, ts, ts))
        stats[cid] = (n + 1, min(f, ts), max(l, ts))
        if text is None or freq[text] != 1 or len(needles[cid]) >= NEEDLES_PER_CHAT:
            continue
        first = text.split("\n")[0].strip()
        if 30 <= len(first) <= 200 and not (BAD_CHARS & set(first)) \
                and not any(b in first.lower() for b in BAD_PARTS):
            needles[cid].append(first.encode("utf-8"))

    if jid_map:
        chats = db.execute("""SELECT c._id, c.hidden, j.raw_string, pn.raw_string
            FROM chat c JOIN jid j ON c.jid_row_id = j._id
            LEFT JOIN jid_map jm ON jm.lid_row_id = c.jid_row_id
            LEFT JOIN jid pn ON pn._id = jm.jid_row_id""").fetchall()
    else:
        chats = [(c, h, r, None) for c, h, r in db.execute(
            "SELECT c._id, c.hidden, j.raw_string FROM chat c JOIN jid j ON c.jid_row_id = j._id")]

    cache = {}

    def read(f):
        if f not in cache:
            with open(os.path.join(out_dir, f), "rb") as fh:
                cache[f] = fh.read()
            if len(cache) > 64:
                cache.pop(next(iter(cache)))
        return cache[f]

    pending = []
    for cid, hidden, raw, mapped in chats:
        if not raw or cid not in all_stats:
            continue
        kind = ("lid-mapped" if mapped else "lid") if raw.endswith("@lid") else raw.partition("@")[2]
        row = {"chat_id": cid, "jid": raw, "mapped": mapped or "", "type": kind, "hidden": int(bool(hidden)),
               "messages": 0, "first": "", "last": "", "status": "", "pages": 0}
        if cid not in stats:
            row.update(messages=all_stats[cid], status="EXCLUDED")
            res.rows.append(row)
            continue
        n, f_ts, l_ts = stats[cid]
        row.update(messages=n, first=_day(f_ts), last=_day(l_ts))
        if hidden:
            res.hidden_included += 1
        user = (mapped or raw).partition("@")[0]
        by_name = [f for f in html if kind != "g.us" and user and user in f]
        nd = needles.get(cid, [])
        if by_name:
            if not nd:
                row.update(status="NAME_ONLY", pages=len(by_name))
            elif any(any(x in read(f) for x in nd) for f in by_name):
                row.update(status="VERIFIED", pages=len(by_name))
            else:
                pending.append((row, nd, "MISMATCH"))
                continue
            res.rows.append(row)
        elif nd:
            pending.append((row, nd, None))
        else:
            row["status"] = "UNVERIFIABLE"
            res.rows.append(row)

    hits = [set() for _ in pending]
    total_steps = len(html) * 2 or 1
    step = 0
    for rnd in (1, 2):
        todo = [i for i, (_, nd, _) in enumerate(pending) if not hits[i] and (nd[:1] if rnd == 1 else nd[1:])]
        if not todo:
            step += len(html)
            continue
        for f in html:
            if cancelled():
                raise InterruptedError
            step += 1
            if progress and step % 20 == 0:
                progress(step, total_steps)
            data = read(f)
            for i in todo:
                nd = pending[i][1][:1] if rnd == 1 else pending[i][1][1:]
                if any(x in data for x in nd):
                    hits[i].add(f)
    for (row, nd, prev), h in zip(pending, hits):
        row.update(status="FOUND_BY_CONTENT" if h else (prev or "MISSING"), pages=len(h))
        res.rows.append(row)
    if progress:
        progress(total_steps, total_steps)

    order = {k: i for i, k in enumerate(STATUSES)}
    res.rows.sort(key=lambda r: (order[r["status"]], -r["messages"]))
    for r in res.rows:
        res.counts[r["status"]] += 1
        res.messages[r["status"]] += r["messages"]
    res.needles = needles
    res.html = html
    return res


def write_reports(res, report_dir, header_lines):
    """verify-chats.csv (numbered rows), verify-summary.txt and verify-details.txt."""
    os.makedirs(report_dir, exist_ok=True)
    with open(os.path.join(report_dir, "verify-chats.csv"), "w", newline="", encoding="utf-8-sig") as fh:
        w = csv.writer(fh)
        w.writerow(["No", "status", "chat_id", "jid", "mapped_jid", "type", "hidden", "messages",
                    "first_message", "last_message", "matching_pages"])
        for i, r in enumerate(res.rows, 1):
            w.writerow([i, r["status"], r["chat_id"], r["jid"], r["mapped"], r["type"], r["hidden"],
                        r["messages"], r["first"], r["last"], r["pages"]])
    lines = list(header_lines) + ["", f"{'No':<4}{'status':<18}{'chats':>8}{'messages':>12}"]
    for i, k in enumerate(STATUSES, 1):
        lines.append(f"{i:<4}{k:<18}{res.counts[k]:>8}{res.messages[k]:>12}")
    lines += ["", f"Hidden chats included: {res.hidden_included}", f"HTML pages: {res.pages}", "",
              "RESULT: OK" if res.ok else f"RESULT: FAILED - {res.problems} chat(s) with MISMATCH or MISSING"]
    with open(os.path.join(report_dir, "verify-summary.txt"), "w", encoding="utf-8") as fh:
        fh.write("\n".join(lines) + "\n")
    with open(os.path.join(report_dir, "verify-details.txt"), "w", encoding="utf-8") as fh:
        fh.write("Chats with MISMATCH or MISSING, numbered as in verify-chats.csv, with the texts searched\n\n")
        for i, r in enumerate(res.rows, 1):
            if r["status"] in PROBLEMS:
                fh.write(f"{i}. {r['jid']}  messages={r['messages']}  status={r['status']}\n")
                for t in res.needles.get(r["chat_id"], []):
                    fh.write(f"   sample: {t.decode('utf-8')}\n")
                fh.write("\n")
    return "\n".join(lines)
