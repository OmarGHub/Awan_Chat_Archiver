"""Export chats of an archive: each chat in its own zip file, or several chats in one.

A chat page links its media through folders shared by every chat (WhatsApp/Media/...), so a page
copied alone shows no media, and copying the media folders sends every other chat's files too. An
export takes the chat's pages, the pages' stylesheet (Static/tailwind.css), and only the files those
pages link to, at the same relative paths, so the links work as they are once the zip is extracted.

The files to take are read from the pages' own links, not guessed. Media missing from the archive
itself ("The media is missing" on the page) has no link and nothing to copy; it is counted and listed
in a text file inside the zip. A link whose file is no longer in the archive folder does not stop the
export: it is counted and listed too.

Pages are read in pieces of a few megabytes cut at message boundaries (1.1.0): a regular expression
over a whole 100 MB page held Python's lock for seconds, so the window stopped responding while the
counts were made in the background. What was counted is kept per archive in the local data folder
(an archive does not change once made), so the list is complete at once the next time.

Nothing in the archive is changed. Each zip is written under a temporary name and renamed when it is
complete, so a stopped or failed export never leaves a half-written zip that looks finished, and an
existing file is never overwritten.
"""
import codecs
import hashlib
import html
import json
import os
import re
import shutil
import sqlite3
import time
import zipfile
from dataclasses import dataclass, field
from datetime import datetime
from urllib.parse import unquote, urlparse

from .i18n import is_rtl, tr

VERSION = "1.4.0"

MISSING_TEXT = "The media is missing"
# engine dev after #300 (2026-12-14): a media row with no path at all says this instead (1.3.0)
NOT_DOWNLOADED_TEXT = "The media has not been downloaded"
STYLESHEET = "Static/tailwind.css"
COMBINED_PREFIX = "Awan_Chats"
PARTIAL = ".partial"
COMPRESS = {".html", ".htm", ".css", ".txt", ".vcf", ".json", ".csv", ".log"}   # media is compressed already
CHUNK = 1 << 20
PIECE = 2 << 20
_STARTS = ('<div class="flex justify-start items-center group" id=', '<div class="flex justify-end items-center group" id=')

_TITLE = re.compile(rb"<title>\s*Whatsapp - (.*?)\s*</title>", re.S)
_LINK = re.compile(r'\b(?:href|src)\s*=\s*"([^"]*)"', re.I)
_SCHEME = re.compile(r"^[A-Za-z][A-Za-z0-9+.\-]*:")
# engine dev after #274 (2026-12-15): pages carry <base href="WhatsApp/">, media links are relative to it
_BASE = re.compile(r'<base\s+href="([^"]*)"', re.I)
_SPLIT = re.compile(r"^(.*)-(\d+)\.html$", re.I)
_MESSAGE = re.compile(r'<div class="flex justify-(start|end) items-center group" id="([^"]+)">')
_DAY = re.compile(r'date-separator">\s*<div[^>]*>\s*([^<]*?)\s*</div>')
# the yellow box the template draws for a missing file; a document keeps its name after a colon (fix 7)
_MISSING = re.compile(r'text-\[#856404\] flex items-center">\s*(?:' + re.escape(MISSING_TEXT) + "|"
                      + re.escape(NOT_DOWNLOADED_TEXT) + r')(?::\s*([^<]*?))?\s*</div>')
_FOOTER = re.compile(r'<span class="flex-shrink-0">\s*(.*?)\s*</span>\s*<span class="flex-grow min-w-\[4px\]"></span>'
                     r'\s*<span class="flex-shrink-0">(.*?)</span>', re.S)
_BAD_CHARS = re.compile(r'[\\/:*?"<>|\x00-\x1f]')
_MARKS = re.compile("[\u200e\u200f\u202a-\u202e\u2066-\u2069]")   # direction marks the translations carry
_RESERVED = {"CON", "PRN", "AUX", "NUL", *(f"COM{i}" for i in range(1, 10)), *(f"LPT{i}" for i in range(1, 10))}


@dataclass
class Chat:
    name: str
    pages: list                       # page file names, in reading order
    scanned: bool = False
    messages: int = 0
    files: dict = field(default_factory=dict)     # relative path (/) -> size, every linked file that exists
    broken: list = field(default_factory=list)    # linked relative paths whose file is gone
    missing: int = 0                  # media missing from the archive itself
    pages_size: int = 0               # bytes of the chat's pages (1.1.0: kept, not asked of the disk again)

    @property
    def size(self):
        return sum(self.files.values())


