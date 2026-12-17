"""The WhatsApp backup the user points at: a folder or a compressed file (zip / tar).

Finds the WhatsApp folder inside it (the one holding Databases/msgstore.db.crypt15), measures it,
and copies or extracts only that folder into <output>/WhatsApp. The source itself is never changed.
"""
import os
import shutil
import tarfile
import zipfile

VERSION = "1.2.0"

MSGSTORE = "msgstore.db.crypt15"
WA_BACKUP = "Backups/wa.db.crypt15"
ARCHIVE_EXT = (".zip", ".tar", ".tar.gz", ".tgz", ".tar.xz", ".txz", ".tar.bz2", ".tbz2")


class SourceError(Exception):
    """A problem with the backup the user chose; the message is shown as is (already translated)."""


class Source:
    """kind: "folder" or "zip" or "tar". root: the WhatsApp folder's path inside it ("" or "a/b/")."""

    def __init__(self, path, kind, root, size, files, has_wa, db_size=0):
        self.path, self.kind, self.root, self.size, self.files, self.has_wa = path, kind, root, size, files, has_wa
        self.db_size = db_size


def _find_root(names):
    """Return the prefix of the WhatsApp folder from a list of relative paths ("/" separated)."""
    best, crypt14 = None, False
    for n in names:
        low = n.lower()
        if low.endswith("databases/" + MSGSTORE):
            prefix = n[: len(n) - len("Databases/" + MSGSTORE)]
            if best is None or len(prefix) < len(best):
                best = prefix
        elif low.endswith("databases/msgstore.db.crypt14") or low.endswith("databases/msgstore.db.crypt12"):
            crypt14 = True
    return best, crypt14


def inspect(path, tr=lambda s: s):
    """Look inside the chosen folder or file without changing anything."""
    if not path or not os.path.exists(path):
        raise SourceError(tr("The backup was not found."))
    if os.path.isdir(path):
        names, sizes = [], {}
        for dirpath, dirnames, filenames in os.walk(path):
            rel_dir = os.path.relpath(dirpath, path).replace(os.sep, "/")
            rel_dir = "" if rel_dir == "." else rel_dir + "/"
            for f in filenames:
                rel = rel_dir + f
                names.append(rel)
                try:
                    sizes[rel] = os.path.getsize(os.path.join(dirpath, f))
                except OSError:
                    sizes[rel] = 0
        kind = "folder"
    else:
        low = path.lower()
        try:
            if low.endswith(".zip"):
                with zipfile.ZipFile(path) as z:
                    infos = [i for i in z.infolist() if not i.is_dir()]
                    names = [i.filename.replace("\\", "/") for i in infos]
                    sizes = {i.filename.replace("\\", "/"): i.file_size for i in infos}
                kind = "zip"
            elif low.endswith(ARCHIVE_EXT[1:]):
                with tarfile.open(path) as t:
                    members = [m for m in t.getmembers() if m.isfile()]
                    names = [m.name for m in members]
                    sizes = {m.name: m.size for m in members}
                kind = "tar"
            else:
                raise SourceError(tr("Choose a folder or a zip / tar file."))
        except (zipfile.BadZipFile, tarfile.TarError, OSError) as e:
            raise SourceError(tr("The compressed file cannot be read. It may be incomplete or damaged.")
                              + f"\n{type(e).__name__}")
    root, crypt14 = _find_root(names)
    if root is None:
        if crypt14:
            raise SourceError(tr("This backup is not end-to-end encrypted (crypt14). This version reads "
                                 "end-to-end encrypted backups (crypt15) made with a 64-digit key."))
        raise SourceError(tr("No WhatsApp backup (Databases\\msgstore.db.crypt15) was found inside."))
    inside = [n for n in names if n.startswith(root)]
    size = sum(sizes.get(n, 0) for n in inside)
    has_wa = any(n[len(root):].lower() == WA_BACKUP.lower() for n in inside)
    db_size = sizes.get(root + "Databases/" + MSGSTORE, 0)
    return Source(path, kind, root, size, len(inside), has_wa, db_size)


def _safe_target(dest, rel):
    target = os.path.normpath(os.path.join(dest, rel))
    if os.path.commonpath([os.path.abspath(dest), os.path.abspath(target)]) != os.path.abspath(dest):
        return None                                   # path traversal in the archive: skip
    return target


def materialize(src, dest, progress=None, cancelled=lambda: False):
    """Copy or extract the WhatsApp folder of src into dest (which must not exist yet).

    progress(done_bytes, total_bytes) is called while copying. Returns (files, skipped).
    """
    os.makedirs(dest)
    done = files = skipped = 0
    chunk = 4 * 1024 * 1024

    def tick(n):
        nonlocal done
        done += n
        if progress:
            progress(done, src.size)

    def copy_stream(fin, target):
        os.makedirs(os.path.dirname(target), exist_ok=True)
        with open(target, "wb") as fout:
            while True:
                if cancelled():
                    raise InterruptedError
                buf = fin.read(chunk)
                if not buf:
                    break
                fout.write(buf)
                tick(len(buf))

    if src.kind == "folder":
        base = os.path.join(src.path, src.root.replace("/", os.sep)) if src.root else src.path
        for dirpath, dirnames, filenames in os.walk(base):
            rel_dir = os.path.relpath(dirpath, base)
            for f in filenames:
                rel = os.path.normpath(os.path.join(rel_dir, f))
                target = _safe_target(dest, rel)
                if target is None:
                    skipped += 1
                    continue
                with open(os.path.join(dirpath, f), "rb") as fin:
                    copy_stream(fin, target)
                shutil.copystat(os.path.join(dirpath, f), target)
                files += 1
    elif src.kind == "zip":
        with zipfile.ZipFile(src.path) as z:
            for info in z.infolist():
                name = info.filename.replace("\\", "/")
                if info.is_dir() or not name.startswith(src.root):
                    continue
                target = _safe_target(dest, name[len(src.root):])
                if target is None:
                    skipped += 1
                    continue
                with z.open(info) as fin:
                    copy_stream(fin, target)
                files += 1
    else:
        with tarfile.open(src.path) as t:
            for m in t:
                if not m.isfile() or not m.name.startswith(src.root):
                    continue
                target = _safe_target(dest, m.name[len(src.root):])
                if target is None:
                    skipped += 1
                    continue
                fin = t.extractfile(m)
                if fin is None:
                    skipped += 1
                    continue
                with fin:
                    copy_stream(fin, target)
                try:
                    os.utime(target, (m.mtime, m.mtime))
                except OSError:
                    pass
                files += 1
    return files, skipped


def needed_space(src, media_copied=False):
    """Rough bytes needed in the output drive: the WhatsApp folder, plus the decrypted databases,
    pages, text copies and index (a few times the message database), plus a margin. A separate copy
    per chat, or the date in photo data or in file names, copies the media a second time (about the
    whole backup again)."""
    need = src.size * 1.05 + src.db_size * 8 + 200 * 1024 * 1024
    if media_copied:
        need += max(0, src.size - src.db_size)
    return int(need)
