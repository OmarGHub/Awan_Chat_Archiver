"""Stops a kit or handoff that holds private data. Prints English only.

Looks in every text file for: mobile numbers (Saudi and other common forms), Windows user folders
with a real name, any other path on a drive letter (a folder on someone's computer; only Windows
and Program Files pass), e-mail addresses other than GitHub's noreply form, and a 64-digit hex key
other than the invented test key. The invented test numbers (+1 555 01xx) and key are allowed.
Usage: python tools/privacy_check.py <folder>

A built program (--built, run by build/build.py before the zip and setup file are made) is mostly
other people's files, so there it looks for what the build machine could leave behind: its own
folders (source, build folder, Python, the user's home), with back or forward slashes or as a file:///
URL, in every text file and in every file of a package's metadata (*.dist-info, where pip writes
direct_url.json with the local wheel's folder); and any file:// URL in that metadata. Upstream
text there (a README with example paths and keys) is not flagged.
Usage: python tools/privacy_check.py --built <program folder> <machine folder> [<machine folder> ...]
"""
import os
import re
import sys

VERSION = "1.2.0"

TEST_KEY = "0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef"
RULES = [
    ("mobile number", re.compile(r"(?<!\d)(?:\+?966|00966|0)?5\d{8}(?!\d)")),
    ("user folder", re.compile(r"[A-Za-z]:\\Users\\(?!<|%|Public\\|Default\\)[^\\\s\"']+", re.I)),
    ("drive path", re.compile(r"(?<![\w])[A-Za-z]:(?:\\{1,2}|/)(?!(?:Windows|Program Files(?: \(x86\))?)(?:\\|/|\b))"
                              r"(?!Users\\)[A-Za-z0-9_]", re.I)),
    ("e-mail address", re.compile(r"[\w.+-]+@(?!users\.noreply\.github\.com)[\w-]+(?:\.[\w-]+)*\.(?!dll\b)[A-Za-z]{2,}\b")),
    ("64-digit key", re.compile(r"(?<![0-9a-fA-F])[0-9a-fA-F]{64}(?![0-9a-fA-F])")),
]
SKIP_DIRS = {".venv", "dist", "work", "output", "__pycache__", ".git", "licenses"}
TEXT = (".py", ".md", ".txt", ".bat", ".iss", ".spec", ".po", ".pot", ".json", ".csv", ".html", ".yml", ".cfg", ".toml")
ALLOWED_FILES = {"LICENSE"}


def scan(root):
    found = []
    for dp, dn, fn in os.walk(root):
        dn[:] = [d for d in dn if d not in SKIP_DIRS]
        for f in fn:
            if f in ALLOWED_FILES or not f.lower().endswith(TEXT):
                continue
            p = os.path.join(dp, f)
            try:
                text = open(p, encoding="utf-8").read()
            except (UnicodeDecodeError, OSError):
                continue
            for name, rx in RULES:
                for m in rx.finditer(text):
                    v = m.group(0)
                    if name == "64-digit key" and v.lower() in (TEST_KEY, "0" * 64, "f" * 64):
                        continue
                    if name == "64-digit key":
                        ls = text.rfind("\n", 0, m.start()) + 1
                        le = text.find("\n", m.end())
                        if "sha" in text[ls:le if le >= 0 else None].lower():
                            continue      # a published SHA-256 checksum, not a key
                    line = text.count("\n", 0, m.start()) + 1
                    found.append(f"{os.path.relpath(p, root)}:{line}: {name}")
    return found


def _norm(t):
    return t.replace("\\\\", "/").replace("\\", "/").lower()


def scan_built(root, machine_folders):
    """Findings in a built program folder: a folder of the build machine in any text file or package
    metadata file, and any file:// URL in package metadata."""
    needles = sorted({_norm(f).rstrip("/") for f in machine_folders if f and len(f.strip("\\/")) > 3}, key=len,
                     reverse=True)
    found = []
    for dp, dn, fn in os.walk(root):
        dn[:] = [d for d in dn if d != "__pycache__"]
        meta = dp.endswith(".dist-info")
        for f in fn:
            p = os.path.join(dp, f)
            if not (f.lower().endswith(TEXT) or meta):
                continue
            try:
                text = open(p, encoding="utf-8").read()
            except (UnicodeDecodeError, OSError):
                continue
            low = _norm(text)
            hits = [low.find(n) for n in needles if n in low]
            if meta and "file://" in low:
                hits.append(low.find("file://"))
            if hits:
                found.append(f"{os.path.relpath(p, root)}:{low.count(chr(10), 0, min(hits)) + 1}: "
                             "folder of the build machine")
    return found


def main():
    if len(sys.argv) > 2 and sys.argv[1] == "--built":
        found = scan_built(sys.argv[2], sys.argv[3:])
        for x in found:
            print("PRIVATE DATA? " + x)
        print(f"Privacy check of the built program: {len(found)} finding(s)")
        return 1 if found else 0
    root = sys.argv[1] if len(sys.argv) > 1 else "."
    found = scan(root)
    for x in found:
        print("PRIVATE DATA? " + x)
    print(f"Privacy check: {len(found)} finding(s)")
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main())
