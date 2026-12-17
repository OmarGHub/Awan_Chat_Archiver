"""End-to-end runs on the invented backup: success, previous archive kept, wrong key, failed
verification with rollback, filters, search. Run: python -m pytest tests (needs wa-crypt-tools)."""
import json
import os
import sys

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "src"))
sys.path.insert(0, HERE)

from awan_chat_archiver import config, pipeline, search, sources, verify  # noqa: E402
from make_fake_backup import KEY, make  # noqa: E402


@pytest.fixture(scope="module")
def backup(tmp_path_factory):
    d = tmp_path_factory.mktemp("backup")
    return make(str(d), as_zip=True), os.path.join(str(d), "WhatsApp")


def run(source, out, key=KEY, include_hidden=True, **settings):
    s = dict(config.DEFAULTS)
    s.update(settings)
    events = []
    p = pipeline.Pipeline(pipeline.Options(source, key, out, "", "", include_hidden, True, True, s),
                          lambda kind, **d: events.append((kind, d)))
    return p.run(), events


def test_zip_run_ok_and_search(backup, tmp_path):
    zpath, _ = backup
    out = str(tmp_path / "Output")
    o, ev = run(zpath, out)
    assert o.ok, o.error
    assert o.verify.counts["MISMATCH"] == 0 and o.verify.counts["MISSING"] == 0
    assert o.verify.hidden_included == 1
    assert o.vcards == 1 and o.messages > 0 and o.orphans == 1
    names = os.listdir(out)
    assert "WhatsApp" in names and "Awan" in names and "Text" in names
    # text copies: every name valid on Windows (engine fix 3), the "* Office: A/B? *" group included
    texts = os.listdir(os.path.join(out, "Text"))
    assert not any(set(t) & set('\\/:*?"<>|') or t[:-4].endswith((" ", ".")) for t in texts)
    assert "Office AB.txt" in texts
    assert not any(n.startswith("wtsexporter-debug") for n in names)
    assert not os.path.exists(os.path.join(out, "Awan", "_json"))
    # the staging folder next to the output is gone after a successful run too
    assert not [n for n in os.listdir(os.path.dirname(out)) if n.startswith(".awan_staging")]
    info = json.load(open(os.path.join(out, "Awan", "archive.json"), encoding="utf-8"))
    assert info["filters"] == []
    # the engine's JSON has every text message: nothing taken from the database
    assert o.index_added == 0 and info["index_added_from_database"] == 0
    assert "added from the database" not in open(os.path.join(out, "Awan", "Reports", "summary.txt"),
                                                   encoding="utf-8").read()
    # the key is written nowhere
    for dirpath, _d, files in os.walk(out):
        for f in files:
            if f.endswith((".txt", ".log", ".json", ".csv", ".html")):
                assert KEY not in open(os.path.join(dirpath, f), encoding="utf-8", errors="replace").read()
    # search: three spellings of the same word, one query
    rows, total = search.search([("Test", out)], "عقد الايجار")
    texts = " | ".join(r["text"] for r in rows)
    assert "الإيجار" in texts and "الايجار" in texts and "الأيجار" in texts
    assert all(r["page"] for r in rows)
    rows, _ = search.search([("Test", out)], "ايجار")
    assert len(rows) >= 4
    assert search.last_date([("Test", out)]) == "2023-11-14"      # where the date pickers open
    rows, _ = search.search([("Test", out)], "rental contract")
    assert len(rows) == 2
    # the document: drawn as a file with its caption (message_media.media_caption) and linked by its
    # title (engine: #285 up to 6ec9f80, fix 4, the first media row, and fix 7, the document's name)
    office = open(os.path.join(out, [f for f in os.listdir(out) if "Real-Estate-Office" in f][0]),
                  encoding="utf-8").read()
    assert "مستند عقد الأيجار الموقّع" in office
    # every media link is relative to the page, so the archive still works when moved or copied, and
    # an export can take its files (engine dev d4c95ae wrote absolute paths: issue #260)
    for page_name in [f for f in os.listdir(out) if f.endswith(".html")]:
        page_text = open(os.path.join(out, page_name), encoding="utf-8").read()
        for link in __import__("re").findall(r'(?:src|href)="([^"]*WhatsApp/[^"]*)"', page_text):
            assert not link.startswith(("/", "file:")) and ":" not in link[:3], (page_name, link)
    # the link is relative to the page: "./WhatsApp/..." up to engine awan.9; #296 as updated on
    # 2026-12-14 (55bde15) writes it as the other media, without "./"
    import re as _re
    # and, after #274 (<base href="WhatsApp/">), relative to the media folder: "./Media/..."
    assert _re.search(r'<a href="(\./)?(WhatsApp/)?Media/WhatsApp Documents/contract\.pdf" '
                      r'class="block text-\[#027eb5\] underline break-words font-medium" dir="auto">'
                      r'Signed lease contract with all the appendices 2023\.pdf</a>', office)
    # the template's own words, as #296 was merged upstream (7f7d370; engine 0.14.0+awan.2 on)
    assert "File can't be displayed here; check:</span>" in office
    assert 'class="bg-black/5 rounded-md p-2"' in office and ">PDF · " in office   # its own box, with type and size
    # the document's name is searchable, and the result opens its page
    rows, _ = search.search([("Test", out)], "appendices")
    assert len(rows) == 1 and rows[0]["page"] and "مستند عقد الأيجار الموقّع" in rows[0]["text"]
    # the pages need no internet: their stylesheet is in the archive (engine fix 9), not on the Tailwind CDN
    pages = [f for f in os.listdir(out) if f.endswith(".html")]
    assert os.path.getsize(os.path.join(out, "Static", "tailwind.css")) > 5000
    assert sorted(os.listdir(os.path.join(out, "Static"))) == ["tailwind.css"]          # no w3.css, no tailwindcss.js
    for p in pages:
        page_html = open(os.path.join(out, p), encoding="utf-8").read()
        assert "cdn.tailwindcss.com" not in page_html and 'href="Static/tailwind.css"' in page_html, p
        # engine awan.9: no Tailwind script from cdnjs, nothing downloaded, no W3.CSS
        head = page_html.split("</head>")[0]
        assert "cdnjs" not in page_html and "<script src=" not in head, p
    assert not os.path.exists(os.path.join(out, "Static", "w3.css"))
    # script text stays text in the page
    page = [f for f in os.listdir(out) if "Mohammed" in f][0]
    html = open(os.path.join(out, page), encoding="utf-8").read()
    assert "فيديو جولة داخل المستودع" in html
    assert "<script>alert('awan')</script>" not in html and "&lt;script&gt;" in html
    # export (0.1.16): the chat's zip opens on its own, every local link of its page has its file
    import re
    import zipfile
    from awan_chat_archiver import export
    chats = {c.name: c for c in export.list_chats(out)}
    assert {"Real Estate Office", "Mohammed", "* Office: A/B? *"} <= set(chats)
    res = export.export(out, "Output", [chats["Real Estate Office"], chats["Mohammed"]], str(tmp_path / "Exports"))
    assert [r.status for r in res] == ["done", "done"] and res[1].missing == 1 and res[0].missing == 0
    for r in res:
        dest = str(tmp_path / "x" / os.path.basename(r.path))
        zipfile.ZipFile(r.path).extractall(dest)
        top = os.path.join(dest, os.listdir(dest)[0])
        page = [f for f in os.listdir(top) if f.endswith(".html")][0]
        text = open(os.path.join(top, page), encoding="utf-8").read()
        # links after <base href> (engine after #274) resolve from its folder, as in a browser
        base = re.search(r'<base\s+href="([^"]*)"', text)
        head, tail = (text[:base.start()], text[base.end():]) if base else (text, "")
        pre = base.group(1) if base else ""
        links = [("", lk) for lk in re.findall(r'(?:href|src)="([^"#][^"]*)"', head)]
        links += [(pre, lk) for lk in re.findall(r'(?:href|src)="([^"#][^"]*)"', tail)]
        links = [(p_, lk) for p_, lk in links if "://" not in lk and not lk.endswith(".html")]
        assert links and all(os.path.exists(os.path.join(top, p_ + lk)) for p_, lk in links), links
    assert "contract.pdf" in " ".join(zipfile.ZipFile(res[0].path).namelist())
    assert not any("VID-" in n for n in zipfile.ZipFile(res[0].path).namelist())      # another chat's video
    report = [n for n in zipfile.ZipFile(res[1].path).namelist() if n.endswith("Missing media.txt")][0]
    assert "1. 2023-11-14 22:23 · Mohammed" in zipfile.ZipFile(res[1].path).read(report).decode("utf-8")


