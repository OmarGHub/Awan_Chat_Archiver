# Awan Chat Archiver

**[العربية](README.ar.md)**

A Windows program that turns an end-to-end encrypted WhatsApp backup from an Android phone into an
archive you can open in any browser, years from now, without WhatsApp, without a phone and without
the internet. Every archive is **verified** against the backup's own database before it is kept, and
all your archives can be **searched** together. English and Arabic interface.

WhatsApp is a trademark of WhatsApp LLC. Awan Chat Archiver is not affiliated with, sponsored or
endorsed by WhatsApp or Meta.

<!-- Screenshots (from an invented backup, never a real one) go here, in docs/screenshots/. -->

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

**Privacy.** Archiving needs no internet connection and the program sends nothing anywhere (tested
on real backups with the computer offline). The key is never written to any file and is
cleared after every run. The archive itself holds your messages in readable form: keep it on an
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
   (dates, numbers), compatibility with FAT drives, detailed log.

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
