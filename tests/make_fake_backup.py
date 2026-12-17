"""Build a small, fully invented WhatsApp backup for tests (no real data).

Creates <dest>/WhatsApp/{Databases/msgstore.db.crypt15, Backups/wa.db.crypt15, Media/...} encrypted
with KEY, and optionally zips it. The database follows the modern Android schema closely enough
for WhatsApp Chat Exporter, and covers the cases the app must handle:

  - one-to-one chats with Arabic and English texts (search variants: الإيجار / الايجار / الأيجار)
  - a group with three senders, and a group whose name holds * : / ? (not allowed in Windows file names)
  - a chat keyed by a LID (@lid) mapped to a phone number, with a contact card (engine issue #269)
  - a video and a document with captions (engine issue #270); as on real phones, the document's
    text_data is its title (file name) and its caption is in message_media.media_caption
  - a deleted message, a hidden chat, a system message
  - a text with HTML/script that must show as text, not run
  - media files present, one missing, and one orphaned file no message points to

Usage: python make_fake_backup.py <dest> [--zip]   (needs wa-crypt-tools for encryption)
"""
import os
import sqlite3
import subprocess
import sys
import zipfile

KEY = "0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef"
T0 = 1700000000000          # 2023-11-14, milliseconds

SCHEMA = """
CREATE TABLE jid(_id INTEGER PRIMARY KEY, user TEXT, server TEXT, agent INTEGER, device INTEGER,
                 type INTEGER, raw_string TEXT);
CREATE TABLE jid_map(lid_row_id INTEGER PRIMARY KEY, jid_row_id INTEGER, sort_id INTEGER);
CREATE TABLE chat(_id INTEGER PRIMARY KEY, jid_row_id INTEGER UNIQUE, hidden INTEGER DEFAULT 0,
                  subject TEXT, archived INTEGER DEFAULT 0, sort_timestamp INTEGER);
CREATE TABLE message(_id INTEGER PRIMARY KEY, chat_row_id INTEGER, from_me INTEGER, key_id TEXT,
                     sender_jid_row_id INTEGER, status INTEGER, broadcast INTEGER DEFAULT 0,
                     recipient_count INTEGER, timestamp INTEGER, received_timestamp INTEGER,
                     message_type INTEGER, text_data TEXT, starred INTEGER, sort_id INTEGER);
CREATE TABLE message_quoted(message_row_id INTEGER PRIMARY KEY, key_id TEXT, text_data TEXT,
                            from_me INTEGER, chat_row_id INTEGER, sender_jid_row_id INTEGER);
CREATE TABLE message_location(message_row_id INTEGER PRIMARY KEY, latitude REAL, longitude REAL);
CREATE TABLE message_media(message_row_id INTEGER PRIMARY KEY, chat_row_id INTEGER, file_path TEXT,
                           message_url TEXT, mime_type TEXT, media_key BLOB, file_hash TEXT,
                           file_size INTEGER, media_caption TEXT);
CREATE TABLE message_thumbnail(message_row_id INTEGER PRIMARY KEY, thumbnail BLOB);
CREATE TABLE message_future(message_row_id INTEGER PRIMARY KEY, version INTEGER);
CREATE TABLE missed_call_logs(_id INTEGER PRIMARY KEY, message_row_id INTEGER, video_call INTEGER);
CREATE TABLE message_system(message_row_id INTEGER PRIMARY KEY, action_type INTEGER);
CREATE TABLE message_system_group(message_row_id INTEGER PRIMARY KEY, is_me_joined INTEGER);
CREATE TABLE message_system_number_change(message_row_id INTEGER PRIMARY KEY, old_jid_row_id INTEGER,
                                          new_jid_row_id INTEGER);
CREATE TABLE receipt_user(_id INTEGER PRIMARY KEY, message_row_id INTEGER, receipt_user_jid_row_id INTEGER,
                          receipt_timestamp INTEGER, read_timestamp INTEGER, played_timestamp INTEGER);
CREATE TABLE media_hash_thumbnail(media_hash TEXT PRIMARY KEY, thumbnail BLOB);
CREATE TABLE message_vcard(_id INTEGER PRIMARY KEY, message_row_id INTEGER, vcard TEXT);
CREATE TABLE message_add_on(_id INTEGER PRIMARY KEY, chat_row_id INTEGER, from_me INTEGER, key_id TEXT,
                            sender_jid_row_id INTEGER, parent_message_row_id INTEGER, timestamp INTEGER,
                            message_add_on_type INTEGER);
CREATE TABLE message_add_on_reaction(message_add_on_row_id INTEGER PRIMARY KEY, reaction TEXT,
                                     sender_timestamp INTEGER);
CREATE TABLE call_log(_id INTEGER PRIMARY KEY, jid_row_id INTEGER, from_me INTEGER, call_id TEXT,
                      transaction_id INTEGER, timestamp INTEGER, video_call INTEGER, duration INTEGER,
                      call_result INTEGER, bytes_transferred INTEGER, group_jid_row_id INTEGER,
                      is_joinable_group_call INTEGER, call_creator_device_jid_row_id INTEGER);
"""