@dataclass
class Result:
    name: str
    status: str = "done"              # done, failed, stopped
    path: str = ""
    missing: int = 0
    broken: int = 0
    error: str = ""


def is_archive(path):
    return os.path.isfile(os.path.join(path, "Awan", "archive.json"))


def default_folder(archive_dir):
    """Exports go next to the archive folder, not inside it: they are not part of the archive."""
    return os.path.join(os.path.dirname(os.path.normpath(os.path.abspath(archive_dir))), "Exports")


def _title(path):
    with open(path, "rb") as fh:
        m = _TITLE.search(fh.read(8192))
    return html.unescape(m.group(1).decode("utf-8", "replace")) if m else None


def _index_names(archive_dir):
    """Page -> chat name from the search index, so most pages need not be opened for their title."""
    idx = os.path.join(archive_dir, "Awan", "search.db")
    if not os.path.isfile(idx):
        return {}
    try:
        db = sqlite3.connect(f"file:{idx}?mode=ro", uri=True)
        try:
            return dict(db.execute("SELECT page, MIN(chat_name) FROM msg WHERE page != '' GROUP BY page"))
        finally:
            db.close()
    except sqlite3.Error:
        return {}


def list_chats(archive_dir, cancelled=lambda: False):
    """The archive's chats with their pages. A chat split into several pages has <name>-1.html,
    <name>-2.html, ...; a chat on one page has <name>.html. The name comes from the search index, or
    else from the page's title."""
    known = _index_names(archive_dir)
    names = sorted(f for f in os.listdir(archive_dir) if f.lower().endswith(".html")
                   and os.path.isfile(os.path.join(archive_dir, f)))
    present = {n.lower() for n in names}
    groups = {}
    for f in names:
        m = _SPLIT.match(f)
        base = m.group(1) if m and f"{m.group(1)}-1.html".lower() in present else f[:-5]
        groups.setdefault(base, []).append(f)
    chats = []
    for base, pages in groups.items():
        if cancelled():
            raise InterruptedError
        pages.sort(key=lambda p: int(_SPLIT.match(p).group(2)) if p[:-5] != base else 0)
        title = next((known[p] for p in pages if p in known), None) or _title(os.path.join(archive_dir, pages[0]))
        if title is None:                        # not a chat page
            continue
        chats.append(Chat(title or base, pages))
    chats.sort(key=lambda c: c.name.casefold())
    return chats


def chat_of_page(chats, page):
    for c in chats:
        if page in c.pages:
            return c
    return None


def _base_prefix(archive_dir, href):
    """The folder, relative to the archive, that a page's <base href> points to ("" for the page's own
    folder), or None when it points outside the archive (its links cannot be exported)."""
    href = html.unescape(href or "").strip()
    if not href:
        return ""
    if href.lower().startswith("file:"):
        path = unquote(urlparse(href).path)
        if re.match(r"^/[A-Za-z]:", path):          # file:///E:/... on Windows
            path = path[1:]
        try:
            rel = os.path.relpath(path, archive_dir)
        except ValueError:                           # another drive
            return None
    elif _SCHEME.match(href) or href.startswith(("/", "\\")):
        return None
    else:
        rel = unquote(href)
    rel = os.path.normpath(rel).replace("\\", "/")
    if rel == ".":
        return ""
    if rel == ".." or rel.startswith("../"):
        return None
    return rel.rstrip("/") + "/"


def _resolve(archive_dir, link, prefix=""):
    """Relative path (with /) of a local link inside the archive, or None for links to elsewhere.
    prefix: the folder of the page's <base href>, for links after it (1.4.0)."""
    link = html.unescape(link).strip()
    if prefix is None or not link or link.startswith("#") or _SCHEME.match(link) or link.startswith(("/", "\\")):
        return None
    link = prefix + link.replace("\\", "/")
    root = os.path.normcase(os.path.abspath(archive_dir))
    bare = re.split(r"[?#]", link, maxsplit=1)[0]
    # the engine writes the file's name as it is, so "Invoice #12.pdf" is a name, not a fragment
    # (1.2.0: it was cut at the # and counted as a link without a file, and left out of the export)
    for cand in dict.fromkeys((link, unquote(link), bare, unquote(bare))):
        rel = os.path.normpath(cand).replace("\\", "/")
        if rel == "." or rel.startswith("../") or rel == "..":
            return None
        full = os.path.normcase(os.path.abspath(os.path.join(archive_dir, rel)))
        if not full.startswith(root + os.sep):
            return None
        if os.path.exists(os.path.join(archive_dir, rel)):
            return rel
    return os.path.normpath(bare).replace("\\", "/")


