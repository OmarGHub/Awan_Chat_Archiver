"""Awan Demo Backup 1.0.0 - an invented WhatsApp backup for README screenshots and for trying the program.

Everything in it is made up: the people, their numbers (+1 555 01xx, a range kept for fiction), the
messages, the pictures and the document. It reads like an ordinary phone: a few chats in Arabic and
English, two groups, photos with captions, a PDF document and a shared contact card. It has none of
the odd cases of the test backup (tests/make_fake_backup.py): no script text, no missing or orphaned
files, no hidden or deleted messages.

Usage (from the kit's folder, in the build environment: needs wa-crypt-tools and Pillow):

    py tools/make_demo_backup.py <folder>

Writes <folder>/Awan_Demo_WhatsApp_Backup.zip, ready to archive with Awan Chat Archiver, and prints
its path and the 64-digit key. The key is the invented test key, also printed by the program's tests.
"""
import io
import os
import shutil
import sqlite3
import sys
import tempfile
import zipfile
from datetime import datetime, timezone

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "tests"))

from make_fake_backup import KEY, SCHEMA, encrypt  # noqa: E402

VERSION = "1.0.0"
ZIP_NAME = "Awan_Demo_WhatsApp_Backup.zip"

# Invented people; +1 555 01xx numbers are reserved for fiction.
PEOPLE = {
    "sara": ("15550100101", "سارة أحمد"),
    "daniel": ("15550100102", "Daniel Brooks"),
    "lina": ("15550100103", "Lina"),
    "khalid": ("15550100104", "خالد"),
    "noura": ("15550100105", "نورة"),
    "emma": ("15550100106", "Emma Clarke"),
    "lucas": ("15550100107", "Lucas Meyer"),
}
FAMILY = ("120363000000000101", "العائلة")
BOOKS = ("120363000000000102", "Book Club")
PLUMBER_CARD = ("BEGIN:VCARD\nVERSION:3.0\nFN:يوسف - صيانة السباكة\nTEL;type=CELL:+1 555 0100 120\n"
                "END:VCARD")


def utc_ms(day, hour, minute):
    """Milliseconds of a time in November-December 2026, UTC (06:00 UTC is 09:00 in Riyadh)."""
    month, day = (11, day) if day <= 30 else (12, day - 30)
    return int(datetime(2026, month, day, hour, minute, tzinfo=timezone.utc).timestamp() * 1000)


