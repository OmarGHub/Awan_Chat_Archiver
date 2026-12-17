"""Stops a kit or handoff that holds private data. Prints English only.

Looks in every text file for: mobile numbers (Saudi and other common forms), Windows user folders
with a real name, any other path on a drive letter (a folder on someone's computer; only Windows
and Program Files pass), e-mail addresses other than GitHub's noreply form, and a 64-digit hex key
other than the invented test key. The invented test numbers (+1 555 01xx) and key are allowed.
Usage: python tools/privacy_check.py <folder>
"""
import os
import re
import sys

VERSION = "1.1.0"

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


def main():
    root = sys.argv[1] if len(sys.argv) > 1 else "."
    found = scan(root)
    for x in found:
        print("PRIVATE DATA? " + x)
    print(f"Privacy check: {len(found)} finding(s)")
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main())