def _pieces(path, cancelled=lambda: False):
    """The page's text in pieces of about PIECE characters, each cut just before a message, so no
    message is split and no single search runs long enough to hold up the window."""
    dec = codecs.getincrementaldecoder("utf-8")("replace")
    buf = ""
    with open(path, "rb") as fh:
        while True:
            if cancelled():
                raise InterruptedError
            data = fh.read(PIECE)
            buf += dec.decode(data, final=not data)
            if not data:
                if buf:
                    yield buf
                return
            cut = max(buf.rfind(s) for s in _STARTS)
            if cut > 0:
                yield buf[:cut]
                buf = buf[cut:]
            elif len(buf) > 4 * PIECE:          # no message in 16 MB: not a page the engine wrote
                yield buf
                buf = ""
            time.sleep(0)                       # let the window run between pieces


def scan(archive_dir, chat, cancelled=lambda: False):
    """Count the chat's messages and missing media, and find the files its pages link to."""
    files, broken, messages, missing = {}, [], 0, 0
    seen = set()
    for p in chat.pages:
        prefix = ""                                  # links before <base> are the page's own (stylesheet)
        for text in _pieces(os.path.join(archive_dir, p), cancelled):
            messages += len(_MESSAGE.findall(text))
            missing += len(_MISSING.findall(text))
            parts = [(prefix, text)]
            base = _BASE.search(text) if prefix == "" else None
            if base:
                prefix = _base_prefix(archive_dir, base.group(1))
                parts = [("", text[:base.start()]), (prefix, text[base.end():])]
            for pre, part in parts:
                for link in set(_LINK.findall(part)):
                    if (pre, link) in seen:
                        continue
                    seen.add((pre, link))
                    rel = _resolve(archive_dir, link, pre)
                    if rel is None or rel.lower().endswith((".html", ".htm")) or rel in files or rel in broken:
                        continue                 # pages: the chat's own are taken anyway, others never
                    full = os.path.join(archive_dir, rel)
                    if os.path.isfile(full):
                        files[rel] = os.path.getsize(full)
                    elif rel.rstrip("/") and not os.path.isdir(full):
                        broken.append(rel)
    chat.pages_size = sum(os.path.getsize(os.path.join(archive_dir, p)) for p in chat.pages)
    chat.files, chat.broken, chat.messages, chat.missing, chat.scanned = files, broken, messages, missing, True
    return chat


def missing_items(archive_dir, chat):
    """[(date, time, sender, document name)] of the chat's missing media, as its pages show them."""
    out, day = [], ""                           # a day carries on to the next piece and page
    for p in chat.pages:
        for text in _pieces(os.path.join(archive_dir, p)):
            prev = 0
            starts = list(_MESSAGE.finditer(text))
            for i, m in enumerate(starts):
                for d in _DAY.finditer(text, prev, m.start()):   # the day separator before this message
                    day = html.unescape(d.group(1))
                prev = m.start()
                end = starts[i + 1].start() if i + 1 < len(starts) else len(text)
                block = text[m.start():end]
                _missing_in(block, m, chat, day, out)
            for d in _DAY.finditer(text, prev):                   # a separator after the last message
                day = html.unescape(d.group(1))
    return out


def _missing_in(block, m, chat, day, out):
    for miss in _MISSING.finditer(block):
        foot = _FOOTER.search(block, miss.end())
        sender = tr("Me") if m.group(1) == "end" else html.unescape(foot.group(1)) if foot else ""
        when = html.unescape(re.sub(r"<[^>]+>", "", foot.group(2))).strip() if foot else ""
        out.append((day, when, sender or chat.name, html.unescape(miss.group(1) or "")))


def _stamp(archive_dir):
    """What identifies this archive as made: its archive.json (written once, at the end of a run)."""
    p = os.path.join(archive_dir, "Awan", "archive.json")
    st = os.stat(p)
    return f"{VERSION}|{st.st_size}|{st.st_mtime_ns}"


def cache_path(archive_dir):
    from .config import local_dir
    key = hashlib.sha1(os.path.normcase(os.path.abspath(archive_dir)).encode("utf-8")).hexdigest()[:16]
    return os.path.join(local_dir(), "Cache", f"export-{key}.json")


