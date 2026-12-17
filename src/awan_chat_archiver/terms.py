"""«قبل أن تبدأ»: the terms and disclaimer, the same way as the other Awan apps.

  - Shown before the window opens; the window opens only after "I have read…" is ticked and
    "I agree" is pressed. "I do not agree" closes the program.
  - The acceptance is saved per Windows user in %APPDATA%\\Awan\\terms_accepted.json (the file the
    other Awan apps use too; each text has its own hash, so accepting one does not accept another).
  - It is asked again only if the text changes (TERMS_HASH is made from the text itself).
  - The setup file shows the same text as its agreement page, whose tick box is enabled only after
    scrolling to the end, then records the acceptance (Awan_Chat_Archiver_Console.exe --accept-terms setup).
These are a disclaimer and reminders, not limits on the rights the GPL gives.
"""
import datetime as dt
import hashlib
import json
import os

VERSION = "1.2.0"

APP = "Awan_Chat_Archiver"

TEXT = {
    "ar": {
        "title": "أوان: قبل أن تبدأ",
        "intro": "هذا البرنامج جهد شخصي، طُوِّر في الأصل لحفظ محادثات واتساب خارج الهاتف، ثم رأى مطوّره أن غيره "
                 "قد ينتفع به، فأتاحه مجاناً برخصة حرة لمن يرغب في استعماله.",
        "items": [
            ("النسخ الاحتياطي",
             "احتفظ دائماً بنسختك الاحتياطية الأصلية ومفتاحها ذي الخانات الـ64 في مكان آمن، ولا تحذفهما بعد "
             "الأرشفة. البرنامج لا يغيّر النسخة التي تختارها، لكنه لا يغني عن الاحتفاظ بها."),
            ("مفتاح التشفير",
             "تفعيل النسخ الاحتياطي المشفّر تشفيراً تاماً في واتساب، وإنشاء مفتاحه ذي الخانات الـ64 أو كلمة مروره، "
             "عملية مستقلة تقوم بها بنفسك في واتساب قبل استعمال هذا البرنامج، وليست جزءاً منه ولا دور له فيها، "
             "وهي قرارك ومسؤوليتك وحدك. فاحتفظ بالمفتاح بأكثر من طريقة، وفي أكثر من جهاز ومكان آمن، كمدير كلمات "
             "مرور، ونسخة مطبوعة محفوظة بعيداً عن الهاتف. وإن لم تحتفظ به أو ضاع منك، وفقدت معه الوصول إلى واتساب "
             "في هاتفك، فلن يستطيع أحد، ولا واتساب نفسه، فتح نسخك الاحتياطية أو استعادتها، وسيبدأ واتساب على الرقم "
             "نفسه في هاتف جديد بلا محادثاتك السابقة. فإن ضاع المفتاح وهاتفك ما زال بيدك، فأنشئ مفتاحاً جديداً من "
             "إعدادات واتساب فوراً. وهذا البرنامج لا ينشئ المفتاح ولا يحفظه ولا يستطيع استرجاعه، ولا يفتح نسخة دونه."),
            ("طبيعة البرنامج",
             "أداة مساعدة تحوّل نسخة واتساب إلى أرشيف يُقرأ في المتصفح، وتتحقق منه قدر استطاعتها. ولا يضمن "
             "التحقق أن كل ما في النسخة ظهر في الأرشيف، فراجع بنفسك ما يهمك منه."),
            ("مسؤوليتك",
             "أنت وحدك المسؤول عن أن يكون لك حق أرشفة المحادثات التي تختارها، وعن احترام خصوصية من فيها، وعن حماية "
             "الأرشيف، ففيه الرسائل مقروءة دون تشفير. وأنت وحدك المسؤول عن أي مخالفة للأنظمة والقوانين، وعن أي "
             "استعمال للبرنامج في غير ما بُني له، وهو حفظ نسخ واتساب الاحتياطية وقراءتها والبحث فيها. فالبرنامج يعمل "
             "على جهازك بما تختاره أنت، ولا يطّلع المطوّر على بياناتك ولا يتحكم فيها، ولا يتحمل أي مسؤولية عن محتوى "
             "ما يُؤرشف، ولا عن أي استعمال يمسّ خصوصية غيرك أو يخالف الأنظمة، كأرشفة محادثات شخص آخر دون إذنه، "
             "أو أي شكل آخر من أشكال إساءة الاستعمال."),
            ("الخصوصية",
             "يعمل البرنامج دون إنترنت، ولا يرسل أي بيانات، ولا يحفظ مفتاحك في أي ملف."),
            ("إخلاء المسؤولية",
             "يُقدَّم البرنامج «كما هو» دون أي ضمان، واستعماله على مسؤوليتك وحدك. ولا يتحمل المطوّر أي مسؤولية "
             "عن أي أضرار أو خسائر، مباشرة أو غير مباشرة، أياً كان نوعها أو سببها، ومنها ضياع البيانات أو "
             "فسادها، تنشأ عن استعمال البرنامج أو سوء استعماله أو خلل فيه أو تعذّر استعماله."),
            ("الرخصة",
             "برنامج حر برخصة جنو العمومية، الإصدار 3 أو أحدث (GPL-3.0-or-later)، ونصها الكامل في ملف "
             "LICENSE في مجلد البرنامج. والعلامة التجارية WhatsApp مملوكة لشركة WhatsApp LLC، والبرنامج غير تابع لواتساب أو Meta، "
             "ولا برعايتهما أو اعتمادهما."),
            ("", "بالضغط على «أوافق» تُقرّ بأنك قرأت ما سبق وفهمته وقبلته."),
        ],
        "check": "قرأت ما سبق وفهمته وأقبله",
        "agree": "أوافق",
        "decline": "لا أوافق",
        "scroll": "اقرأ النص حتى آخره، ثم اختر المربع تحته للمتابعة.",
    },
    "en": {
        "title": "Awan: Before you start",
        "intro": "This program is a personal effort, developed originally to keep WhatsApp chats outside the phone. "
                 "Its developer then saw that others might benefit from it, and made it available free of charge, "
                 "under a free license, to anyone who wishes to use it.",
        "items": [
            ("Backups",
             "Always keep your original backup and its 64-digit key in a safe place, and do not delete them after "
             "archiving. The program does not change the backup you choose, but it does not replace keeping it."),
            ("Encryption key",
             "Turning on WhatsApp's end-to-end encrypted backup, and creating its 64-digit key or password, is a separate "
             "process you carry out yourself in WhatsApp before using this program. It is not part of this program, "
             "which has no role in it, and it is your decision and your responsibility alone. Keep the key in more than "
             "one way, on more than one device and in more than one safe place, such as a password manager and a "
             "printed copy kept away from the phone. If you did not keep it or it is lost, and you also lose access to "
             "WhatsApp on your phone, nobody, WhatsApp included, can open or restore your backups, and WhatsApp on a "
             "new phone with the same number starts without your earlier chats. If the key is lost while your phone "
             "is still in your hands, create a new one in WhatsApp's settings at once. This program does not create, "
             "keep or recover the key, and cannot open a backup without it."),
            ("Nature of the program",
             "An aid that turns a WhatsApp backup into an archive you read in a browser, and checks it as far as it "
             "can. The check does not guarantee that everything in the backup appears in the archive, so review "
             "what matters to you yourself."),
            ("Your responsibility",
             "You alone are responsible for having the right to archive the chats you choose, for respecting the "
             "privacy of the people in them, and for protecting the archive, which holds the messages unencrypted. "
             "You alone are also responsible for any breach of laws and regulations, and for any use of the program "
             "other than what it was built for: keeping WhatsApp backups, reading them and searching them. The program "
             "works on your computer with what you choose; the developer neither sees nor controls your data, and "
             "accepts no responsibility for the content of what is archived, or for any use that intrudes on another "
             "person's privacy or breaks the law, such as archiving someone else's chats without their permission, or "
             "any other form of misuse."),
            ("Privacy",
             "The program works offline, sends no data, and never saves your key to any file."),
            ("Disclaimer",
             "The program is provided \"as is\", without any warranty, and you use it at your own risk. "
             "The developer accepts no responsibility for any damage or loss, direct or indirect, of whatever kind "
             "or cause, including the loss or corruption of data, arising from the use or misuse of the program, "
             "from a fault in it, or from the inability to use it."),
            ("License",
             "Free software under the GNU General Public License, version 3 or later (GPL-3.0-or-later); its full "
             "text is in the LICENSE file in the program folder. WhatsApp is a trademark of WhatsApp LLC; the program "
             "is not affiliated with, sponsored or endorsed by WhatsApp or Meta."),
            ("", "By clicking \"I agree\" you confirm that you have read, understood and accepted the above."),
        ],
        "check": "I have read and understood the above, and I accept it",
        "agree": "I agree",
        "decline": "I do not agree",
        "scroll": "Read the text to the end, then tick the box below it to continue.",
    },
}