# Invented numbers (+1 555 01xx is a fictional range) and names.
PEOPLE = {
    "sara": ("15550100001", "Sara"),
    "office": ("15550100002", "Real Estate Office"),
    "omar": ("15550100003", "Mohammed"),
    "lid_pn": ("15550100004", "Laila"),
    "hidden": ("15550100005", "Hidden Contact"),
    "g1": ("15550100006", "Group Member One"),
    "g2": ("15550100007", "Group Member Two"),
}
LID_USER = "88880000000001"
GROUP = "120363000000000001"
GROUP2 = "120363000000000002"
GROUP2_NAME = "* Office: A/B? *"          # characters Windows does not allow in file names (engine fix 3)

LONG = " وهذه جملة إضافية لتصبح الرسالة أطول من ثلاثين حرفاً."
LONG_EN = " This sentence makes the message long enough to be unique."


def build_db(path, media_dir):
    db = sqlite3.connect(path)
    db.executescript(SCHEMA)
    jids, chats = {}, {}

    def jid(user, server, jtype=0):
        raw = f"{user}@{server}"
        cur = db.execute("INSERT INTO jid(user, server, agent, device, type, raw_string) VALUES (?,?,0,0,?,?)",
                         (user, server, jtype, raw))
        jids[raw] = cur.lastrowid
        return cur.lastrowid

    def chat(jrow, subject=None, hidden=0):
        cur = db.execute("INSERT INTO chat(jid_row_id, hidden, subject) VALUES (?,?,?)", (jrow, hidden, subject))
        return cur.lastrowid

    for key, (num, _name) in PEOPLE.items():
        jid(num, "s.whatsapp.net")
    lid_row = jid(LID_USER, "lid")
    db.execute("INSERT INTO jid_map VALUES (?,?,1)", (lid_row, jids[f"{PEOPLE['lid_pn'][0]}@s.whatsapp.net"]))
    grp_row = jid(GROUP, "g.us", 1)
    grp2_row = jid(GROUP2, "g.us", 1)

    c_sara = chat(jids[f"{PEOPLE['sara'][0]}@s.whatsapp.net"])
    c_office = chat(jids[f"{PEOPLE['office'][0]}@s.whatsapp.net"])
    c_omar = chat(jids[f"{PEOPLE['omar'][0]}@s.whatsapp.net"])
    c_lid = chat(lid_row)
    c_hidden = chat(jids[f"{PEOPLE['hidden'][0]}@s.whatsapp.net"], hidden=1)
    c_group = chat(grp_row, subject="Family Group")
    c_group2 = chat(grp2_row, subject=GROUP2_NAME)

    n = [0]

    def msg(chat_id, text, from_me=0, sender=None, mtype=0, minutes=0, status=None):
        n[0] += 1
        ts = T0 + n[0] * 60000 + minutes * 60000
        cur = db.execute(
            "INSERT INTO message(chat_row_id, from_me, key_id, sender_jid_row_id, status, broadcast, timestamp, "
            "received_timestamp, message_type, text_data, sort_id) VALUES (?,?,?,?,?,0,?,?,?,?,?)",
            (chat_id, from_me, f"AWANTEST{n[0]:06d}", sender or 0, status if status is not None else (13 if from_me else 0),
             ts, ts, mtype, text, n[0]))
        return cur.lastrowid

    def media(chat_id, rel, mime, mtype, caption=None, from_me=0, create=True, sender=None, title=None):
        # documents (type 9): text_data holds the title, the caption is in message_media.media_caption
        mid = msg(chat_id, title if mtype == 9 else caption, from_me=from_me, mtype=mtype, sender=sender)
        db.execute("INSERT INTO message_media(message_row_id, chat_row_id, file_path, mime_type, file_hash, "
                   "media_caption) VALUES (?,?,?,?,?,?)",
                   (mid, chat_id, rel, mime, None, caption if mtype == 9 else None))
        if create:
            full = os.path.join(media_dir, rel.replace("/", os.sep))
            os.makedirs(os.path.dirname(full), exist_ok=True)
            with open(full, "wb") as fh:
                fh.write(b"AWAN TEST MEDIA " + rel.encode())
        return mid

    # Sara: Arabic, search variants
    msg(c_sara, "مرحباً، كيف حالك اليوم؟ أتمنى أن تكون بخير" + LONG)
    msg(c_sara, "لا تنسَ تجديد عقد الإيجار قبل الشهر القادم" + LONG, from_me=1)
    msg(c_sara, "Thanks, I will call the office tomorrow morning." + LONG_EN)
    deleted = msg(c_sara, None, mtype=15)
    # Office: search variants and a document with a caption
    msg(c_office, "أرسلت لكم نسخة عقد الإيجار بعد التعديل الأخير" + LONG)
    msg(c_office, "متى تجهز نسخة عقد الايجار الجديدة من فضلكم؟" + LONG, from_me=1)
    media(c_office, "Media/WhatsApp Documents/contract.pdf", "application/pdf", 9,
          caption="مستند عقد الأيجار الموقّع مع الملاحق كاملة" + LONG,
          title="Signed lease contract with all the appendices 2023.pdf")
    media(c_office, "Media/WhatsApp Images/IMG-20231114-WA0001.jpg", "image/jpeg", 1,
          caption="صورة واجهة المبنى من الشارع الرئيسي" + LONG)
    # Mohammed: a video with a caption, a missing file, script text
    media(c_omar, "Media/WhatsApp Video/VID-20231114-WA0002.mp4", "video/mp4", 3,
          caption="فيديو جولة داخل المستودع قبل الاستلام" + LONG)
    media(c_omar, "Media/WhatsApp Images/IMG-20231114-WA0003.jpg", "image/jpeg", 1, create=False)
    # a media row with no path at all, as phones keep for media never downloaded (2,866 rows on the
    # first phone): engine 0.14.0 (65f8f35) stopped the export on it with a TypeError
    media(c_sara, None, "image/jpeg", 1, create=False)
    msg(c_omar, "<script>alert('awan')</script> <img src=x onerror=alert(1)> must stay text" + LONG_EN)
    msg(c_omar, "Got the warehouse rental contract, signing next week." + LONG_EN, from_me=1)
    # LID chat with a contact card (engine issue #269)
    msg(c_lid, "رسالة من محادثة مسجلة بمعرّف LID وليست برقم الهاتف" + LONG)
    card = msg(c_lid, "Laila Card", mtype=4)
    db.execute("INSERT INTO message_vcard(message_row_id, vcard) VALUES (?,?)",
               (card, "BEGIN:VCARD\nVERSION:3.0\nFN:Test Card Person\nTEL;type=CELL:+1 555 0100 099\nEND:VCARD"))
    # hidden chat
    msg(c_hidden, "هذه محادثة مخفية في واتساب ويجب أن تظهر في الأرشيف عند اختيارها" + LONG)
    # group with three senders and a system message
    g1 = jids[f"{PEOPLE['g1'][0]}@s.whatsapp.net"]
    g2 = jids[f"{PEOPLE['g2'][0]}@s.whatsapp.net"]
    sysm = msg(c_group, None, mtype=7, sender=g1)
    db.execute("INSERT INTO message_system(message_row_id, action_type) VALUES (?, 12)", (sysm,))
    msg(c_group, "صورة عقد الإيجار القديم موجودة في المرفق يا جماعة" + LONG, sender=g1)
    msg(c_group, "Where did you put the original rental contract last year?" + LONG_EN, sender=g2)
    msg(c_group, "وضعته في الملف الأزرق داخل الخزانة الكبيرة" + LONG, from_me=1)
    # group whose name holds characters Windows does not allow in file names
    msg(c_group2, "اجتماع الإدارة يوم الأحد في المكتب الرئيسي" + LONG, from_me=1)
    # orphaned file: present in Media, referenced by no message
    orphan = os.path.join(media_dir, "Media", "WhatsApp Images", "IMG-20220101-WA0099.jpg")
    os.makedirs(os.path.dirname(orphan), exist_ok=True)
    with open(orphan, "wb") as fh:
        fh.write(b"AWAN TEST ORPHAN")
    db.commit()
    db.close()
    return deleted