def test_previous_archive_is_moved_and_kept(backup, tmp_path):
    _, folder = backup
    out = str(tmp_path / "Output")
    o1, _ = run(folder, out)
    assert o1.ok, o1.error
    marker = os.path.join(out, "Awan", "marker.txt")
    open(marker, "w").write("first run")
    o2, _ = run(folder, out)
    assert o2.ok, o2.error
    prev = os.path.join(str(tmp_path), "_Previous", "Output", "Run-01")
    assert os.path.isfile(os.path.join(prev, "Awan", "marker.txt"))
    assert not os.path.exists(marker)


def test_wrong_key_changes_nothing(backup, tmp_path):
    zpath, _ = backup
    out = str(tmp_path / "Output")
    o1, _ = run(zpath, out)
    assert o1.ok
    before = sorted(os.listdir(out))
    o2, _ = run(zpath, out, key="f" * 64)
    assert not o2.ok and "key" in o2.error.lower()
    assert sorted(os.listdir(out)) == before
    assert not os.path.exists(os.path.join(str(tmp_path), "_Previous"))
    assert not [n for n in os.listdir(str(tmp_path)) if n.startswith(".awan_staging")]


def test_failed_verification_rolls_back(backup, tmp_path, monkeypatch):
    zpath, _ = backup
    out = str(tmp_path / "Output")
    o1, _ = run(zpath, out)
    assert o1.ok
    open(os.path.join(out, "Awan", "marker.txt"), "w").write("first")
    first_log = open(os.path.join(out, "Awan", "Logs", "run.log"), encoding="utf-8").read()
    real = verify.verify

    def broken(*a, **k):
        r = real(*a, **k)
        r.counts["MISSING"] += 1
        return r
    monkeypatch.setattr(verify, "verify", broken)
    o2, _ = run(zpath, out)
    assert not o2.ok and o2.failed
    assert os.path.isfile(os.path.join(out, "Awan", "marker.txt"))            # previous is back
    # the previous archive's log is untouched; the failed run's log has the whole story
    assert open(os.path.join(out, "Awan", "Logs", "run.log"), encoding="utf-8").read() == first_log
    failed_log = open(os.path.join(o2.failed, "Awan", "Logs", "run.log"), encoding="utf-8").read()
    assert "Previous archive moved back" in failed_log
    assert os.path.isdir(os.path.join(str(tmp_path), "_Failed", "Output", "Run-01"))
    assert not os.path.exists(os.path.join(str(tmp_path), "_Previous", "Output", "Run-01"))


