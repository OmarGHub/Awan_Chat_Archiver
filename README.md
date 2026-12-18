# Awan Chat Archiver

**[العربية](#أوان---أرشفة-المحادثات-awan-chat-archiver)**

A Windows program that turns an end-to-end encrypted WhatsApp backup from an Android phone into an
archive you can open in any browser, years from now, without WhatsApp, without a phone and without
the internet. Every archive is **verified** against the backup's own database before it is kept, and
all your archives can be **searched** together. English and Arabic interface.

WhatsApp is a trademark of WhatsApp LLC. Awan Chat Archiver is not affiliated with, sponsored or
endorsed by WhatsApp or Meta.

<p align="center"><img src="docs/screenshots/en-2-result.png" alt="An archive verified OK, with the verification table"></p>

The screenshots come from an invented backup made by `tools/make_demo_backup.py`, never from a real one.

## What it does

1. You choose the backup (the WhatsApp folder copied from the phone, or a zip / tar of it), type the
   64-digit key and choose an output folder.
2. It checks the key first, before anything is copied. Then it copies the backup into the archive,
   decrypts it, and has the engine write one page per chat with its photos, videos, voice notes and
   documents.
3. It **verifies** the result: every chat in the database must have a page holding its own messages.
   An archive that fails is not kept.
4. Optionally it lists **orphaned media** (files no message points to, some from deleted messages)
   and builds a **search index** that searches all your archives at once.
5. It **exports** chosen chats to zip files that stand on their own: the pages and only the files
   they link to.

**Nothing is ever deleted.** If the output folder holds a previous archive, it is moved to
`_Previous\<name>\Run-NN` first. If a run fails or is stopped, the new output is moved to
`_Failed\<name>\Run-NN` and the previous archive is moved back. Deleting old runs is left to you.

**Privacy.** Archiving needs no internet connection (tested on real backups with the computer
offline), and nothing from your backups or archives is ever sent anywhere. The program contacts
GitHub only to check for updates: when you press *Check for updates* in About, or at every start
if you turn that on in Settings (it is off). It asks for the latest version number and, if you
choose, downloads that version's file; it sends no version, language or ID of its own, though
GitHub sees the request as it sees any visit to a website. The key is never written to any file and
is cleared after every run. The archive itself holds your messages in readable form: keep it on an
encrypted drive (BitLocker, VeraCrypt) or in an encrypted 7-Zip file (AES-256).

## What it does not do

1. **iPhone backups** are not supported (the engine reads them; this program does not yet).
2. **Older backups** (crypt14 and before) are refused with a clear message.
3. **Backups protected by a password or a passkey** cannot be read: their key is kept on WhatsApp's
   servers. Only the 64-digit key works.
4. It does not download anything from Google Drive or from the phone: you copy the backup yourself.

## Before you start: the 64-digit key

On the phone: WhatsApp › Settings › Chats › Chat backup › End-to-end encrypted backup › Turn on ›
*Use a 64-digit encryption key instead* › Generate. Write the key down and keep it in more than one
safe place: without it the backup cannot be opened by anyone. Then make a backup.

The backup is in the phone's storage at `Android\media\com.whatsapp\WhatsApp` (folders `Databases`,
`Backups` and `Media`). Copy that whole `WhatsApp` folder to the computer, or compress it on the
phone and copy the zip.

## Install

