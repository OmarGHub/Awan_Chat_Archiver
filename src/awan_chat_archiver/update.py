"""Updates: the latest release on the program's GitHub page, and its file, checked before use.

Nothing here runs unless the user asks: the "Check for updates" button in About, or the two settings
(both off by default): check at start, and with it, download the new version's file.

What is sent: one request for the latest release (and, to download, one for its file), with a User-
Agent naming the program, which GitHub's API requires. Nothing from the program goes with it: no
version, language or id.

The file is the setup program when this copy was installed (its uninstaller sits beside it), else the
zip. It is saved under <local>/Updates, compared with the SHA-256 that GitHub records for it (or the
one written in the release notes), and kept only if they match; otherwise it is deleted. Installing
stays with the user.
"""
import hashlib
import json
import os
import re
import sys
import urllib.request

from . import config

VERSION = "1.0.0"

REPO = "OmarGHub/Awan_Chat_Archiver"
API = f"https://api.github.com/repos/{REPO}/releases/latest"
RELEASES = f"https://github.com/{REPO}/releases"
AGENT = "Awan-Chat-Archiver"
TIMEOUT = 8                      # seconds: without internet the check gives up quietly


class UpdateError(Exception):
    pass


class VerifyError(UpdateError):
    """The downloaded file does not match its SHA-256 (it was deleted)."""


class NoDigestError(UpdateError):
    """The release gives no SHA-256 for the file, so it is not downloaded."""


def parse_version(text):
    """(0, 1, 27) from "v0.1.27" or "0.1.27"; () if it has no number."""
    m = re.match(r"\s*v?(\d+(?:\.\d+)*)", text or "")
    return tuple(int(x) for x in m.group(1).split(".")) if m else ()


def is_newer(remote, local):
    r, l = parse_version(remote), parse_version(local)
    return bool(r) and r > l


def _get(url, timeout=TIMEOUT):
    req = urllib.request.Request(url, headers={"User-Agent": AGENT, "Accept": "application/vnd.github+json"})
    return urllib.request.urlopen(req, timeout=timeout)


def latest(url=None, timeout=TIMEOUT):
    """The latest release: {"version", "page", "assets": {name: {"url", "size", "sha256"}}}."""
    try:
        with _get(url or API, timeout) as r:
            data = json.loads(r.read().decode("utf-8"))
    except Exception as e:                    # no internet, a proxy, GitHub down: the caller stays quiet
        raise UpdateError(str(e)) from e
    tag = data.get("tag_name") or ""
    if not parse_version(tag):
        raise UpdateError(f"no version in the latest release's tag: {tag!r}")
    body = data.get("body") or ""
    assets = {}
    for a in data.get("assets") or []:
        name = a.get("name") or ""
        digest = (a.get("digest") or "").lower()
        sha = digest[7:] if digest.startswith("sha256:") and len(digest) == 71 else _sha_in_notes(body, name)
        assets[name] = {"url": a.get("browser_download_url") or "", "size": a.get("size") or 0, "sha256": sha}
    return {"version": ".".join(map(str, parse_version(tag))), "page": data.get("html_url") or RELEASES,
            "assets": assets}


def _sha_in_notes(body, name):
    """The SHA-256 written next to a file's name in the release notes (same line, or the next lines)."""
    if not name:
        return None
    lines = body.splitlines()
    for i, ln in enumerate(lines):
        if name in ln:
            for near in lines[i:i + 4]:
                m = re.search(r"\b[0-9a-fA-F]{64}\b", near)
                if m:
                    return m.group(0).lower()
    return None


def installed(exe=None):
    """True if this copy was installed with the setup program (its uninstaller is beside the exe)."""
    folder = os.path.dirname(exe or sys.executable)
    return any(n.lower().startswith("unins") and n.lower().endswith(".exe") for n in os.listdir(folder))


def asset_name(version, setup):
    return f"Awan_Chat_Archiver_Setup_{version}.exe" if setup else f"Awan_Chat_Archiver_{version}.zip"


def updates_dir():
    return os.path.join(config.local_dir(), "Updates")


def downloaded(info, setup, folder=None):
    """The path of this release's file if it was downloaded and checked before, else None."""
    p = os.path.join(folder or updates_dir(), asset_name(info["version"], setup))
    return p if os.path.isfile(p) else None


def download(info, setup, progress=None, cancelled=lambda: False, folder=None, timeout=30):
    """Download the release's file for this copy and check it. Returns its path. Raises VerifyError if
    it does not match (the file is deleted), UpdateError if it cannot be checked or fetched, and
    InterruptedError if cancelled. Only this file is kept in the folder."""
    name = asset_name(info["version"], setup)
    a = info["assets"].get(name)
    if not a or not a["url"]:
        raise UpdateError(f"{name} is not in the release")
    if not a["sha256"]:
        raise NoDigestError(f"no SHA-256 for {name} on the release page")
    folder = folder or updates_dir()
    os.makedirs(folder, exist_ok=True)
    final = os.path.join(folder, name)
    part = final + ".partial"
    h = hashlib.sha256()
    done = 0
    try:
        with _get(a["url"], timeout) as r, open(part, "wb") as out:
            total = int(r.headers.get("Content-Length") or a["size"] or 0)
            while True:
                if cancelled():
                    raise InterruptedError
                chunk = r.read(1 << 16)
                if not chunk:
                    break
                out.write(chunk)
                h.update(chunk)
                done += len(chunk)
                if progress:
                    progress(done, total)
    except (InterruptedError, VerifyError):
        _remove(part)
        raise
    except Exception as e:
        _remove(part)
        raise UpdateError(str(e)) from e
    if h.hexdigest() != a["sha256"]:
        _remove(part)
        raise VerifyError(f"{name}: SHA-256 {h.hexdigest()} does not match {a['sha256']}")
    os.replace(part, final)
    for n in os.listdir(folder):              # older versions' files
        if n != name:
            _remove(os.path.join(folder, n))
    return final


def _remove(path):
    try:
        os.remove(path)
    except OSError:
        pass