def load_cache(archive_dir):
    """The chats as counted before, or None if never counted or the archive was made again since."""
    try:
        with open(cache_path(archive_dir), encoding="utf-8") as fh:
            data = json.load(fh)
        if data.get("stamp") != _stamp(archive_dir):
            return None
        return [Chat(**c) for c in data["chats"]]
    except (OSError, ValueError, KeyError, TypeError):
        return None


def save_cache(archive_dir, chats):
    """Keep the counts; written whole to a temporary file first. Failing to save changes nothing."""
    try:
        path = cache_path(archive_dir)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        data = {"stamp": _stamp(archive_dir), "chats": [c.__dict__ for c in chats]}
        with open(path + ".tmp", "w", encoding="utf-8") as fh:
            json.dump(data, fh, ensure_ascii=False)
        os.replace(path + ".tmp", path)
    except OSError:
        pass


def safe_name(name, fallback="chat"):
    """A file name valid on Windows: no \\ / : * ? " < > |, no trailing dot or space, no reserved name."""
    name = re.sub(r"\s+", " ", _BAD_CHARS.sub("", _MARKS.sub("", name or ""))).strip().rstrip(". ")
    name = name[:80].rstrip(". ") or fallback
    return f"_{name}" if name.split(".")[0].upper() in _RESERVED else name


def unique_path(folder, stem, ext=".zip"):
    """<stem>.zip, or <stem>_2.zip, <stem>_3.zip ... : an existing file is never overwritten."""
    path, n = os.path.join(folder, stem + ext), 2
    while os.path.exists(path) or os.path.exists(path + PARTIAL):
        path = os.path.join(folder, f"{stem}_{n}{ext}")
        n += 1
    return path


def export_size(archive_dir, chats, combined):
    """About the size of the export: the zips hold the files as they are, the pages compress."""
    files = {}
    pages = 0
    for c in chats:
        files.update(c.files)
        pages += c.pages_size
    media = sum(files.values()) if combined else sum(c.size for c in chats)
    return media + pages


def needed_bytes(archive_dir, chats, combined):
    """Room the export needs on the destination drive, with a little to spare."""
    return export_size(archive_dir, chats, combined) + 1024 * 1024 * (len(chats) + 1)


def free_bytes(folder):
    probe = os.path.abspath(folder)
    while not os.path.isdir(probe):
        parent = os.path.dirname(probe)
        if parent == probe:
            return None
        probe = parent
    return shutil.disk_usage(probe).free


def _missing_report(archive_dir, archive_name, chats, when):
    lines = [tr("Missing media"), f"{tr('Archive')}: {archive_name}", f"{tr('Exported on')}: {when}", ""]
    for c in chats:
        items = missing_items(archive_dir, c) if c.missing else []
        if not items and not c.broken:
            continue
        if len(chats) > 1:
            lines += [f"== {c.name} ==", ""]
        if items:
            lines.append(tr("Missing from the archive itself (not on the phone when it was archived): {n}").format(n=len(items)))
            for i, (day, time_, sender, doc) in enumerate(items, 1):
                parts = [f"{day} {time_}".strip(), sender] + ([f"{tr('Document')}: {doc}"] if doc else [])
                lines.append(f"{i}. " + " · ".join(p for p in parts if p))
            lines.append("")
        if c.broken:
            lines.append(tr("Linked but not found in the archive folder: {n}").format(n=len(c.broken)))
            lines += [f"{i}. {rel}" for i, rel in enumerate(c.broken, 1)]
            lines.append("")
    return "\n".join(lines).rstrip() + "\n"


def _index_page(chats, archive_name, when):
    rtl = is_rtl()
    rows = []
    for i, c in enumerate(chats, 1):
        extra = f" · {tr('{n} missing').format(n=c.missing)}" if c.missing else ""
        rows.append(f'<li><a href="{html.escape(c.pages[0], quote=True)}">{html.escape(c.name)}</a>'
                    f'<span>{c.messages:,} {html.escape(tr("messages"))}{html.escape(extra)}</span></li>')
    return (f'<!doctype html>\n<html lang="{"ar" if rtl else "en"}" dir="{"rtl" if rtl else "ltr"}"><head>'
            f'<meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">'
            f'<title>{html.escape(tr("Exported chats"))}</title><style>'
            'body{font-family:"Segoe UI",Tahoma,Arial,sans-serif;background:#efeae2;margin:0;padding:24px;color:#111b21}'
            'main{max-width:720px;margin:0 auto;background:#fff;border-radius:8px;padding:20px 24px}'
            'h1{font-size:20px;margin:0 0 4px}p{color:#667781;margin:0 0 16px;font-size:14px}'
            'ol{padding-inline-start:28px;margin:0}li{padding:8px 0;border-bottom:1px solid #eee}'
            'li a{color:#027eb5;font-weight:600;text-decoration:none}li a:hover{text-decoration:underline}'
            'li span{display:block;color:#667781;font-size:13px}</style></head><body><main>'
            f'<h1>{html.escape(tr("Exported chats"))}</h1>'
            f'<p>{html.escape(archive_name)} · {html.escape(tr("Exported on"))} {when}</p>'
            f'<ol>{"".join(rows)}</ol></main></body></html>\n')


