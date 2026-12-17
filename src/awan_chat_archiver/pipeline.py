"""One archiving run, in eight numbered stages, with nothing deleted on the way.

  1. Check the backup, the key (by decrypting the databases into a staging folder) and the space
  2. Move the previous archive (if any) to <parent>/_Previous/<name>/Run-NN
  3. Copy or extract the WhatsApp folder into <output>/WhatsApp (the source is never changed)
  4. Place the decrypted databases in <output>/Awan/Database and check them
  5. Export the chats with the engine
  6. Verify the archive against the database
  7. Orphaned media report (optional)
  8. Search index (optional)

If anything fails or the user stops the run after stage 2 began, the new output is moved as it is to
<parent>/_Failed/<name>/Run-NN and the previous archive is moved back: the user is left exactly where
they started, plus the failed run to look at.
"""
import json
import os
import shutil
import sqlite3
import time
import traceback
from contextlib import closing
from datetime import datetime

from . import APP_VERSION, config, engine, orphans, search, sources, verify
from .i18n import tr

VERSION = "1.2.2"

STAGES = 8
S_CHECK, S_PREVIOUS, S_EXTRACT, S_DECRYPT, S_EXPORT, S_VERIFY, S_ORPHANS, S_INDEX = range(1, 9)


class RunError(Exception):
    """A failure with a message for the user (already translated)."""


class Options:
    def __init__(self, source, key, output, vcf, country_code, include_hidden, orphan_report, build_index,
                 settings):
        self.source, self.key, self.output = source, key, os.path.abspath(output) if output else ""
        self.vcf, self.country_code = vcf, country_code
        self.include_hidden, self.orphan_report, self.build_index = include_hidden, orphan_report, build_index
        self.settings = settings


class Outcome:
    def __init__(self):
        self.ok = False
        self.stopped = False
        self.error = ""               # translated message
        self.output = ""
        self.previous = ""            # where the previous archive is now ("" if none)
        self.failed = ""              # where a failed run was moved
        self.left_in_place = ""       # a failed run that Windows did not let us move: still in the output folder
        self.verify = None
        self.messages = 0
        self.chats = 0
        self.vcards = 0
        self.orphans = None           # count, None when not made
        self.indexed = None
        self.index_added = 0          # messages the search index took from the database (the JSON lacked them)
        self.filters = []
        self.reports = ""
        self.elapsed = 0.0


def is_unfinished(path):
    """Output of a run that did not succeed (its Awan folder has no archive.json): not an archive."""
    return os.path.isdir(os.path.join(path, "Awan")) and not os.path.isfile(os.path.join(path, "Awan", "archive.json"))


def is_archive(path):
    if os.path.isfile(os.path.join(path, "Awan", "archive.json")):
        return True
    if is_unfinished(path):
        return False
    try:
        names = os.listdir(path)
    except OSError:
        return False
    return "WhatsApp" in names and any(n.lower().endswith(".html") for n in names)


def run_number(parent, name):
    best = 0
    for top in ("_Previous", "_Failed"):
        d = os.path.join(parent, top, name)
        if os.path.isdir(d):
            for n in os.listdir(d):
                if n.startswith("Run-") and n[4:].isdigit():
                    best = max(best, int(n[4:]))
    return best + 1