# the text's hash: any change asks for acceptance again
TERMS_HASH = hashlib.sha256(json.dumps(TEXT, ensure_ascii=False, sort_keys=True).encode("utf-8")).hexdigest()[:16]


def store_path():
    if os.environ.get("AWAN_TERMS_FILE"):          # tests
        return os.environ["AWAN_TERMS_FILE"]
    base = os.environ.get("APPDATA") if os.name == "nt" else os.path.join(os.path.expanduser("~"), ".config")
    return os.path.join(base or os.path.expanduser("~"), "Awan", "terms_accepted.json")


def _load():
    try:
        with open(store_path(), encoding="utf-8") as fh:
            data = json.load(fh)
        return data if isinstance(data, dict) and isinstance(data.get("accepted"), list) else {"accepted": []}
    except (OSError, ValueError):
        return {"accepted": []}


def is_accepted():
    return any(isinstance(x, dict) and x.get("hash") == TERMS_HASH for x in _load()["accepted"])


def record(by="window"):
    """Adds the acceptance to the list (nothing before it is removed). False if it cannot be saved."""
    data = _load()
    data["accepted"].append({"hash": TERMS_HASH, "time": dt.datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                             "app": APP, "by": by})
    p = store_path()
    try:
        os.makedirs(os.path.dirname(p), exist_ok=True)
        tmp = p + ".tmp"
        with open(tmp, "w", encoding="utf-8", newline="\n") as fh:
            json.dump(data, fh, ensure_ascii=False, indent=1)
        os.replace(tmp, p)
        return True
    except OSError:
        return False


