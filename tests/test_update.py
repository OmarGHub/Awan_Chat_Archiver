"""Updates (0.1.28): nothing is asked of GitHub unless the user turns it on or presses the button; the
new version's file is kept only when its SHA-256 matches the release's; downloading by itself only
with checking by itself. A local server plays GitHub's release API."""
import hashlib
import json
import os
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "src"))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from awan_chat_archiver import update  # noqa: E402

SETUP = b"MZ invented setup program " * 4000
ZIP = b"PK invented zip " * 3000


class GitHub:
    """A release API and its files on 127.0.0.1; counts the requests."""

    def __init__(self, tag="v9.9.9", digest=True, notes_sha=False, bad=False):
        self.requests = []
        gh = self

        class H(BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def do_GET(self):
                gh.requests.append(self.path)
                if self.path == "/latest":
                    body = json.dumps(gh.release()).encode()
                elif self.path.startswith("/files/"):
                    body = gh.files[self.path[7:]]
                else:
                    self.send_error(404)
                    return
                self.send_response(200)
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

        self.server = ThreadingHTTPServer(("127.0.0.1", 0), H)
        self.url = f"http://127.0.0.1:{self.server.server_port}"
        v = tag.lstrip("v")
        self.files = {f"Awan_Chat_Archiver_Setup_{v}.exe": SETUP, f"Awan_Chat_Archiver_{v}.zip": ZIP}
        self.tag, self.digest, self.notes_sha, self.bad = tag, digest, notes_sha, bad
        threading.Thread(target=self.server.serve_forever, daemon=True).start()

    def release(self):
        notes = "## Files\n"
        assets = []
        for name, data in self.files.items():
            sha = hashlib.sha256(data).hexdigest()
            if self.bad:
                sha = "0" * 64
            if self.notes_sha:
                notes += f"- `{name}`\n  SHA-256: `{sha}`\n"
            assets.append({"name": name, "size": len(data), "browser_download_url": f"{self.url}/files/{name}",
                           "digest": f"sha256:{sha}" if self.digest else None})
        return {"tag_name": self.tag, "html_url": f"{self.url}/release", "body": notes, "assets": assets}

    def close(self):
        self.server.shutdown()


@pytest.fixture
def gh(monkeypatch):
    g = GitHub()
    monkeypatch.setattr(update, "API", g.url + "/latest")
    yield g
    g.close()


def test_versions():
    assert update.parse_version("v0.1.27") == (0, 1, 27)
    assert update.is_newer("v0.1.28", "0.1.27") and not update.is_newer("v0.1.27", "0.1.27")
    assert not update.is_newer("v0.1.27", "0.1.30")          # Omar's test builds carry higher numbers
    assert not update.is_newer("latest", "0.1.27")


def test_latest_and_download(gh, tmp_path):
    info = update.latest(gh.url + "/latest")
    assert info["version"] == "9.9.9"
    a = info["assets"]["Awan_Chat_Archiver_Setup_9.9.9.exe"]
    assert a["sha256"] == hashlib.sha256(SETUP).hexdigest()
    old = tmp_path / "Awan_Chat_Archiver_Setup_0.1.20.exe"
    old.write_bytes(b"old")
    seen = []
    path = update.download(info, True, lambda d, t: seen.append((d, t)), folder=str(tmp_path))
    assert open(path, "rb").read() == SETUP and seen[-1] == (len(SETUP), len(SETUP))
    assert os.listdir(tmp_path) == [os.path.basename(path)]          # only the newest file is kept
    assert update.downloaded(info, True, str(tmp_path)) == path
    zpath = update.download(info, False, folder=str(tmp_path))       # a copy that runs without installing
    assert zpath.endswith("Awan_Chat_Archiver_9.9.9.zip")


def test_sha_from_the_release_notes(monkeypatch, tmp_path):
    g = GitHub(digest=False, notes_sha=True)
    try:
        info = update.latest(g.url + "/latest")
        assert info["assets"]["Awan_Chat_Archiver_9.9.9.zip"]["sha256"] == hashlib.sha256(ZIP).hexdigest()
        assert update.download(info, False, folder=str(tmp_path))
    finally:
        g.close()


def test_mismatch_is_deleted_and_missing_sha_is_not_downloaded(tmp_path):
    g = GitHub(bad=True)
    try:
        info = update.latest(g.url + "/latest")
        with pytest.raises(update.VerifyError):
            update.download(info, True, folder=str(tmp_path))
        assert os.listdir(tmp_path) == []
    finally:
        g.close()
    g = GitHub(digest=False)
    try:
        info = update.latest(g.url + "/latest")
        with pytest.raises(update.NoDigestError):
            update.download(info, True, folder=str(tmp_path))
        assert not [r for r in g.requests if r.startswith("/files/")]    # not even fetched
    finally:
        g.close()


def test_cancel_leaves_nothing(gh, tmp_path):
    info = update.latest(gh.url + "/latest")
    with pytest.raises(InterruptedError):
        update.download(info, True, cancelled=lambda: True, folder=str(tmp_path))
    assert os.listdir(tmp_path) == []


def test_no_internet_is_quiet():
    with pytest.raises(update.UpdateError):
        update.latest("http://127.0.0.1:9/latest", timeout=2)


def test_installed_copy_has_its_uninstaller(tmp_path):
    exe = tmp_path / "Awan_Chat_Archiver.exe"
    exe.write_bytes(b"")
    assert not update.installed(str(exe))
    (tmp_path / "unins000.exe").write_bytes(b"")
    assert update.installed(str(exe))


# ------------------------------------------------------------------ in the window
def _app(tmp_path, monkeypatch):
    for v in ("HOME", "APPDATA", "LOCALAPPDATA"):
        monkeypatch.setenv(v, str(tmp_path / v))
    from PySide6.QtWidgets import QApplication
    return QApplication.instance() or QApplication([])


def _wait(app, cond, seconds=10):
    end = time.time() + seconds
    while time.time() < end and not cond():
        app.processEvents()
        time.sleep(0.02)
    return cond()


def test_settings_download_only_with_check(tmp_path, monkeypatch):
    _app(tmp_path, monkeypatch)
    from awan_chat_archiver import config, i18n
    from awan_chat_archiver.gui.settings_page import SettingsPage
    i18n.set_lang("en")
    s = dict(config.DEFAULTS)
    assert s["update_check"] is False and s["update_download"] is False
    p = SettingsPage(s)
    assert not p.up_check.isChecked() and not p.up_download.isEnabled()
    p.up_check.setChecked(True)
    assert p.up_download.isEnabled()
    p.up_download.setChecked(True)
    assert p._values()["update_download"] is True
    p.up_check.setChecked(False)
    assert not p.up_download.isEnabled() and p._values()["update_download"] is False


def test_window_asks_nothing_unless_turned_on(gh, tmp_path, monkeypatch):
    app = _app(tmp_path, monkeypatch)
    from awan_chat_archiver import config
    from awan_chat_archiver.gui.update_bar import Updater
    u = Updater(dict(config.DEFAULTS))
    u.check_at_start()
    app.processEvents()
    time.sleep(0.3)
    assert gh.requests == []                       # off by default: GitHub is not asked


def test_check_and_download_at_start(gh, tmp_path, monkeypatch):
    app = _app(tmp_path, monkeypatch)
    from awan_chat_archiver import config, i18n
    from awan_chat_archiver.gui.update_bar import UpdateBar, Updater
    i18n.set_lang("en")
    s = dict(config.DEFAULTS, update_check=True)
    u = Updater(s)
    u.setup = True
    bar = UpdateBar(u, None)
    u.check_at_start()
    assert _wait(app, lambda: u.state == "available")
    assert not bar.isHidden() and gh.requests == ["/latest"]     # told, not downloaded
    u.later()
    assert bar.isHidden()

    s["update_download"] = True
    u2 = Updater(s)
    u2.setup = True
    u2.check_at_start()
    assert _wait(app, lambda: u2.state == "ready")
    assert open(u2.path, "rb").read() == SETUP
    u2.set_busy(True)                              # an archive is being made: install waits
    bar2 = UpdateBar(u2, None)
    texts = [bar2.lay.itemAt(i).widget().text() for i in range(bar2.lay.count()) if bar2.lay.itemAt(i).widget()]
    assert "Install after the archive finishes" in texts
    u2.shutdown()
