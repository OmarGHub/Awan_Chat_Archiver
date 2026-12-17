"""Collect every tr("...") text from src/ and write locale/ar.po (and locale/messages.pot).

Fails (exit 1) if a text has no Arabic translation or a translation is no longer used, so a build
never ships a half-translated window. Prints English only.
Usage: python tools/make_po.py
"""
import ast
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
from ar_translations import AR  # noqa: E402

VERSION = "1.0.0"


def collect():
    found = {}
    for dp, _dn, fn in os.walk(os.path.join(ROOT, "src")):
        for f in sorted(fn):
            if not f.endswith(".py"):
                continue
            p = os.path.join(dp, f)
            for node in ast.walk(ast.parse(open(p, encoding="utf-8").read())):
                if isinstance(node, ast.Call) and getattr(node.func, "id", None) == "tr" and node.args \
                        and isinstance(node.args[0], ast.Constant) and isinstance(node.args[0].value, str):
                    found.setdefault(node.args[0].value, os.path.relpath(p, ROOT).replace(os.sep, "/"))
    return found


def q(s):
    return '"' + s.replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n") + '"'


def main():
    found = collect()
    missing = [s for s in found if s not in AR]
    unused = [s for s in AR if s not in found]
    for s in missing:
        print(f"MISSING translation: {s!r}")
    for s in unused:
        print(f"UNUSED translation: {s!r}")
    head = ('msgid ""\nmsgstr ""\n"Project-Id-Version: Awan Chat Archiver\\n"\n'
            '"Content-Type: text/plain; charset=UTF-8\\n"\n')
    os.makedirs(os.path.join(ROOT, "locale"), exist_ok=True)
    with open(os.path.join(ROOT, "locale", "messages.pot"), "w", encoding="utf-8", newline="\n") as fh:
        fh.write(head + "\n")
        for s, where in found.items():
            fh.write(f"#: {where}\nmsgid {q(s)}\nmsgstr \"\"\n\n")
    with open(os.path.join(ROOT, "locale", "ar.po"), "w", encoding="utf-8", newline="\n") as fh:
        fh.write(head.replace('"Content-Type', '"Language: ar\\n"\n"Content-Type') + "\n")
        for s, where in found.items():
            fh.write(f"#: {where}\nmsgid {q(s)}\nmsgstr {q(AR.get(s, ''))}\n\n")
    print(f"{len(found)} texts, {len(missing)} missing, {len(unused)} unused")
    return 1 if missing or unused else 0


if __name__ == "__main__":
    sys.exit(main())