# ----------------------------------------------------------------------------- media
def picture(kind):
    """A flat, made-up picture as JPEG bytes."""
    from PIL import Image, ImageDraw
    w, h = 960, 720
    im = Image.new("RGB", (w, h))
    d = ImageDraw.Draw(im)
    if kind == "beach":
        for y in range(h // 2):                                 # sky
            t = y / (h / 2)
            d.line([(0, y), (w, y)], fill=(int(120 + 100 * t), int(180 + 50 * t), 235))
        d.ellipse([680, 70, 800, 190], fill=(255, 214, 102))
        d.rectangle([0, h // 2, w, int(h * 0.72)], fill=(38, 132, 186))
        for i in range(6):
            y = h // 2 + 22 + i * 26
            d.line([(60 + i * 40, y), (300 + i * 60, y)], fill=(170, 214, 240), width=3)
        d.polygon([(0, int(h * 0.72)), (w, int(h * 0.66)), (w, h), (0, h)], fill=(236, 210, 160))
        d.ellipse([120, 560, 300, 610], fill=(214, 92, 74))          # a towel
    elif kind == "cake":
        d.rectangle([0, 0, w, h], fill=(250, 240, 228))
        d.rectangle([0, 520, w, h], fill=(205, 160, 120))           # table
        d.ellipse([230, 470, 730, 590], fill=(245, 245, 245))       # plate
        d.rectangle([300, 300, 660, 520], fill=(120, 70, 45))
        d.ellipse([300, 270, 660, 340], fill=(250, 226, 232))
        d.rectangle([300, 300, 660, 330], fill=(250, 226, 232))
        for x in (380, 480, 580):
            d.rectangle([x - 6, 200, x + 6, 290], fill=(120, 170, 220))
            d.ellipse([x - 10, 172, x + 10, 204], fill=(255, 190, 60))
    else:                                                           # mountains
        d.rectangle([0, 0, w, h], fill=(196, 222, 240))
        d.polygon([(0, 560), (260, 220), (480, 520), (700, 180), (w, 500), (w, h), (0, h)], fill=(92, 120, 150))
        d.polygon([(220, 280), (260, 220), (300, 280)], fill=(245, 248, 252))
        d.polygon([(650, 250), (700, 180), (750, 250)], fill=(245, 248, 252))
        d.rectangle([0, 600, w, h], fill=(96, 146, 90))
    out = io.BytesIO()
    im.save(out, "JPEG", quality=85)
    return out.getvalue()


def pdf(title, lines):
    """A one-page PDF with a title and a few lines (Helvetica, ASCII only)."""
    def esc(t):
        return t.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
    text = [f"BT /F1 22 Tf 72 740 Td ({esc(title)}) Tj ET"]
    for i, ln in enumerate(lines):
        text.append(f"BT /F1 12 Tf 72 {700 - i * 22} Td ({esc(ln)}) Tj ET")
    stream = "\n".join(text).encode("ascii")
    objs = [b"<< /Type /Catalog /Pages 2 0 R >>",
            b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
            b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Resources << /Font << /F1 4 0 R >> >> "
            b"/Contents 5 0 R >>",
            b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
            b"<< /Length " + str(len(stream)).encode() + b" >>\nstream\n" + stream + b"\nendstream"]
    out = bytearray(b"%PDF-1.4\n")
    offsets = []
    for i, body in enumerate(objs, 1):
        offsets.append(len(out))
        out += f"{i} 0 obj\n".encode() + body + b"\nendobj\n"
    xref = len(out)
    out += f"xref\n0 {len(objs) + 1}\n0000000000 65535 f \n".encode()
    out += b"".join(f"{o:010d} 00000 n \n".encode() for o in offsets)
    out += f"trailer\n<< /Size {len(objs) + 1} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n".encode()
    return bytes(out)


# ----------------------------------------------------------------------------- database
def build_db(path, wa_dir):
    db = sqlite3.connect(path)
    db.executescript(SCHEMA)
    rows = {}

    def jid(user, server, jtype=0):
        cur = db.execute("INSERT INTO jid(user, server, agent, device, type, raw_string) VALUES (?,?,0,0,?,?)",
                         (user, server, jtype, f"{user}@{server}"))
        return cur.lastrowid

    for key, (num, _name) in PEOPLE.items():
        rows[key] = jid(num, "s.whatsapp.net")

    def chat(jrow, subject=None):
        return db.execute("INSERT INTO chat(jid_row_id, subject) VALUES (?,?)", (jrow, subject)).lastrowid

    n = [0]

    def msg(chat_id, when, text, me=False, by=None, mtype=0):
        n[0] += 1
        ts = utc_ms(*when)
        return db.execute(
            "INSERT INTO message(chat_row_id, from_me, key_id, sender_jid_row_id, status, broadcast, timestamp, "
            "received_timestamp, message_type, text_data, sort_id) VALUES (?,?,?,?,?,0,?,?,?,?,?)",
            (chat_id, 1 if me else 0, f"AWANDEMO{n[0]:06d}", rows[by] if by else 0, 13 if me else 0, ts, ts,
             mtype, text, n[0])).lastrowid

    def media(chat_id, when, rel, data, mime, mtype, caption=None, me=False, by=None, title=None):
        mid = msg(chat_id, when, title if mtype == 9 else caption, me=me, by=by, mtype=mtype)
        db.execute("INSERT INTO message_media(message_row_id, chat_row_id, file_path, mime_type, file_size, "
                   "media_caption) VALUES (?,?,?,?,?,?)",
                   (mid, chat_id, rel, mime, len(data), caption if mtype == 9 else None))
        full = os.path.join(wa_dir, rel.replace("/", os.sep))
        os.makedirs(os.path.dirname(full), exist_ok=True)
        with open(full, "wb") as fh:
            fh.write(data)

    c_sara = chat(rows["sara"])
    c_daniel = chat(rows["daniel"])
    c_lina = chat(rows["lina"])
    c_family = chat(jid(FAMILY[0], "g.us", 1), FAMILY[1])
    c_books = chat(jid(BOOKS[0], "g.us", 1), BOOKS[1])

    # Sara: a weekend at the beach (Arabic)
    msg(c_sara, (21, 15, 10), "مساء الخير! ما رأيك نطلع البحر يوم السبت؟")
    msg(c_sara, (21, 15, 14), "فكرة ممتازة، الجو هذه الأيام رائع", me=True)
    msg(c_sara, (21, 15, 15), "نطلع الصبح بدري قبل الزحمة؟", me=True)
    msg(c_sara, (21, 15, 20), "تمام، الساعة سبعة أمر عليك. لا تنسى الشمسية")
    msg(c_sara, (23, 9, 40), "وصلنا، البحر هادئ جداً اليوم")
    media(c_sara, (23, 9, 42), "Media/WhatsApp Images/IMG-20261123-WA0001.jpg", picture("beach"), "image/jpeg", 1,
          caption="منظر البحر من مكان جلوسنا")
    msg(c_sara, (23, 9, 50), "ما شاء الله، المكان جميل. وصلت بعد ربع ساعة", me=True)
    msg(c_sara, (23, 17, 5), "شكراً على اليوم الحلو، نكررها الشهر القادم إن شاء الله")

    # Daniel: work (English), a PDF document
    msg(c_daniel, (24, 6, 30), "Morning! Are we still on for the project meeting at 11?")
    msg(c_daniel, (24, 6, 34), "Yes, 11 works. I'll book the small meeting room.", me=True)
    media(c_daniel, (24, 6, 40), "Media/WhatsApp Documents/Project plan.pdf",
          pdf("Project plan", ["1. Collect the requirements by 30 November",
                               "2. First design review on 7 December",
                               "3. Pilot with the sales team in January",
                               "Owner: Daniel Brooks"]),
          "application/pdf", 9, caption="Here is the project plan with the new dates", title="Project plan.pdf")
    msg(c_daniel, (24, 6, 52), "Thanks, I'll read it before the meeting.", me=True)
    msg(c_daniel, (24, 9, 15), "Good meeting today. I'll send the notes by Thursday.")
    msg(c_daniel, (24, 9, 18), "Great, thank you Daniel.", me=True)

    # Lina: shopping list (English and Arabic)
    msg(c_lina, (27, 13, 2), "Can you pick up a few things on your way home?")
    msg(c_lina, (27, 13, 3), "Milk, bread, tomatoes, and some coffee beans")
    msg(c_lina, (27, 13, 6), "أكيد، وأجيب معها كيكة للعشاء؟", me=True)
    msg(c_lina, (27, 13, 7), "Yes please! Chocolate if they have it")
    msg(c_lina, (27, 15, 40), "Done, on my way", me=True)

    # Family group (Arabic): dinner, a cake picture, a plumber's contact card
    msg(c_family, (28, 14, 0), "السلام عليكم، العشاء عندنا يوم الجمعة الساعة ثمانية", by="khalid")
    msg(c_family, (28, 14, 5), "وعليكم السلام، أكيد بنكون موجودين", by="noura")
    msg(c_family, (28, 14, 9), "إن شاء الله، أجيب الحلى معي", me=True)
    media(c_family, (30, 17, 30), "Media/WhatsApp Images/IMG-20261130-WA0002.jpg", picture("cake"), "image/jpeg", 1,
          caption="كيكة عيد ميلاد ليان، كل عام وهي بخير", by="noura")
    msg(c_family, (30, 17, 33), "كل عام وهي بخير، الله يحفظها", by="khalid")
    msg(c_family, (30, 17, 35), "كل عام وأنتم بخير جميعاً", me=True)
    msg(c_family, (32, 8, 10), "أحد يعرف سباك ممتاز؟ عندنا تسريب في المطبخ", by="noura")
    card = msg(c_family, (32, 8, 20), "يوسف - صيانة السباكة", by="khalid", mtype=4)
    db.execute("INSERT INTO message_vcard(message_row_id, vcard) VALUES (?,?)", (card, PLUMBER_CARD))
    msg(c_family, (32, 8, 21), "هذا رقمه، شغله نظيف وسعره معقول", by="khalid")
    msg(c_family, (32, 8, 30), "جزاك الله خير، بكلمه الحين", by="noura")

    # Book club (English): the next book, a photo from a walk
    msg(c_books, (34, 18, 0), "Next month's book: The Old Man and the Sea. Short and lovely.", by="emma")
    msg(c_books, (34, 18, 4), "Perfect for December. Meeting on the 20th as usual?", by="lucas")
    msg(c_books, (34, 18, 9), "The 20th works for me. Same café?", me=True)
    msg(c_books, (34, 18, 12), "Same café, 7 pm. I'll reserve the big table.", by="emma")
    media(c_books, (36, 10, 15), "Media/WhatsApp Images/IMG-20261206-WA0003.jpg", picture("mountains"),
          "image/jpeg", 1, caption="Reading spot from this morning's walk", by="lucas")
    msg(c_books, (36, 10, 20), "What a view! Did you finish the book already?", me=True)
    msg(c_books, (36, 10, 26), "Halfway through. No spoilers please!", by="lucas")
    db.commit()
    db.close()


def build_wa(path):
    db = sqlite3.connect(path)
    db.execute("CREATE TABLE wa_contacts(_id INTEGER PRIMARY KEY, jid TEXT, is_whatsapp_user INTEGER, "
               "status TEXT, display_name TEXT, wa_name TEXT, number TEXT)")
    for num, name in PEOPLE.values():
        db.execute("INSERT INTO wa_contacts(jid, is_whatsapp_user, display_name, number) VALUES (?,1,?,?)",
                   (f"{num}@s.whatsapp.net", name, num))
    for gid, name in (FAMILY, BOOKS):
        db.execute("INSERT INTO wa_contacts(jid, is_whatsapp_user, display_name) VALUES (?,1,?)", (f"{gid}@g.us", name))
    db.commit()
    db.close()


def make(dest):
    """Build the demo backup in dest; returns the zip's path."""
    os.makedirs(dest, exist_ok=True)
    work = tempfile.mkdtemp(prefix="awan_demo_", dir=dest)
    try:
        wa = os.path.join(work, "WhatsApp")
        os.makedirs(os.path.join(wa, "Databases"))
        os.makedirs(os.path.join(wa, "Backups"))
        build_db(os.path.join(work, "msgstore.db"), wa)
        build_wa(os.path.join(work, "wa.db"))
        encrypt(os.path.join(work, "msgstore.db"), os.path.join(wa, "Databases", "msgstore.db.crypt15"))
        encrypt(os.path.join(work, "wa.db"), os.path.join(wa, "Backups", "wa.db.crypt15"), contact=True)
        zpath = os.path.join(dest, ZIP_NAME)
        part = zpath + ".partial"
        with zipfile.ZipFile(part, "w", zipfile.ZIP_DEFLATED) as z:
            for dirpath, _d, files in os.walk(wa):
                for f in sorted(files):
                    full = os.path.join(dirpath, f)
                    z.write(full, "com.whatsapp/" + os.path.relpath(full, work).replace(os.sep, "/"))
        os.replace(part, zpath)
        return zpath
    finally:
        shutil.rmtree(work, ignore_errors=True)


def main():
    if len(sys.argv) != 2:
        sys.exit("Usage: py tools/make_demo_backup.py <folder>")
    zpath = make(sys.argv[1])
    print(f"Awan Demo Backup {VERSION}")
    print(f"Backup: {zpath}")
    print(f"Key:    {KEY}")


if __name__ == "__main__":
    main()
