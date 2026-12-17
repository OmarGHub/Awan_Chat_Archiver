"""Screenshots of every screen in both languages, rendered off-screen from a real run on the invented
backup. Run: python tests/screens.py <out_dir> [--demo]   (writes PNG files; nothing else is touched).

--demo uses the demo backup (tools/make_demo_backup.py): ordinary chats with no test cases, one
archive, and the windows as in the public build (no version note at the bottom), for the README.
Its folders are shown in the screenshots, so they are made where they name no one: Awan_Demo at the
root of the drive that holds <out_dir> on Windows (in the temp folder elsewhere), removed at the end;
the run stops if that folder already exists. Without --demo, the test backup with its odd cases and
two archives of it, in a temp folder."""
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "src"))
sys.path.insert(0, HERE)
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
TMP = tempfile.mkdtemp(prefix="awan_screens_")
os.environ["APPDATA"] = os.environ["LOCALAPPDATA"] = TMP
os.environ["HOME"] = TMP
os.environ["AWAN_TERMS_FILE"] = os.path.join(TMP, "terms_accepted.json")

from PySide6.QtCore import QTimer  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from awan_chat_archiver import config, i18n, pipeline  # noqa: E402
from awan_chat_archiver.gui import app as gapp  # noqa: E402
from awan_chat_archiver.gui.widgets import STYLE  # noqa: E402
from make_fake_backup import KEY, make  # noqa: E402


def wait(app, cond, seconds=30):
    import time
    end = time.time() + seconds
    while not cond() and time.time() < end:
        app.processEvents()
        time.sleep(0.02)
    app.processEvents()


DEMO = "--demo" in sys.argv


def demo_root(out_dir):
    drive = os.path.splitdrive(os.path.abspath(out_dir))[0]
    return drive + "\\Awan_Demo" if drive else os.path.join(tempfile.gettempdir(), "Awan_Demo")


# what each backup's screenshots search for: (Arabic text, English text, a date, a document's name)
QUERIES = (("البحر", "meeting", "2026-11-01", "plan") if DEMO else
           ("عقد الايجار", "rental contract", "2023-11-01", "appendices"))