def build_wa(path):
    db = sqlite3.connect(path)
    db.execute("CREATE TABLE wa_contacts(_id INTEGER PRIMARY KEY, jid TEXT, is_whatsapp_user INTEGER, "
               "status TEXT, display_name TEXT, wa_name TEXT, number TEXT)")
    for key, (num, name) in PEOPLE.items():
        db.execute("INSERT INTO wa_contacts(jid, is_whatsapp_user, display_name, number) VALUES (?,1,?,?)",
                   (f"{num}@s.whatsapp.net", name, num))
    db.execute("INSERT INTO wa_contacts(jid, is_whatsapp_user, display_name) VALUES (?,1,?)",
               (f"{GROUP}@g.us", "Family Group"))
    db.execute("INSERT INTO wa_contacts(jid, is_whatsapp_user, display_name) VALUES (?,1,?)",
               (f"{GROUP2}@g.us", GROUP2_NAME))
    db.commit()
    db.close()


def waencrypt():
    """wa-crypt-tools' waencrypt next to this Python (the build environment's Scripts or bin folder),
    so it is found without that folder on PATH; else from PATH."""
    folder = os.path.dirname(sys.executable)
    for name in ("waencrypt.exe", "waencrypt"):
        for d in (folder, os.path.join(folder, "Scripts"), os.path.join(folder, "bin")):
            if os.path.isfile(os.path.join(d, name)):
                return os.path.join(d, name)
    return "waencrypt"