def test_index_is_completed_from_the_database(backup, tmp_path, monkeypatch):
    """The engine before 0.14.0 wrote chats of the same name to one JSON file, so all but the last were
    left out of the search index while their pages were fine. Simulated by removing one chat's JSON file:
    its text messages are taken from the database, and a search finds them and opens their page."""
    zpath, _ = backup
    real = search.build
    dropped = {}

    def build(archive_dir, json_dir, *a, **k):
        for f in sorted(os.listdir(json_dir)):
            data = json.load(open(os.path.join(json_dir, f), encoding="utf-8"))
            texts = [search._message_text(m) for c in data.values() for m in (c.get("messages") or {}).values()
                     if m.get("message_type") == 0 and not m.get("media")]
            if len(data) == 1 and any(texts):
                dropped.update(jid=next(iter(data)), name=next(iter(data.values())).get("name"),
                               texts=[t for t in texts if t])
                os.remove(os.path.join(json_dir, f))
                break
        return real(archive_dir, json_dir, *a, **k)

    full = str(tmp_path / "Full")
    o_full, _ = run(zpath, full)
    monkeypatch.setattr(search, "build", build)
    out = str(tmp_path / "Output")
    o, _ = run(zpath, out)
    assert o.ok, o.error
    assert dropped and o.index_added == len(dropped["texts"]) > 0
    assert o.indexed == o_full.indexed                     # the index is as complete as with the whole JSON
    rows, _ = search.search([("Test", out)], dropped["texts"][0])
    hit = [r for r in rows if r["chat"] == dropped["jid"]]
    assert hit and hit[0]["page"] and hit[0]["chat_name"] == dropped["name"]     # from its page's title
    assert search.open_target(out, hit[0]["page"], hit[0]["key_id"])
    summary = open(os.path.join(out, "Awan", "Reports", "summary.txt"), encoding="utf-8").read()
    assert f"Search index: {o.index_added} messages added from the database" in summary
    info = json.load(open(os.path.join(out, "Awan", "archive.json"), encoding="utf-8"))
    assert info["index_added_from_database"] == o.index_added
    log = open(os.path.join(out, "Awan", "Logs", "run.log"), encoding="utf-8").read()
    assert "were added from the database" in log


