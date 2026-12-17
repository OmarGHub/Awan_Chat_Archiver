"""Nothing that names the user leaves in text meant for the public (0.1.25, from the repository
session's review): "Copy run details" hides the Windows user folders, and the privacy check stops
any path on a drive letter."""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "src"))
sys.path.insert(0, os.path.join(HERE, "..", "tools"))

from awan_chat_archiver.config import hide_user_paths  # noqa: E402
import privacy_check  # noqa: E402

C, E = "C" + ":", "E" + ":"     # drive letters built here, so the privacy check does not stop this file
ENV = {"USERPROFILE": C + r"\Users\Sample Name", "APPDATA": C + r"\Users\Sample Name\AppData\Roaming",
       "LOCALAPPDATA": C + r"\Users\Sample Name\AppData\Local",
       "TEMP": C + r"\Users\Sample Name\AppData\Local\Temp"}


def test_user_folders_are_hidden():
    text = "\n".join([
        "Error: Unexpected error. OSError: [Errno 28] " + C.lower() + r"\users\sample name\Documents\Out\x.html",
        "Log: " + C + r"\Users\Sample Name\AppData\Local\Awan\Awan_Chat_Archiver\Logs\run.log",
        "Temp: " + C + r"\Users\Sample Name\AppData\Local\Temp\a.tmp",
        "Settings: " + C + "/Users/Sample Name/AppData/Roaming/Awan",
        "Home: " + C + r"\Users\Sample Name",
        "Output left in place: " + E + r"\WA-Export\Output",
        "Other user: " + C + r"\Users\Sample Names\x"])
    out = hide_user_paths(text, ENV)
    assert "Sample Name\\" not in out and "Sample Name/" not in out
    assert r"%USERPROFILE%\Documents\Out\x.html" in out
    assert r"%LOCALAPPDATA%\Awan\Awan_Chat_Archiver\Logs\run.log" in out
    assert r"%TEMP%\a.tmp" in out and "%APPDATA%/Awan" in out and "Home: %USERPROFILE%" in out
    assert E + r"\WA-Export\Output" in out              # outside the user's folder: as it is
    assert C + r"\Users\Sample Names\x" in out          # a longer name is someone else's folder


def test_no_environment_changes_nothing():
    assert hide_user_paths("Log: " + E + r"\x\run.log", {}) == "Log: " + E + r"\x\run.log"


def test_drive_paths_are_found(tmp_path):
    (tmp_path / "a.py").write_text('DEFAULT = r"' + E + '\\WA-Export\\Output"\n# ' + C + '\\Program Files\\Awan\n',
                                   encoding="utf-8")
    (tmp_path / "b.md").write_text("Installed in `" + C + "\\Windows\\System32` or `%LOCALAPPDATA%\\Programs`.\n",
                                   encoding="utf-8")
    assert privacy_check.scan(str(tmp_path)) == ["a.py:1: drive path"]


def test_kit_source_is_clean():
    assert privacy_check.scan(os.path.join(HERE, "..")) == []


def test_built_program_check(tmp_path):
    """pip writes the local wheel's folder into direct_url.json (seen in the published 0.1.27 files):
    the build removes it, and the check of the built program stops it if it stays."""
    app = tmp_path / "Awan_Chat_Archiver" / "_internal"
    meta = app / "whatsapp_chat_exporter-1.0.dist-info"
    meta.mkdir(parents=True)
    build = E + r"\Awan\Archiver_Build"
    (meta / "direct_url.json").write_text('{"url": "file:///' + build.replace("\\", "/") + '/wheels/x.whl"}',
                                          encoding="utf-8")
    # upstream's README in the metadata, with its own example paths: not flagged
    (meta / "METADATA").write_text("Name: x\nC" + ":\\Users\\[Username]\\AppData\n", encoding="utf-8")
    (app / "notes.txt").write_text("built in " + build + "\\dist\n", encoding="utf-8")
    (app / "clean.txt").write_text("nothing here\n", encoding="utf-8")
    found = privacy_check.scan_built(str(tmp_path), [build])
    assert sorted(f.split(":")[0].replace(os.sep, "/").split("/")[-1] for f in found) == ["direct_url.json", "notes.txt"]
    (meta / "direct_url.json").unlink()
    (app / "notes.txt").unlink()
    assert privacy_check.scan_built(str(tmp_path), [build]) == []
