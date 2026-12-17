"""Text normalization for search, so that common Arabic spelling variants find each other.

  - hamza forms of alef (أ إ آ ٱ) -> ا ; alef maqsura ى -> ي ; taa marbuta ة -> ه ; ؤ -> و ; ئ -> ي
  - diacritics (tashkeel, U+064B..U+065F, U+0670) and tatweel (U+0640) removed
  - Latin letters lower-cased; other characters kept
normalize_map() also returns, for every character of the result, its position in the original text,
so matches can be highlighted in the original wording.
"""
VERSION = "1.0.0"

_MAP = {"أ": "ا", "إ": "ا", "آ": "ا", "ٱ": "ا", "ى": "ي", "ة": "ه", "ؤ": "و", "ئ": "ي"}
_PREFIXES = ("وال", "بال", "فال", "كال", "لل", "ال")


def _drop(ch):
    o = ord(ch)
    return 0x064B <= o <= 0x065F or o == 0x0670 or o == 0x0640 or 0x200B <= o <= 0x200F


def normalize_map(text):
    out, pos = [], []
    for i, ch in enumerate(text or ""):
        if _drop(ch):
            continue
        out.append(_MAP.get(ch, ch).lower())
        pos.append(i)
    return "".join(out), pos


def normalize(text):
    return normalize_map(text)[0]


def is_arabic_word(w):
    return any("؀" <= c <= "ۿ" for c in w)


def variants(word):
    """The word plus its form without a leading article (and its prefixes), for Arabic words."""
    out = [word]
    if is_arabic_word(word):
        for p in _PREFIXES:
            if word.startswith(p) and len(word) - len(p) >= 2:
                out.append(word[len(p):])
                break
    return out


def index_text(text):
    """What goes into the full-text index for one message."""
    norm = normalize(text)
    extra = []
    for w in norm.split():
        v = variants(w.strip(".,!?؟،؛:()[]{}\"'«»"))
        extra.extend(v[1:])
    return norm + ("\n" + " ".join(extra) if extra else "")