def test_hidden_excluded_is_a_filter(backup, tmp_path):
    zpath, _ = backup
    out = str(tmp_path / "Output")
    o, _ = run(zpath, out, include_hidden=False)
    assert o.ok, o.error
    assert o.verify.counts["EXCLUDED"] == 1
    assert ("hidden", "") in o.filters
    assert "FILTERED ARCHIVE" in open(os.path.join(out, "Awan", "Reports", "summary.txt"), encoding="utf-8").read()


def test_number_filter(backup, tmp_path):
    zpath, _ = backup
    out = str(tmp_path / "Output")
    o, _ = run(zpath, out, include_numbers="15550100001")
    assert o.ok, o.error
    assert o.verify.counts["EXCLUDED"] >= 4
    pages = [f for f in os.listdir(out) if f.endswith(".html")]
    assert any("Sara" in p for p in pages) and not any("Mohammed" in p for p in pages)


def test_date_filter(backup, tmp_path):
    zpath, _ = backup
    out = str(tmp_path / "Output")
    o, _ = run(zpath, out, date_filter=True, date_from="2030-01-01")
    assert o.ok, o.error
    assert o.verify.counts["EXCLUDED"] == 7          # every chat of the invented backup
    o2, _ = run(zpath, str(tmp_path / "Output2"), date_filter=True, date_from="2023-01-01", date_to="2023-12-31")
    assert o2.ok and o2.verify.counts["EXCLUDED"] == 0


def test_unfinished_output_is_refused(backup, tmp_path):
    # the output of a run that failed (Awan folder, no archive.json) is not taken for a previous archive
    zpath, _ = backup
    out = tmp_path / "Output"
    (out / "Awan" / "Logs").mkdir(parents=True)
    (out / "WhatsApp").mkdir()
    (out / "chat.html").write_text("x", encoding="utf-8")
    o, _ev = run(zpath, str(out))
    assert not o.ok and "did not succeed" in o.error
    assert sorted(os.listdir(out)) == ["Awan", "WhatsApp", "chat.html"]
    assert not (tmp_path / "_Previous").exists() and not (tmp_path / "_Failed").exists()