def main(out_dir):
    os.makedirs(out_dir, exist_ok=True)
    base = TMP
    if DEMO:
        base = demo_root(out_dir)
        if os.path.exists(base):
            sys.exit(f"{base} already exists: move or delete it first (it is shown in the screenshots).")
        os.makedirs(base)
    if DEMO:
        sys.path.insert(0, os.path.join(HERE, "..", "tools"))
        import make_demo_backup
        zpath = make_demo_backup.make(os.path.join(base, "Backup"))
    else:
        zpath = make(os.path.join(TMP, "backup"), as_zip=True)
    archive = os.path.join(base, "Archives", "My phone" if DEMO else "Output")
    s = dict(config.DEFAULTS)
    ok = pipeline.Pipeline(pipeline.Options(zpath, KEY, archive, "", "", True, True, True, s),
                           lambda k, **d: None).run()
    assert ok.ok, ok.error
    second = os.path.join(base, "Archives", "Output-Phone2")
    if not DEMO:
        pipeline.Pipeline(pipeline.Options(zpath, KEY, second, "", "", True, True, True, s),
                          lambda k, **d: None).run()
    s["archives"] = [{"name": "My phone", "path": archive}]
    if not DEMO:
        s["archives"].append({"name": "Second phone", "path": second})
    else:
        gapp.PUBLIC_BUILD = True                 # as people will see it
    s["source"], s["output"] = zpath, archive
    if DEMO:
        s["output"] = os.path.join(base, "Archives", "New archive")     # an empty choice, as on a first run
    config.save(s)

    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    app.setStyleSheet(STYLE)
    from awan_chat_archiver import terms
    for lang in ("ar", "en"):
        i18n.set_lang(lang)
        d, _r = terms.build(lang)
        d.show()
        app.processEvents()
        d.grab().save(os.path.join(out_dir, f"{lang}-0-terms.png"))
        d.close()
        w = gapp.MainWindow(config.load())
        w.resize(1040, 900)
        w.show()
        app.processEvents()
        w.grab().save(os.path.join(out_dir, f"{lang}-1-setup.png"))
        # filtered setup
        w.setup.o_hidden.setChecked(False)
        app.processEvents()
        w.grab().save(os.path.join(out_dir, f"{lang}-1b-setup-filtered.png"))
        w.setup.o_hidden.setChecked(True)
        # running: replay events
        w.run_page.begin()
        w.stack.setCurrentWidget(w.run_page)
        for n in range(1, 5):
            w.run_page.on_event("stage", {"n": n, "state": "done", "detail": ""})
        w.run_page.on_event("stage", {"n": 2, "state": "done", "detail": "_Previous\\Output\\Run-03"})
        w.run_page.on_event("stage", {"n": 5, "state": "running"})
        w.run_page.on_event("progress", {"n": 5, "done": 812, "total": 1187, "label": "Generating chats"})
        for ln in [f"[INFO] Processed {ok.messages} messages in 2m 3s", f"[INFO] Processed {ok.vcards} vCards in 1s"]:
            w.run_page.on_event("log", {"line": ln})
        app.processEvents()
        w.grab().save(os.path.join(out_dir, f"{lang}-2-running.png"))
        # result OK and failed
        w.result.show_outcome(ok, "")
        w.stack.setCurrentWidget(w.result)
        app.processEvents()
        w.grab().save(os.path.join(out_dir, f"{lang}-3-result-ok.png"))
        bad = pipeline.Outcome()
        bad.error = i18n.tr("Verification failed: the new archive was not kept.")
        bad.failed = os.path.join(base, "Archives", "_Failed", os.path.basename(archive), "Run-04")
        bad.reports = os.path.join(archive, "Awan", "Reports")
        bad.verify = ok.verify
        bad.verify.counts["MISSING"] = 1
        w.result.show_outcome(bad, "")
        app.processEvents()
        w.grab().save(os.path.join(out_dir, f"{lang}-4-result-failed.png"))
        bad.verify.counts["MISSING"] = 0
        # search
        w.show_tab(1)
        w.search.q.setText(QUERIES[0] if lang == "ar" else QUERIES[1])
        w.search.run()
        app.processEvents()
        w.grab().save(os.path.join(out_dir, f"{lang}-5-search.png"))
        w.search.table.setCurrentCell(0, 1)
        app.processEvents()
        w.grab().save(os.path.join(out_dir, f"{lang}-5a-search-selected.png"))
        w.search.d1.open_calendar()
        app.processEvents()
        w.search.d1.popup.grab().save(os.path.join(out_dir, f"{lang}-5c-search-calendar.png"))
        w.search.d1._pick(QUERIES[2])
        app.processEvents()
        w.grab().save(os.path.join(out_dir, f"{lang}-5d-search-date-picked.png"))
        w.search.d1.setText("")
        w.search.q.setText(QUERIES[3])
        w.search.run()
        app.processEvents()
        w.grab().save(os.path.join(out_dir, f"{lang}-5b-search-document.png"))
        # export chats: the selected result's chat comes selected; then all, in one file; then the report
        from awan_chat_archiver.gui.export_dialog import ExportDialog
        w.search.table.setCurrentCell(0, 1)
        r = w.search.rows[0]
        ex_dlg = ExportDialog(w.s["archives"], r["archive_dir"], (r["page"],), (), w)
        ex_dlg.show()
        wait(app, lambda: ex_dlg.chats and all(c.scanned for c in ex_dlg.chats) and ex_dlg.scan_thread is None or
             (ex_dlg.chats and all(c.scanned for c in ex_dlg.chats) and not ex_dlg.scan_thread.isRunning()))
        ex_dlg.grab().save(os.path.join(out_dir, f"{lang}-5e-export.png"))
        ex_dlg.together.setChecked(True)
        ex_dlg.check_visible(True)
        app.processEvents()
        ex_dlg.grab().save(os.path.join(out_dir, f"{lang}-5f-export-one-file.png"))
        ex_dlg.one_per.setChecked(True)
        ex_dlg.folder.set_path(os.path.join(base, "Exports-" + lang))
        ex_dlg.start()
        wait(app, lambda: ex_dlg.stack.currentIndex() == 2)
        ex_dlg.grab().save(os.path.join(out_dir, f"{lang}-5g-export-done.png"))
        ex_dlg.accept()
        w.show_tab(2)
        app.processEvents()
        w.grab().save(os.path.join(out_dir, f"{lang}-6-settings.png"))
        # leaving Settings with a change not saved: the question, then Cancel
        w.settings.debug.setChecked(not w.settings.debug.isChecked())

        def grab_prompt(lang=lang):
            box = QApplication.activeModalWidget()
            box.grab().save(os.path.join(out_dir, f"{lang}-6b-settings-unsaved.png"))
            box.escapeButton().click()
        QTimer.singleShot(200, grab_prompt)
        w.show_tab(0)
        w.settings.load(w.s)
        dlg = gapp.AboutDialog(w)
        dlg.show()
        app.processEvents()
        dlg.grab().save(os.path.join(out_dir, f"{lang}-7-about.png"))
        dlg.close()
        w.close()
    if DEMO:
        import shutil
        shutil.rmtree(base, ignore_errors=True)     # made by this run (it stops if the folder was there)
    print(out_dir)


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if a != "--demo"]
    main(args[0] if args else os.path.join(TMP, "shots"))
