"""Builds Awan Chat Archiver for Windows. Run by Build_Exe.bat with the build environment's Python.

  python build/build.py [--build-dir DIR] [--public]      (default build folder: this folder)

Steps (English output only):
  1. Translations: locale/ar.po from tools/ar_translations.py (stops if a text is untranslated)
  2. Build info: src/awan_chat_archiver/_build_info.py (--public hides the version note in the window)
  3. PyInstaller: <build-dir>/dist/Awan_Chat_Archiver
  4. Licenses of every bundled component copied into the program folder (licenses/)
  5. Self-test of the built program
  6. Privacy: pip's direct_url.json files removed (they name the wheel's folder on this computer),
     then tools/privacy_check.py --built over the program folder; any finding stops the build
  7. Output: <build-dir>/output/Awan_Chat_Archiver_<version>.zip, the setup file (if Inno Setup is
     installed) and a .sha256 file next to each
"""
import argparse
import datetime
import hashlib
import importlib.metadata as md
import os
import shutil
import subprocess
import sys
import zipfile

VERSION = "1.4.0"

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
APP = "Awan_Chat_Archiver"
BUILD_ONLY = {"pyinstaller", "pyinstaller-hooks-contrib", "pip", "setuptools", "wheel", "altgraph", "pefile",
              "pywin32-ctypes", "packaging"}


def app_version():
    ns = {}
    with open(os.path.join(ROOT, "src", "awan_chat_archiver", "__init__.py"), encoding="utf-8") as fh:
        exec(fh.read(), ns)
    return ns["APP_VERSION"]


def step(n, text):
    print(f"\n[{n}/7] {text}", flush=True)


def run(cmd, **kw):
    print("  > " + " ".join(cmd), flush=True)
    r = subprocess.run(cmd, **kw)
    if r.returncode != 0:
        sys.exit(f"FAILED (exit code {r.returncode})")
    return r


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    with open(path + ".sha256", "w", encoding="ascii", newline="\n") as fh:
        fh.write(f"{h.hexdigest()}  {os.path.basename(path)}\n")
    return h.hexdigest()


def copy_licenses(dest):
    os.makedirs(dest, exist_ok=True)
    n = 0
    for dist in md.distributions():
        name = (dist.metadata["Name"] or "").strip()
        if not name or name.lower() in BUILD_ONLY:
            continue
        files = [f for f in (dist.files or []) if any(k in f.name.upper() for k in ("LICEN", "COPYING", "NOTICE"))]
        if not files:
            continue
        target = os.path.join(dest, f"{name}-{dist.version}")
        os.makedirs(target, exist_ok=True)
        for f in files:
            src = dist.locate_file(f)
            if os.path.isfile(src):
                shutil.copy2(src, os.path.join(target, os.path.basename(str(f))))
                n += 1
    py_license = os.path.join(sys.base_prefix, "LICENSE.txt")
    if os.path.isfile(py_license):
        os.makedirs(os.path.join(dest, "Python"), exist_ok=True)
        shutil.copy2(py_license, os.path.join(dest, "Python", "LICENSE.txt"))
        n += 1
    return n