def test_move_is_retried(tmp_path, monkeypatch):
    # right after a run, a scanner may hold a file for a moment: the move is tried again
    src, dst = tmp_path / "a", tmp_path / "b"
    src.mkdir()
    real, calls = os.rename, []

    def flaky(a, b):
        calls.append(1)
        if len(calls) < 3:
            raise PermissionError(13, "Access is denied")
        real(a, b)
    monkeypatch.setattr(pipeline.os, "rename", flaky)
    p = pipeline.Pipeline(None, lambda *a, **k: None)
    assert p._move_with_retries(str(src), str(dst), waits=(0, 0, 0))
    assert dst.is_dir() and len(calls) == 3
    calls.clear()
    monkeypatch.setattr(pipeline.os, "rename", lambda a, b: (_ for _ in ()).throw(PermissionError(13, "denied")))
    assert not p._move_with_retries(str(dst), str(src), waits=(0, 0))


def test_space_counts_the_separate_media_copy():
    src = sources.Source("x.zip", "zip", "", 10 * 1024 ** 3, 1, True, db_size=100 * 1024 ** 2)
    assert sources.needed_space(src, True) - sources.needed_space(src, False) == 10 * 1024 ** 3 - 100 * 1024 ** 2


@pytest.mark.skipif(not os.path.isdir("/proc/self/fd"), reason="needs /proc to list open files")
def test_no_file_of_ours_open_in_output_when_rolling_back(backup, tmp_path, monkeypatch):
    # Windows refuses to move a folder while any file in it is open. On the first real run the failed
    # output could not be moved because this program still held the message database open.
    zpath, _ = backup
    out = str(tmp_path / "Output")

    class FailedEngine:
        def poll(self):
            return 70

    monkeypatch.setattr(pipeline.engine, "start", lambda *a, **k: FailedEngine())
    seen = []
    real = pipeline.Pipeline._move_with_retries

    def check(self, src, dst, **kw):
        for fd in os.listdir("/proc/self/fd"):
            try:
                target = os.readlink(f"/proc/self/fd/{fd}")
            except OSError:
                continue
            if target.startswith(src + os.sep):
                seen.append(target)
        return real(self, src, dst, waits=())
    monkeypatch.setattr(pipeline.Pipeline, "_move_with_retries", check)
    o, _ev = run(zpath, out)
    assert not o.ok and "code 70" in o.error
    assert seen == []
    assert o.failed and os.path.isdir(o.failed) and not os.path.exists(out)


@pytest.mark.parametrize("opts", [{"embed_exif": True}, {"rename_media": True},
                                  {"separate_media": True},
                                  {"separate_media": True, "embed_exif": True, "rename_media": True}])
def test_media_options_run(backup, tmp_path, opts):
    # every media option in Settings must give a verified archive (engine fixes 5 and 6)
    zpath, _ = backup
    o, _ev = run(zpath, str(tmp_path / "Output"), **opts)
    assert o.ok, o.error
    if opts.get("separate_media"):
        assert os.path.isdir(os.path.join(str(tmp_path / "Output"), "WhatsApp", "separated"))


def test_archive_needs_no_internet(backup, tmp_path, monkeypatch):
    """Omar (2026-12-16): the program must not stop because of the network, whatever happens to a
    site. Every proxy points at a closed port, so any download the engine tries (Tailwind from
    cdnjs, W3.CSS from w3schools, or anything a future engine adds) fails, and so does this test."""
    for var in ("HTTP_PROXY", "HTTPS_PROXY", "http_proxy", "https_proxy", "ALL_PROXY", "all_proxy"):
        monkeypatch.setenv(var, "http://127.0.0.1:9")
    for var in ("NO_PROXY", "no_proxy"):
        monkeypatch.delenv(var, raising=False)
    out = str(tmp_path / "Output")
    o, _events = run(backup[0], out)
    assert o.ok, o.error
    assert sorted(os.listdir(os.path.join(out, "Static"))) == ["tailwind.css"]