class Pipeline:
    def __init__(self, opts, emit):
        """emit(kind, **data): "stage" (n, state, detail), "progress" (n, done, total), "log" (line)."""
        self.o, self.emit = opts, emit
        self.stop_requested = False
        self.proc = None
        self.log_lines = []
        self.log_path = None

    # ---------------------------------------------------------------- helpers
    def log(self, line):
        line = f"[{datetime.now():%H:%M:%S}] {line}"
        self.log_lines.append(line)
        if self.log_path:
            with open(self.log_path, "a", encoding="utf-8") as fh:
                fh.write(line + "\n")
        self.emit("log", line=line)

    def stage(self, n, state, detail=""):
        self.emit("stage", n=n, state=state, detail=detail)

    def cancelled(self):
        return self.stop_requested

    def stop(self):
        self.stop_requested = True
        p = self.proc
        if p and p.poll() is None:
            try:
                p.kill()
            except OSError:
                pass

    def _check_stop(self):
        if self.stop_requested:
            raise InterruptedError

    # ---------------------------------------------------------------- run
    def run(self):
        o, out = self.o, Outcome()
        t0 = time.time()
        out.output = o.output
        out.filters = config.active_filters(o.settings, o.include_hidden)
        parent = os.path.dirname(o.output)
        name = os.path.basename(o.output)
        staging = os.path.join(parent, f".awan_staging_{os.getpid()}")
        moved_previous = None
        started_output = False
        run_no = 0
        try:
            # 1 ---------------------------------------------------------------- check
            self.stage(S_CHECK, "running")
            self.log(f"Awan Chat Archiver {APP_VERSION}, engine {engine.engine_version()}")
            src = sources.inspect(o.source, tr)
            self.log(f"Backup: {src.kind}, {src.files} files, {src.size / 1e9:.2f} GB, folder '{src.root or '.'}'")
            if not engine.key_is_well_formed(o.key):
                raise RunError(tr("The key must be 64 characters: digits 0-9 and letters a-f."))
            if not o.output:
                raise RunError(tr("Choose the output folder."))
            src_abs = os.path.abspath(o.source)
            if src.kind == "folder" and (o.output.startswith(src_abs + os.sep) or src_abs.startswith(o.output + os.sep)
                                         or src_abs == o.output):
                raise RunError(tr("The output folder cannot be inside the backup folder, or the other way round."))
            if os.path.isdir(o.output) and is_unfinished(o.output):
                raise RunError(tr("The output folder holds the output of a run that did not succeed. Rename or move "
                                  "it first, then start again."))
            if os.path.isdir(o.output) and os.listdir(o.output) and not is_archive(o.output):
                raise RunError(tr("The output folder is not empty and does not hold an archive. "
                                  "Choose an empty folder or a previous archive."))
            if o.vcf and not os.path.isfile(o.vcf):
                raise RunError(tr("The contacts file was not found."))
            os.makedirs(parent, exist_ok=True)
            # a separate copy per chat, the date in photo data and the date in file names all make
            # copies of the media files (the engine never changes the copied originals in place)
            need = sources.needed_space(src, any(o.settings.get(k) for k in
                                                 ("separate_media", "embed_exif", "rename_media")))
            free = shutil.disk_usage(parent).free
            self.log(f"Space: need about {need / 1e9:.1f} GB, free {free / 1e9:.1f} GB")
            if free < need:
                raise RunError(tr("Not enough free space on the output drive.") +
                               f" ({need / 1e9:.1f} GB / {free / 1e9:.1f} GB)")
            os.makedirs(staging, exist_ok=True)
            self._decrypt_to(src, staging)
            self.stage(S_CHECK, "done")
            self._check_stop()

            # 2 ---------------------------------------------------------------- previous archive
            run_no = run_number(parent, name)
            self.stage(S_PREVIOUS, "running")
            if os.path.isdir(o.output) and os.listdir(o.output):
                target = os.path.join(parent, "_Previous", name, f"Run-{run_no:02d}")
                os.makedirs(os.path.dirname(target), exist_ok=True)
                os.rename(o.output, target)          # same drive: instant, nothing copied
                moved_previous = target
                out.previous = target
                self.log(f"Previous archive moved to {target}")
                self.stage(S_PREVIOUS, "done", os.path.relpath(target, parent))
            else:
                self.stage(S_PREVIOUS, "skipped")
            if os.path.isdir(o.output):
                os.rmdir(o.output)                   # empty folder left by the user
            started_output = True
            awan = os.path.join(o.output, "Awan")
            for sub in ("Database", "Reports", "Logs"):
                os.makedirs(os.path.join(awan, sub), exist_ok=True)
            self.log_path = os.path.join(awan, "Logs", "run.log")
            with open(self.log_path, "w", encoding="utf-8") as fh:
                fh.write("\n".join(self.log_lines) + "\n")
            self._check_stop()

            # 3 ---------------------------------------------------------------- copy / extract
            self.stage(S_EXTRACT, "running")
            wa_dir = os.path.join(o.output, "WhatsApp")
            files, skipped = sources.materialize(
                src, wa_dir, lambda d, t: self.emit("progress", n=S_EXTRACT, done=d, total=t), self.cancelled)
            self.log(f"Copied {files} files" + (f", skipped {skipped} unsafe paths" if skipped else ""))
            self.stage(S_EXTRACT, "done", f"{src.size / 1e9:.1f} GB")
            self._check_stop()

            # 4 ---------------------------------------------------------------- databases
            self.stage(S_DECRYPT, "running")
            db_path = os.path.join(awan, "Database", "msgstore.db")
            wa_path = os.path.join(awan, "Database", "wa.db")
            os.replace(os.path.join(staging, "msgstore.db"), db_path)
            if os.path.isfile(os.path.join(staging, "wa.db")):
                os.replace(os.path.join(staging, "wa.db"), wa_path)
            shutil.rmtree(staging, ignore_errors=True)     # empty now; it was left behind on success before 0.1.10
            with closing(sqlite3.connect(f"file:{db_path}?mode=ro", uri=True)) as db:   # closed, not only committed
                qc = db.execute("PRAGMA quick_check").fetchone()[0]
            if qc != "ok":
                raise RunError(tr("The decrypted message database is damaged.") + f" ({qc})")
            self.stage(S_DECRYPT, "done")
            self._check_stop()

            # 5 ---------------------------------------------------------------- export
            self.stage(S_EXPORT, "running")
            json_dir = os.path.join(awan, "_json")
            args = engine.build_args(o.settings, has_wa=os.path.isfile(wa_path), db_path=db_path, wa_path=wa_path,
                                     json_dir=json_dir, include_hidden=o.include_hidden, vcf=o.vcf,
                                     country_code=o.country_code)
            self.log("Engine arguments: " + " ".join(a if " " not in a else f'"{a}"' for a in args))
            engine_log = os.path.join(awan, "Logs", "engine.log")
            self.proc = engine.start(o.output, args, engine_log)
            follower = engine.LogFollower(engine_log)
            while True:
                rc = self.proc.poll()
                prog, lines = follower.read()
                for ln in lines:
                    self.emit("log", line=ln)
                    self._scan_engine_line(ln, out)
                if prog:
                    self.emit("progress", n=S_EXPORT, done=prog[1], total=prog[2], label=prog[0])
                if rc is not None:
                    break
                time.sleep(0.2)
            self._check_stop()
            for f in os.listdir(o.output):            # the engine's debug log goes to its working folder
                if f.startswith("wtsexporter-debug-") and f.endswith(".log"):
                    os.replace(os.path.join(o.output, f), os.path.join(awan, "Logs", f))
            if rc != 0:
                raise RunError(tr("The export stopped with an error. See the log for details.") + f" (code {rc})")
            self.stage(S_EXPORT, "done")

            # 6 ---------------------------------------------------------------- verify
            self.stage(S_VERIFY, "running")
            res = verify.verify(db_path, o.output, o.settings, o.include_hidden,
                                lambda d, t: self.emit("progress", n=S_VERIFY, done=d, total=t), self.cancelled)
            out.verify = res
            out.reports = os.path.join(awan, "Reports")
            header = [f"Awan Chat Archiver {APP_VERSION} - verification report",
                      f"Archive: {o.output}", f"Date: {datetime.now():%Y-%m-%d %H:%M}"] + self._filter_lines(out.filters)
            verify.write_reports(res, out.reports, header)
            out.chats = sum(res.counts[k] for k in verify.STATUSES if k != "EXCLUDED")
            self.log(f"Verification: {dict(res.counts)}")
            if not res.ok:
                raise RunError(tr("Verification failed: the new archive was not kept."))
            self.stage(S_VERIFY, "done")
            self._check_stop()

            # 7 ---------------------------------------------------------------- orphans
            if o.orphan_report:
                self.stage(S_ORPHANS, "running")
                items = orphans.find(db_path, wa_dir)
                orphans.write_report(items, out.reports)
                out.orphans = len(items)
                self.log(f"Orphaned media files: {len(items)}")
                self.stage(S_ORPHANS, "done", str(len(items)))
            else:
                self.stage(S_ORPHANS, "skipped")
            self._check_stop()

            # 8 ---------------------------------------------------------------- index
            if o.build_index:
                self.stage(S_INDEX, "running")
                out.indexed, out.index_added = search.build(
                    o.output, json_dir, name, lambda d, t: self.emit("progress", n=S_INDEX, done=d, total=t),
                    self.cancelled, verify.text_messages(db_path, o.settings, o.include_hidden))
                self.log(f"Search index: {out.indexed} messages")
                if out.index_added:
                    self.log(f"Search index: {out.index_added} text messages were not in the engine's JSON output "
                             "and were added from the database")
                self.stage(S_INDEX, "done")
            else:
                self.stage(S_INDEX, "skipped")
            if o.settings.get("out_json"):
                os.replace(json_dir, os.path.join(o.output, "JSON"))
            else:
                shutil.rmtree(json_dir, ignore_errors=True)

            out.ok = True
            out.elapsed = time.time() - t0
            self._write_archive_info(out, src)
            self.log(f"Finished in {out.elapsed / 60:.1f} min")
            return out
        except InterruptedError:
            out.stopped = True
            out.error = tr("Stopped by the user.")
        except (RunError, sources.SourceError) as e:
            out.error = str(e)
        except engine.KeyError_:
            out.error = tr("The key does not open this backup. Check the 64 digits.")
        except Exception as e:
            out.error = tr("Unexpected error.") + f" {type(e).__name__}: {e}"
            self.log(traceback.format_exc())
        # failure: put everything back as it was
        out.elapsed = time.time() - t0
        self.log(f"Run failed: {out.error}")
        if self.proc and self.proc.poll() is None:
            self.proc.kill()
        shutil.rmtree(staging, ignore_errors=True)
        if started_output and os.path.isdir(o.output):
            target = os.path.join(parent, "_Failed", name, f"Run-{run_no:02d}")
            os.makedirs(os.path.dirname(target), exist_ok=True)
            if self._move_with_retries(o.output, target):
                out.failed = target
                out.reports = os.path.join(target, "Awan", "Reports")
                # the run's log moved with it; without this, the lines below would go into the previous
                # archive's own run.log once it is back in place
                if self.log_path:
                    self.log_path = os.path.join(target, os.path.relpath(self.log_path, o.output))
            else:
                # Windows did not let the folder move (a program holds a file in it): it stays where it is,
                # and the next run refuses it until it is renamed (is_unfinished)
                out.left_in_place = o.output
                out.reports = os.path.join(o.output, "Awan", "Reports")
                self._prune(os.path.dirname(target))
        if moved_previous and not os.path.exists(o.output):
            os.rename(moved_previous, o.output)
            self._prune(os.path.dirname(moved_previous))
            out.previous = ""
            self.log("Previous archive moved back")
        if not out.failed:
            self._save_failed_log()
        return out

    # ---------------------------------------------------------------- pieces
    def _decrypt_to(self, src, staging):
        """Decrypt msgstore (and wa.db) from the source into the staging folder: this also checks the key."""
        for rel, out_name, contact in (("Databases/msgstore.db.crypt15", "msgstore.db", False),
                                       ("Backups/wa.db.crypt15", "wa.db", True)):
            if contact and not src.has_wa:
                continue
            data = _read_member(src, src.root + rel)
            engine.decrypt(data, self.o.key, os.path.join(staging, out_name), contact=contact)
            self.log(f"Decrypted {rel}")

    def _scan_engine_line(self, ln, out):
        low = ln.lower()
        if "processed" in low and "vcard" in low:
            digits = "".join(ch for ch in ln.split("vCard")[0] if ch.isdigit())
            out.vcards = int(digits) if digits else 0
        elif low.startswith("[info] processed") and "message" in low and "messages in" in low:
            digits = ln.split("Processed")[1].split("messages")[0].strip()
            if digits.isdigit():
                out.messages = int(digits)

    def _filter_lines(self, filters):
        if not filters:
            return ["Filters: none (complete archive)"]
        lines = ["FILTERED ARCHIVE - it does not contain everything:"]
        for i, (kind, val) in enumerate(filters, 1):
            if kind == "hidden":
                lines.append(f"  {i}. hidden chats excluded")
            elif kind == "dates":
                lines.append(f"  {i}. dates {val[0] or '...'} to {val[1] or '...'} only")
            elif kind == "include":
                lines.append(f"  {i}. only chats of: {', '.join(val)}")
            elif kind == "exclude":
                lines.append(f"  {i}. chats excluded: {', '.join(val)}")
        return lines

    def _write_archive_info(self, out, src):
        o = self.o
        res = out.verify
        info = {
            "app": "Awan Chat Archiver", "app_version": APP_VERSION, "engine_version": engine.engine_version(),
            "created": datetime.now().isoformat(timespec="seconds"),
            "source_name": os.path.basename(o.source), "messages": out.messages, "chats": out.chats,
            "vcards": out.vcards, "orphaned_media": out.orphans, "indexed": out.indexed,
            "index_added_from_database": out.index_added if out.indexed is not None else None,
            "filters": [[k, v] for k, v in out.filters],
            "include_hidden": o.include_hidden,
            "settings": {k: o.settings.get(k) for k in config.DEFAULTS if k not in ("archives", "ui_lang")},
            "verify": {k: res.counts[k] for k in verify.STATUSES},
            "hidden_included": res.hidden_included,
            "elapsed_seconds": round(out.elapsed),
        }
        config.write_json_atomic(os.path.join(o.output, "Awan", "archive.json"), info)
        summary = [f"Awan Chat Archiver {APP_VERSION} - archive summary", f"Archive: {o.output}",
                   f"Date: {datetime.now():%Y-%m-%d %H:%M}"] + self._filter_lines(out.filters) + [
            "", f"Messages: {out.messages}", f"Chats with messages: {out.chats}", f"Contact cards: {out.vcards}",
            f"Orphaned media files: {out.orphans if out.orphans is not None else 'not checked'}",
            f"Search index: {out.indexed if out.indexed is not None else 'not built'}"]
        if out.index_added:
            summary.append(f"Search index: {out.index_added} messages added from the database "
                           "(the engine's JSON output did not have them)")
        summary += [
            "Verification: OK"]
        with open(os.path.join(o.output, "Awan", "Reports", "summary.txt"), "w", encoding="utf-8") as fh:
            fh.write("\n".join(summary) + "\n")

    def _move_with_retries(self, src, dst, waits=(1, 2, 3, 5, 5, 5, 10, 10)):
        """Rename a folder, trying again for about 40 seconds: right after files are written, a virus
        scanner or the search indexer may still hold some of them for a moment."""
        import gc
        gc.collect()                                 # nothing of ours may keep a file open in it
        for i, wait in enumerate((0,) + tuple(waits)):
            time.sleep(wait)
            try:
                os.rename(src, dst)
                if i:
                    self.log(f"Moved after {i + 1} attempts")
                return True
            except OSError as e:
                last = e
        self.log(f"Could not move {src} -> {dst}: {last}")
        return False

    def _prune(self, folder):
        for d in (folder, os.path.dirname(folder)):
            try:
                os.rmdir(d)
            except OSError:
                break

    def _save_failed_log(self):
        d = os.path.join(config.local_dir(), "Logs")
        os.makedirs(d, exist_ok=True)
        self.log_path = os.path.join(d, f"failed-{datetime.now():%Y%m%d-%H%M%S}.log")
        with open(self.log_path, "w", encoding="utf-8") as fh:
            fh.write("\n".join(self.log_lines) + "\n")


def _read_member(src, rel):
    """Bytes of one file inside the source (folder, zip or tar)."""
    import tarfile
    import zipfile
    if src.kind == "folder":
        with open(os.path.join(src.path, rel.replace("/", os.sep)), "rb") as fh:
            return fh.read()
    if src.kind == "zip":
        with zipfile.ZipFile(src.path) as z:
            for info in z.infolist():
                if info.filename.replace("\\", "/") == rel:
                    return z.read(info)
    else:
        with tarfile.open(src.path) as t:
            for m in t:
                if m.name == rel and m.isfile():
                    return t.extractfile(m).read()
    raise sources.SourceError(tr("A file is missing from the backup:") + f" {rel}")