def _add_file(zf, src, arcname, cancelled, progress):
    info = zipfile.ZipInfo.from_file(src, arcname)
    info.compress_type = zipfile.ZIP_DEFLATED if os.path.splitext(src)[1].lower() in COMPRESS else zipfile.ZIP_STORED
    size = os.path.getsize(src)
    with open(src, "rb") as fin, zf.open(info, "w", force_zip64=size > (1 << 31)) as fout:
        while True:
            if cancelled():
                raise InterruptedError
            buf = fin.read(CHUNK)
            if not buf:
                break
            fout.write(buf)
            progress(len(buf))


def _write_zip(target, top, archive_dir, chats, extra, cancelled, progress):
    """Write the zip under a temporary name, then rename it. Returns the final path."""
    tmp = target + PARTIAL
    try:
        with zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED, allowZip64=True) as zf:
            done = set()
            for c in chats:
                for rel in c.pages + sorted(c.files):
                    if rel in done:
                        continue
                    done.add(rel)
                    _add_file(zf, os.path.join(archive_dir, rel), f"{top}/{rel}", cancelled, progress)
            for name, text in extra:
                zf.writestr(f"{top}/{name}", text.encode("utf-8"))
        os.replace(tmp, target)
        return target
    except BaseException:
        try:
            os.remove(tmp)
        except OSError:
            pass
        raise


def export(archive_dir, archive_name, chats, folder, combined=False, progress=None, cancelled=lambda: False,
           now=None):
    """Export the chats into folder: a zip per chat, or one zip for all (combined). The chats are
    scanned first if they were not yet. progress(chat_number, chat_count, chat_name, done_bytes,
    total_bytes) is called as the files are written. Returns [Result], one per zip, in order."""
    now = now or datetime.now()
    stamp, when = now.strftime("%Y-%m-%d"), now.strftime("%Y-%m-%d %H:%M")
    os.makedirs(folder, exist_ok=True)
    try:
        for c in chats:
            if not c.scanned:
                scan(archive_dir, c, cancelled)
    except InterruptedError:
        return [Result(c.name, "stopped") for c in ([] if combined else chats)] or [Result(tr("{n} chats").format(n=len(chats)), "stopped")]
    report = lambda *a: progress(*a) if progress else None   # noqa: E731

    def job(group, number, count, stem, extra_pages):
        total = sum(os.path.getsize(os.path.join(archive_dir, p)) for c in group for p in c.pages)
        total += sum({k: v for c in group for k, v in c.files.items()}.values())
        done = [0]
        label = group[0].name if len(group) == 1 else tr("{n} chats").format(n=len(group))

        def step(n):
            done[0] += n
            report(number, count, label, done[0], total)

        report(number, count, label, 0, total)
        target = unique_path(folder, stem)
        top = os.path.splitext(os.path.basename(target))[0]
        extra = list(extra_pages)
        if any(c.missing or c.broken for c in group):
            extra.append((safe_name(tr("Missing media")) + ".txt", _missing_report(archive_dir, archive_name, group, when)))
        return _write_zip(target, top, archive_dir, group, extra, cancelled, step)

    results = []
    groups = [chats] if combined else [[c] for c in chats]
    for number, group in enumerate(groups, 1):
        res = Result(tr("{n} chats").format(n=len(group)) if combined else group[0].name,
                     missing=sum(c.missing for c in group), broken=sum(len(c.broken) for c in group))
        if cancelled():
            res.status = "stopped"
            results.append(res)
            continue
        stem = f"{COMBINED_PREFIX}_{stamp}" if combined else f"{safe_name(group[0].name)}_{stamp}"
        extra = [("index.html", _index_page(group, archive_name, when))] if combined else []
        try:
            res.path = job(group, number, len(groups), stem, extra)
        except InterruptedError:
            res.status = "stopped"
        except OSError as e:
            res.status, res.error = "failed", e.strerror or str(e)
        results.append(res)
    return results