def terms_files(folder):
    """The «Before you start» text of terms.py for the setup file's agreement page (UTF-8 with its mark,
    as Inno Setup reads it), and the tick box and hint texts as Inno Setup messages."""
    sys.path.insert(0, os.path.join(ROOT, "src"))
    from awan_chat_archiver import terms
    os.makedirs(folder, exist_ok=True)
    out = {}
    for lang in ("ar", "en"):
        p = os.path.join(folder, f"terms_{lang}.txt")
        with open(p, "wb") as fh:
            fh.write(("\ufeff" + terms.license_text(lang)).encode("utf-8"))
        out[lang] = p
    msgs = os.path.join(folder, "terms_messages.iss")
    with open(msgs, "wb") as fh:
        fh.write(("\ufeff[CustomMessages]\r\n" + "".join(
            f"{lang}.TermsCheck={terms.TEXT[lang]['check']}\r\n{lang}.TermsScroll={terms.TEXT[lang]['scroll']}\r\n"
            for lang in ("ar", "en"))).encode("utf-8"))
    out["msgs"] = msgs
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--build-dir", default=ROOT)
    ap.add_argument("--public", action="store_true", help="public release: no version note in the window")
    a = ap.parse_args()
    ver = app_version()
    bdir = os.path.abspath(a.build_dir)
    dist, work, out = os.path.join(bdir, "dist"), os.path.join(bdir, "work"), os.path.join(bdir, "output")
    print(f"Awan Chat Archiver {ver} - build ({'public' if a.public else 'test'} build)")
    print(f"Source: {ROOT}\nBuild folder: {bdir}")

    step(1, "Translations")
    run([sys.executable, os.path.join(ROOT, "tools", "make_po.py")])

    step(2, "Build info")
    info = os.path.join(ROOT, "src", "awan_chat_archiver", "_build_info.py")
    with open(info, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(f'"""Written by build/build.py."""\nPUBLIC = {bool(a.public)}\n'
                 f'BUILD_DATE = "{datetime.date.today().isoformat()}"\n')

    step(3, "PyInstaller")
    shutil.rmtree(dist, ignore_errors=True)
    run([sys.executable, "-m", "PyInstaller", "--noconfirm", "--clean", "--log-level", "WARN",
         "--distpath", dist, "--workpath", work, os.path.join(ROOT, "build", "awan_chat_archiver.spec")])
    app_dir = os.path.join(dist, APP)

    step(4, "Licenses")
    print(f"  {copy_licenses(os.path.join(app_dir, 'licenses'))} license files copied")

    step(5, "Self-test")
    exe = os.path.join(app_dir, APP + ("_Console.exe" if os.name == "nt" else "_Console"))
    run([exe, "--selftest"])

    step(6, "Privacy")
    removed = 0
    for dp, _d, fn in os.walk(app_dir):
        if "direct_url.json" in fn and dp.endswith(".dist-info"):
            os.remove(os.path.join(dp, "direct_url.json"))      # pip writes the local wheel's path here
            removed += 1
    print(f"  {removed} direct_url.json file(s) removed")
    sys.path.insert(0, os.path.join(ROOT, "tools"))
    import privacy_check
    machine = [ROOT, bdir] + ([os.path.expanduser("~")] if os.name == "nt" else [])   # the venv is in bdir
    found = privacy_check.scan_built(app_dir, machine)
    for x in found:
        print("  PRIVATE DATA? " + x)
    if found:
        sys.exit(f"Build stopped: {len(found)} privacy finding(s) in the program folder. Nothing was zipped.")
    print("  Privacy check of the built program: 0 finding(s)")

    step(7, "Zip and setup file")
    os.makedirs(out, exist_ok=True)
    zpath = os.path.join(out, f"{APP}_{ver}.zip")
    if os.path.exists(zpath):
        os.remove(zpath)
    with zipfile.ZipFile(zpath, "w", zipfile.ZIP_DEFLATED) as z:
        for dirpath, _d, files in os.walk(app_dir):
            for f in files:
                full = os.path.join(dirpath, f)
                z.write(full, os.path.join(APP, os.path.relpath(full, app_dir)))
    print(f"  {zpath}\n  SHA256 {sha256(zpath)}")
    iscc = os.environ.get("AWAN_ISCC", "")
    if iscc and os.path.isfile(iscc):
        setup_name = f"{APP}_Setup_{ver}"
        t = terms_files(os.path.join(work, "terms"))
        cmd = [iscc, "/Q", f"/DAppVer={ver}", f"/DSrcDir={app_dir}", f"/DOutDir={out}", f"/DOutName={setup_name}",
               f"/DTermsAr={t['ar']}", f"/DTermsEn={t['en']}", f"/DTermsMsgs={t['msgs']}"]
        icon = os.path.join(ROOT, "build", "awan.ico")
        if os.path.isfile(icon):
            cmd.append(f"/DIconFile={icon}")
        else:
            print("  WARNING: build/awan.ico not found: the setup file gets the default Inno Setup icon.")
        run(cmd + [os.path.join(ROOT, "build", "setup.iss")])
        setup = os.path.join(out, setup_name + ".exe")
        print(f"  {setup}\n  SHA256 {sha256(setup)}")
    else:
        print("  Inno Setup 6 was not found: only the zip was made. Install it from https://jrsoftware.org "
              "to get the setup file.")
    print("\nDONE")


if __name__ == "__main__":
    main()
