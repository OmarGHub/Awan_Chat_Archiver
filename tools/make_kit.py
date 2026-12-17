"""Makes Awan_Chat_Archiver_Build_Kit_<version>.zip (top folder Archiver_Build) from this folder,
after the translations, the tests and the privacy check pass. Prints English only.
Usage: python tools/make_kit.py <out_dir> [--no-tests]
"""
import os
import subprocess
import sys
import zipfile

VERSION = "1.0.0"

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SKIP_DIRS = {".venv", "dist", "work", "output", "__pycache__", ".git", ".pytest_cache"}
SKIP_FILES = {"_build_info.py"}


def version():
    ns = {}
    exec(open(os.path.join(ROOT, "src", "awan_chat_archiver", "__init__.py"), encoding="utf-8").read(), ns)
    return ns["APP_VERSION"]


def check(cmd):
    print("> " + " ".join(cmd), flush=True)
    if subprocess.run(cmd, cwd=ROOT).returncode != 0:
        sys.exit("STOPPED")


def main():
    out = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else ".")
    check([sys.executable, "tools/make_po.py"])
    if "--no-tests" not in sys.argv:
        check([sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", "tests"])
    check([sys.executable, "tools/privacy_check.py", "."])
    ver = version()
    path = os.path.join(out, f"Awan_Chat_Archiver_Build_Kit_{ver}.zip")
    if os.path.exists(path):
        os.remove(path)
    n = 0
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        for dp, dn, fn in os.walk(ROOT):
            dn[:] = sorted(d for d in dn if d not in SKIP_DIRS)
            for f in sorted(fn):
                if f in SKIP_FILES or f.endswith(".pyc"):
                    continue
                full = os.path.join(dp, f)
                z.write(full, os.path.join("Archiver_Build", os.path.relpath(full, ROOT)))
                n += 1
    print(f"{path}: {n} files")


if __name__ == "__main__":
    main()