1. Download `Awan_Chat_Archiver_Setup_<version>.exe` from the
   [Releases](https://github.com/OmarGHub/Awan_Chat_Archiver/releases) page. A zip that runs
   without installing is published too.
2. Check that the file is the one published: its SHA-256 value must match the one in the release
   notes (the command is below this list).
3. Run it. The setup asks once whether to install for you only (no administrator rights, the
   default) or for all users.

To compute the SHA-256 value in PowerShell, in the folder that holds the file:

```
Get-FileHash .\Awan_Chat_Archiver_Setup_<version>.exe -Algorithm SHA256
```

The program is not signed yet, so Windows may show "Windows protected your PC": choose
*More info* › *Run anyway*, after checking the SHA-256 value.

## Using it

1. **New archive**: the backup, the key, the output folder, and optionally a contacts file (`.vcf`)
   exported from the phone or Google Contacts to add names, with the country code for numbers that
   have none. *Include hidden chats* is on for every run. A line above *Start archiving* shows the current
   settings; when anything filters the archive it turns yellow and lists each filter.
2. **Search**: type words; Arabic text matches across hamza forms, taa marbuta and alef maqsura, ignoring diacritics and tatweel.
   Double-click a result to open its page in the browser at that message. *Export chats…* saves the
   chosen chats as zip files.
3. **Settings**: extra formats (plain text copy, JSON), page splitting, media options, filters
   (dates, numbers), compatibility with FAT drives, detailed log, updates.
4. **Updates**: *Check for updates* in About at any time, or in Settings *Check for updates at
   start* and, with it, *Download the update automatically* (both off). A downloaded file is kept
   only if its SHA-256 matches the one GitHub records for it on the Releases page; otherwise it is
   deleted. Installing is always your choice, and waits while an archive is being made.

<p align="center"><img src="docs/screenshots/en-3-search.png" alt="Searching all archives for a word"></p>

<p align="center">
<img src="docs/screenshots/en-1-new-archive.png" width="49%" alt="The New archive screen, filled in">
<img src="docs/screenshots/en-4-settings.png" width="49%" alt="The Settings screen">
</p>

What the archive folder holds:

| # | Path | Contents |
|---|---|---|
| 1 | `*.html` | One page per chat, written by the engine |
| 2 | `Static\tailwind.css` | The pages' stylesheet, so they look right without internet |
| 3 | `WhatsApp\` | The backup as copied from the phone, media included |
| 4 | `Text\` | Plain text copy of every chat (if on) |
| 5 | `JSON\` | JSON copy (if on) |
| 6 | `Awan\archive.json` | When and how this archive was made, filters included |
| 7 | `Awan\Reports\` | `summary.txt`, `verify-summary.txt`, `verify-chats.csv`, `verify-details.txt`, `orphaned-media.csv` |
| 8 | `Awan\Database\` | The decrypted databases |
| 9 | `Awan\Logs\` | `run.log`, `engine.log` |
| 10 | `Awan\search.db` | The search index |

## The engine: WhatsApp Chat Exporter

Reading the WhatsApp database and writing the chat pages is done by
[WhatsApp Chat Exporter](https://github.com/KnugiHK/WhatsApp-Chat-Exporter) by KnugiHK (MIT
license). The pages are its pages, in its default template. Awan Chat Archiver is a Windows front
end around it, which adds the key check, the verification, the never-delete moves, orphaned media,
search and chat export.

<p align="center"><img src="docs/screenshots/en-5-chat-page.png" width="320" alt="A chat page written by the engine, opened in a browser"></p>

The bundled engine is the official release 0.14.0 with two changes (details and patch files in
[docs/ENGINE.md](docs/ENGINE.md)):

1. A document is shown by its name, type and size. This is pull request
   [#296](https://github.com/KnugiHK/WhatsApp-Chat-Exporter/pull/296), already merged upstream for
   the engine's next release; it is included here ahead of that release.
2. With `--offline`, a stylesheet built ahead of time is copied into every archive, so archiving
   downloads nothing. This change is kept here only, because this program must work without
   internet.

Problems in the engine that show up through this program are checked here first, then reported
and fixed upstream; you do not need to report them there yourself.

## Reporting a problem

Open an [issue](https://github.com/OmarGHub/Awan_Chat_Archiver/issues/new/choose) and choose the
form that fits. The version is in the *About* window; when a run fails, *Copy run details* copies
the versions, the error and the verification counts.

**Never paste your 64-digit key, phone numbers, names, message texts or screenshots of chats.**
*Copy run details* already writes your user folders as `%USERPROFILE%`, `%APPDATA%` and so on, but
read what you paste before posting: anything outside those folders is copied as it is.

## Build from source

Windows, Python 3.12 to 3.14, and optionally Inno Setup 6 for the setup file. In a clone of this
repository:

```
Build_Exe.bat
```

Everything is made inside that folder: `.venv\` (build libraries, kept between versions), `dist\`
and `output\` (zip, setup file and their `.sha256`). `Build_Exe.bat /public` builds a release as
published here. The engine comes from the wheel in `wheels\`; [docs/ENGINE.md](docs/ENGINE.md)
shows how to make the same wheel from the engine's source.

Run from source: `pip install -r requirements.txt`, then `python -m awan_chat_archiver` from `src`.
Tests (an invented backup is generated, no real data): `pip install -r requirements-build.txt`, then
`python -m pytest tests`.

## License

Copyright © 2026 OMAR A ALHWAIRTH.
GNU General Public License, version 3 or later (`GPL-3.0-or-later`): you may use, study, share and
change it; anything built on it must stay free under the same license. See `LICENSE`, and
`THIRD_PARTY_NOTICES.md` for the components it contains and their licenses. The name "Awan" and its
icons are not covered by the license.

Developed by OMAR A ALHWAIRTH.

---

# أوان - أرشفة المحادثات (Awan Chat Archiver)

**[English](#awan-chat-archiver)**

برنامج لويندوز يحوّل نسخة واتساب الاحتياطية المشفّرة تشفيراً تاماً من هاتف أندرويد إلى أرشيف يُفتح
في أي متصفح بعد سنوات، دون واتساب ولا هاتف ولا إنترنت. وكل أرشيف **يُتحقق منه** مقابل قاعدة بيانات
النسخة نفسها قبل اعتماده، ويمكن **البحث** في كل أرشيفاتك معاً. وواجهته بالعربية والإنجليزية.

العلامة التجارية WhatsApp مملوكة لشركة WhatsApp LLC، والبرنامج Awan Chat Archiver غير تابع لواتساب
أو Meta، ولا برعايتهما أو اعتمادهما.

<p align="center"><img src="docs/screenshots/ar-2-result.png" alt="أرشيف نتيجة تحققه سليم، مع جدول التحقق"></p>

اللقطات من نسخة مختلَقة تصنعها الأداة `tools/make_demo_backup.py`، لا من نسخة حقيقية أبداً.

## ما الذي يفعله

1. تختار النسخة (مجلد WhatsApp المنسوخ من الهاتف، أو ملفاً مضغوطاً zip أو tar له)، وتكتب المفتاح
   ذا الخانات الـ64، وتختار مجلد الناتج.
2. يفحص المفتاح أولاً قبل نسخ أي شيء، ثم ينسخ النسخة إلى الأرشيف، ويفك تشفيرها، ويكتب المحرك صفحة
   لكل محادثة بصورها وفيديوهاتها ورسائلها الصوتية ومستنداتها.
3. **يتحقق** من الناتج: لكل محادثة في قاعدة البيانات صفحة فيها رسائلها هي. والأرشيف الذي يفشل لا
   يُعتمد.
4. وإن طلبت: يعدّ **الوسائط اليتيمة** (ملفات لا تشير إليها أي رسالة، وبعضها من رسائل محذوفة)،
   ويبني **فهرس البحث** الذي يبحث في كل أرشيفاتك معاً.
5. **يصدّر** المحادثات التي تختارها ملفات مضغوطة قائمة بذاتها: الصفحات، وما تشير إليه من ملفات
   وحده.

**لا يُحذف شيء أبداً.** إن كان في مجلد الناتج أرشيف سابق نُقل أولاً إلى &lrm;`_Previous\<name>\Run-NN`&lrm;.
وإن فشل التشغيل أو أوقفته نُقل الناتج الجديد إلى &lrm;`_Failed\<name>\Run-NN`&lrm; وعاد الأرشيف السابق إلى
مكانه. وحذف التشغيلات القديمة متروك لك.

**الخصوصية.** لا تحتاج الأرشفة إلى إنترنت (جُرّب على نسخ حقيقية والحاسوب غير متصل)، ولا يُرسل شيء من
نسخك أو أرشيفاتك إلى أي مكان. ولا يتصل البرنامج إلا بـ GitHub، وللتحقق من التحديثات فقط: حين تضغط
*التحقق من التحديثات* في نافذة «حول»، أو عند كل تشغيل إن فعّلت ذلك في الإعدادات (وهو مطفأ). يسأل عن رقم
آخر إصدار، وينزّل ملفه إن اخترت ذلك؛ ولا يرسل رقم إصداره ولا لغته ولا أي معرّف، لكن GitHub يرى الطلب كما
يرى أي زيارة لموقع. والمفتاح لا يُكتب في أي ملف، ويُمسح بعد كل أرشفة. أما الأرشيف نفسه ففيه
رسائلك مقروءة، فاحفظه على قرص مشفّر (BitLocker أو VeraCrypt) أو في ملف 7-Zip مشفّر (AES-256).

## ما لا يفعله

1. **نسخ آيفون** غير مدعومة (المحرك يقرؤها، وهذا البرنامج لا يقرؤها بعد).
2. **النسخ الأقدم** (crypt14 وما قبلها) تُرفض برسالة واضحة.
3. **النسخ المحمية بكلمة مرور أو بمفتاح مرور** لا تُقرأ، لأن مفتاحها على خوادم واتساب. المفتاح ذو
   الخانات الـ64 وحده يعمل.
4. لا ينزّل شيئاً من Google Drive ولا من الهاتف: أنت تنسخ النسخة بنفسك.

## قبل البدء: المفتاح ذو الخانات الـ64

في الهاتف: واتساب › الإعدادات › الدردشات › النسخ الاحتياطي › النسخ الاحتياطي المشفّر تشفيراً تاماً ›
تشغيل › *استخدام مفتاح تشفير من 64 رقماً بدلاً من ذلك* › إنشاء. اكتب المفتاح واحفظه في أكثر من مكان
آمن، فبدونه لا يستطيع أحد فتح النسخة. ثم أنشئ نسخة احتياطية.

النسخة في ذاكرة الهاتف في `Android\media\com.whatsapp\WhatsApp` (مجلدات `Databases` و`Backups`
و`Media`). انسخ مجلد `WhatsApp` كاملاً إلى الحاسوب، أو اضغطه في الهاتف وانسخ الملف المضغوط.

## التثبيت

1. نزّل `Awan_Chat_Archiver_Setup_<version>.exe` من صفحة
   [الإصدارات (Releases)](https://github.com/OmarGHub/Awan_Chat_Archiver/releases). ويُنشر أيضاً
   ملف مضغوط يعمل دون تثبيت.
2. تأكد أن الملف هو المنشور نفسه: بصمته SHA-256 يجب أن تطابق البصمة في ملاحظات الإصدار (الأمر
   تحت هذه القائمة).
3. شغّله. يسأل ملف التثبيت مرة واحدة: لك وحدك (دون صلاحيات المدير، وهو الافتراضي)، أو لكل
   المستخدمين.

لحساب البصمة في PowerShell، داخل المجلد الذي فيه الملف:

```
Get-FileHash .\Awan_Chat_Archiver_Setup_<version>.exe -Algorithm SHA256
```

البرنامج غير موقّع رقمياً بعد، فقد يظهر تحذير «Windows protected your PC»: اختر *More info* ثم
*Run anyway*، بعد مطابقة البصمة.

## الاستعمال

1. **أرشفة جديدة:** النسخة، والمفتاح، ومجلد الناتج، واختيارياً ملف جهات اتصال (&lrm;`.vcf`&lrm;) مصدَّر من
   الهاتف أو من جهات اتصال Google يضيف الأسماء، مع رمز الدولة للأرقام التي بلا رمز. وخيار *تضمين
   المحادثات المخفية* مفعّل في كل أرشفة. وفوق زر *ابدأ الأرشفة* سطر يعرض الإعدادات الحالية، يصير
   أصفر إذا كان هناك ما يصفّي الأرشيف، ويعرض كل تصفية.
2. **بحث:** اكتب الكلمات، ويطابق صور الهمزة والتاء المربوطة والألف المقصورة، ويتجاهل التشكيل والتطويل.
   وانقر نقراً مزدوجاً على نتيجة لتُفتح صفحتها في المتصفح عند الرسالة نفسها. وزر *تصدير المحادثات…*
   يحفظ المحادثات المختارة ملفات مضغوطة.
3. **الإعدادات:** صيغ إضافية (نسخة نصية، JSON)، وتقسيم الصفحات، وخيارات الوسائط، والتصفية (فترة،
   أرقام)، والتوافق مع أقراص FAT، والسجل المفصّل، والتحديثات.
4. **التحديثات:** زر *التحقق من التحديثات* في نافذة «حول» في أي وقت، أو في الإعدادات *التحقق من التحديثات
   عند التشغيل* ومعه *تنزيل التحديث تلقائياً* (وكلاهما مطفأ). ولا يُحتفظ بالملف المنزَّل إلا إذا طابقت
   بصمته SHA-256 البصمةَ التي يسجّلها GitHub له في صفحة الإصدارات، وإلا حُذف. والتثبيت قرارك دائماً،
   وينتظر حتى تنتهي الأرشفة الجارية.

<p align="center"><img src="docs/screenshots/ar-3-search.png" alt="البحث عن كلمة في كل الأرشيفات"></p>

<p align="center" dir="rtl">
<img src="docs/screenshots/ar-1-new-archive.png" width="49%" alt="شاشة أرشفة جديدة مملوءة">
<img src="docs/screenshots/ar-4-settings.png" width="49%" alt="شاشة الإعدادات">
</p>

محتويات مجلد الأرشيف:

<div dir="rtl">

| # | المسار | المحتوى |
|---|---|---|
| 1 | &lrm;`*.html`&lrm; | صفحة لكل محادثة، يكتبها المحرك |
| 2 | &lrm;`Static\tailwind.css`&lrm; | تنسيق الصفحات، فتظهر كما ينبغي دون إنترنت |
| 3 | &lrm;`WhatsApp\`&lrm; | النسخة كما نُسخت من الهاتف، بوسائطها |
| 4 | &lrm;`Text\`&lrm; | نسخة نصية لكل محادثة (إن فُعّلت) |
| 5 | &lrm;`JSON\`&lrm; | نسخة JSON (إن فُعّلت) |
| 6 | &lrm;`Awan\archive.json`&lrm; | متى وكيف صُنع هذا الأرشيف، والتصفية إن وُجدت |
| 7 | &lrm;`Awan\Reports\`&lrm; | `summary.txt` و`verify-summary.txt` و`verify-chats.csv` و`verify-details.txt` و`orphaned-media.csv` |
| 8 | &lrm;`Awan\Database\`&lrm; | قواعد البيانات بعد فك التشفير |
| 9 | &lrm;`Awan\Logs\`&lrm; | `run.log` و`engine.log` |
| 10 | &lrm;`Awan\search.db`&lrm; | فهرس البحث |

</div>

## المحرك: WhatsApp Chat Exporter

قراءة قاعدة بيانات واتساب وكتابة صفحات المحادثات يقوم بهما
[WhatsApp Chat Exporter](https://github.com/KnugiHK/WhatsApp-Chat-Exporter) لصاحبه KnugiHK (رخصة
MIT). والصفحات صفحاته، بقالبه الافتراضي. أما Awan Chat Archiver فواجهة لويندوز حوله، تضيف فحص
المفتاح، والتحقق، ونقل السابق بدل حذفه، والوسائط اليتيمة، والبحث، وتصدير المحادثات.

<p align="center"><img src="docs/screenshots/ar-5-chat-page.png" width="320" alt="صفحة محادثة كتبها المحرك، مفتوحة في المتصفح"></p>

والمحرك المضمّن هو إصداره الرسمي 0.14.0 مع تغييرين (التفاصيل وملفات الرقع في
[docs/ENGINE.md](docs/ENGINE.md)):

1. المستند يظهر باسمه ونوعه وحجمه. وهذا طلب الدمج
   [#296](https://github.com/KnugiHK/WhatsApp-Chat-Exporter/pull/296)، دمجه صاحب المحرك لإصداره
   القادم، وهو مضمّن هنا قبل صدوره.
2. مع &lrm;`--offline` يُنسخ إلى كل أرشيف ملف تنسيق مبني مسبقاً، فلا تنزّل الأرشفة شيئاً. وهذا التغيير
   يبقى هنا وحده، لأن هذا البرنامج يجب أن يعمل دون إنترنت.

والمشاكل التي تظهر عبر هذا البرنامج وسببها المحرك نتحقق منها هنا أولاً، ثم نبلّغ عنها ونصلحها في
مستودعه؛ فلا يلزمك أن تبلّغ عنها هناك بنفسك.

## الإبلاغ عن مشكلة

افتح [بلاغاً (issue)](https://github.com/OmarGHub/Awan_Chat_Archiver/issues/new/choose) واختر
النموذج المناسب. ورقم الإصدار في نافذة *حول*. وإذا فشل التشغيل، فزر *نسخ معلومات التشغيل* ينسخ
الإصدارين والخطأ وأعداد التحقق.

**لا تلصق أبداً مفتاحك ذا الخانات الـ64، ولا أرقام هواتف، ولا أسماء، ولا نصوص رسائل، ولا لقطات
لمحادثات.** وزر *نسخ معلومات التشغيل* يكتب مجلدات المستخدم بأسمائها العامة (`%USERPROFILE%` و`%APPDATA%`
وغيرهما)، لكن اقرأ ما تلصقه قبل النشر: ما خارج تلك المجلدات يُنسخ كما هو.

## البناء من المصدر

ويندوز، وPython من 3.12 إلى 3.14، وInno Setup 6 إن أردت ملف التثبيت. في نسخة من هذا المستودع:

```
Build_Exe.bat
```

كل شيء يُصنع داخل المجلد نفسه: المجلد &lrm;`.venv`&lrm; (مكتبات البناء، تبقى بين الإصدارات)، و`dist`، و`output`
(الملف المضغوط وملف التثبيت وبصمتاهما &lrm;`.sha256`&lrm;). والأمر `Build_Exe.bat /public` يبني الإصدار كما
يُنشر هنا. والمحرك من الملف الذي في المجلد `wheels`، وفي [docs/ENGINE.md](docs/ENGINE.md) طريقة صنع الملف
نفسه من مصدر المحرك.

للتشغيل من المصدر: `pip install -r requirements.txt`، ثم `python -m awan_chat_archiver` من `src`.
وللاختبارات (تُصنع نسخة مختلَقة، بلا بيانات حقيقية): `pip install -r requirements-build.txt`، ثم
`python -m pytest tests`.

## الرخصة

حقوق النسخ © 2026 عمر أحمد الحويرث (OMAR A ALHWAIRTH).
رخصة جنو العمومية، الإصدار 3 أو أحدث (`GPL-3.0-or-later`): لك أن تستعمله وتدرسه وتنشره وتعدّله، وكل
ما يُبنى عليه يبقى حراً بالرخصة نفسها. انظر `LICENSE`، و`THIRD_PARTY_NOTICES.md` للمكونات التي فيه
ورخصها. واسم «أوان» وأيقوناته ليسا ضمن الرخصة.

تطوير عمر أحمد الحويرث.