def license_text(lang):
    """The text for the setup file's agreement page (plain text, Windows line ends)."""
    t = TEXT[lang]
    lines = [t["title"], "", t["intro"], ""]
    for i, (head, body) in enumerate(t["items"], 1):
        lines += [f"{i}. {head}: {body}" if head else f"{i}. {body}", ""]
    return "\r\n".join(lines)


def build(lang="ar"):
    """The «Before you start» window (Qt), not shown yet: (dialog, result). Needs a QApplication."""
    from PySide6.QtCore import Qt
    from PySide6.QtGui import QFont, QGuiApplication
    from PySide6.QtWidgets import (QCheckBox, QDialog, QFrame, QHBoxLayout, QLabel, QPushButton, QScrollArea,
                                   QVBoxLayout, QWidget)
    t = TEXT["ar" if lang == "ar" else "en"]
    wrap = 560
    result = {"ok": False}
    d = QDialog()
    d.setWindowTitle(t["title"])
    d.setLayoutDirection(Qt.RightToLeft if lang == "ar" else Qt.LeftToRight)
    v = QVBoxLayout(d)
    v.setContentsMargins(26, 20, 26, 18)
    v.setSpacing(4)

    def label(text, bold=False, size=None, width=wrap):
        lab = QLabel(("‏" if lang == "ar" else "") + text)
        f = QFont(lab.font())
        if bold:
            f.setBold(True)
        if size:
            f.setPointSizeF(size)
        lab.setFont(f)
        lab.setWordWrap(True)
        lab.setFixedWidth(width)
        return lab

    v.addWidget(label(t["title"], bold=True, size=14, width=wrap + 30))
    v.addSpacing(10)
    body = QWidget()
    bv = QVBoxLayout(body)
    bv.setContentsMargins(0, 0, 8, 0)
    bv.setSpacing(4)
    bv.addWidget(label(t["intro"], width=wrap + 30))
    bv.addSpacing(8)
    for i, (head, body_text) in enumerate(t["items"], 1):
        row = QWidget()
        h = QHBoxLayout(row)
        h.setContentsMargins(0, 4, 0, 4)
        h.setSpacing(6)
        h.addWidget(label(f"{i}.", bold=True, width=24), 0, Qt.AlignTop)
        txt = QVBoxLayout()
        txt.setSpacing(0)
        if head:
            txt.addWidget(label(head, bold=True))
        txt.addWidget(label(body_text))
        h.addLayout(txt)
        h.addStretch(1)
        bv.addWidget(row)
    scroll = QScrollArea()
    scroll.setWidget(body)
    scroll.setWidgetResizable(True)
    scroll.setFrameShape(QFrame.NoFrame)
    scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
    screen = QGuiApplication.primaryScreen()
    room = int(screen.availableGeometry().height() * 0.62) if screen else 520
    need = body.sizeHint().height()
    scroll.setFixedHeight(min(need, room))
    scroll.setFixedWidth(body.sizeHint().width() + 18)
    v.addWidget(scroll)
    sep = QFrame()
    sep.setFrameShape(QFrame.HLine)
    sep.setFrameShadow(QFrame.Sunken)
    v.addSpacing(10)
    v.addWidget(sep)
    v.addSpacing(6)
    must_scroll = need > room
    hint_label = label(t["scroll"], width=wrap + 30)
    hint_label.setVisible(must_scroll)
    v.addWidget(hint_label)
    check = QCheckBox(t["check"])
    f = QFont(check.font())
    f.setBold(True)
    check.setFont(f)
    v.addWidget(check)
    if must_scroll:
        # as in the setup file: the tick box is enabled only after reading to the end
        check.setEnabled(False)
        bar = scroll.verticalScrollBar()

        def at_end(value):
            if value >= bar.maximum():
                check.setEnabled(True)
                hint_label.setVisible(False)
        bar.valueChanged.connect(at_end)
    b_ok, b_no = QPushButton(t["agree"]), QPushButton(t["decline"])
    b_ok.setObjectName("primary")
    for b in (b_ok, b_no):
        b.setMinimumWidth(b.fontMetrics().horizontalAdvance("0") * 14)
    b_ok.setEnabled(False)
    check.toggled.connect(b_ok.setEnabled)
    row = QWidget()
    h = QHBoxLayout(row)
    h.setContentsMargins(0, 14, 0, 0)
    h.setSpacing(8)
    h.addStretch(1)
    h.addWidget(b_ok)
    h.addWidget(b_no)
    v.addWidget(row)

    def agree():
        if check.isChecked():
            record()           # if saving fails the window opens this time and asks again next time
            result["ok"] = True
            d.accept()

    b_ok.clicked.connect(agree)
    b_no.clicked.connect(d.reject)          # Esc and the close button count as "I do not agree"
    d.setFixedSize(d.sizeHint())
    return d, result


def show(lang="ar"):
    """Shows the «Before you start» window. True if the user agreed."""
    d, result = build(lang)
    show.dialog = d                         # the one-window check brings it to the front
    d.show()
    d.raise_()
    d.activateWindow()
    d.exec()
    return result["ok"]