def encrypt(plain, out, contact=False):
    subprocess.run([waencrypt(), "--type", "15", KEY, plain, out], check=True,
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    if contact:
        # Contact backups (wa.db) have no feature byte after the header length, unlike msgstore.
        with open(out, "rb") as fh:
            data = fh.read()
        with open(out, "wb") as fh:
            fh.write(data[:1] + data[2:])


def make(dest, as_zip=False):
    wa = os.path.join(dest, "WhatsApp")
    os.makedirs(os.path.join(wa, "Databases"), exist_ok=True)
    os.makedirs(os.path.join(wa, "Backups"), exist_ok=True)
    tmp = os.path.join(dest, "_plain")
    os.makedirs(tmp, exist_ok=True)
    build_db(os.path.join(tmp, "msgstore.db"), wa)
    build_wa(os.path.join(tmp, "wa.db"))
    encrypt(os.path.join(tmp, "msgstore.db"), os.path.join(wa, "Databases", "msgstore.db.crypt15"))
    encrypt(os.path.join(tmp, "wa.db"), os.path.join(wa, "Backups", "wa.db.crypt15"), contact=True)
    if not as_zip:
        return wa
    zpath = os.path.join(dest, "WhatsApp-test.zip")
    with zipfile.ZipFile(zpath, "w", zipfile.ZIP_DEFLATED) as z:
        for dirpath, _d, files in os.walk(wa):
            for f in files:
                full = os.path.join(dirpath, f)
                z.write(full, "com.whatsapp/" + os.path.relpath(full, dest).replace(os.sep, "/"))
    return zpath


if __name__ == "__main__":
    print(make(sys.argv[1], "--zip" in sys.argv))
