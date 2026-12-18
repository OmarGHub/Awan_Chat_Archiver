# Changelog

## 0.1.28 (2026-12-18), engine 0.14.0+awan.2

From the repository session, after the first public release (0.1.27): the published files held
`_internal/whatsapp_chat_exporter-0.14.0+awan.2.dist-info/direct_url.json`, which pip writes when it
installs from a local wheel, with that wheel's folder on the build computer.
- `build/build.py` 1.4.0, new step 6 "Privacy" before the zip and setup file: removes every
  `direct_url.json` from the program folder's package metadata, then runs
  `tools/privacy_check.py --built` over the program folder; any finding stops the build with nothing
  zipped.
- `tools/privacy_check.py` 1.2.0, `--built`: a built program is mostly other people's files, so it
  looks for what the build computer could leave: its own folders (source, build folder, and on
  Windows the user's home), with back or forward slashes or as a file:/// URL, in every text file
  and package metadata file, and any file:// URL in package metadata. Upstream text in the metadata
  (the engine's README, with example paths and keys) is not flagged. Checked on the Linux build:
  the leftover file was the only finding, and nothing else in the program folder, binaries
  included, holds a build folder.
- New test.

From the repository session's look at the published 0.1.27:
- Under the backup's path, its size in the unit that fits it ("74 KB", "1.15 GB" in place of
  "0.0 GB") and its files counted in each language's form (Arabic: ملف واحد، ملفان، 6 ملفات،
  2,597 ملفاً، 100 ملف). `widgets.size_text()` (moved from the export dialog) and `files_text()`.
- Search results: the archive, chat, date and sender columns as wide as their longest text (up to
  320 points for a name), measured after the style sheet applies; the date was cut and names wrapped.
- `tests/screens.py` uses the program's own look (`app.apply_look()`: windows11 on Windows, Fusion
  elsewhere), so screenshots look like the program.
- `tools/make_demo_backup.py` and the test backup call `waencrypt` from the Python's own folder
  (the build environment's Scripts), not from PATH.
- New tests: sizes and file counts in both languages, search columns.

Updates (Omar's design; nothing is asked of GitHub unless the user wants it):
- Settings, new card "8. Updates": "Check for updates at start" and under it "Download the update
  automatically", both off by default; the second can be chosen only with the first.
- About: "Check for updates" (works at any time), the build date, and a link to the Releases page.
  Its line on privacy now says the program contacts GitHub only to check for updates.
- A bar under the tabs: a newer version is available (Release notes, Download the update, Later);
  downloading, with Cancel; downloaded and its fingerprint matches (Close the program and install,
  or for a copy that runs without installing, Open the folder); the fingerprint did not match, so
  the file was deleted; no fingerprint to check it with, so it was not downloaded; or the download
  stopped (Try again).
- `update.py` 1.0.0: one request for the latest release (no version, language or id is sent; GitHub
  requires a User-Agent). The file is the setup program when this copy was installed (its
  uninstaller is beside it), else the zip; saved in the local Updates folder, which keeps only the
  newest; checked against the SHA-256 GitHub records for it, or the one in the release notes.
  Nothing is checked or downloaded while an archive is being made, and installing waits for it to
  finish. Without internet the check gives up quietly after 8 seconds.
- `build.py` writes the build date for the About window.
- New tests: a local server plays GitHub (the release, its files, a wrong fingerprint, none, no
  internet, cancelling), the settings' rule, and that nothing is asked when the settings are off.
  87 tests.

## 0.1.27 (2026-12-17), engine 0.14.0+awan.2

- Engine `0.14.0+awan.2`: the same two changes on the official 0.14.0, with pull request #296 as it
  was merged upstream (`dev` 7f7d370): a document's box says "File can't be displayed here; check:"
  before its name, as the next release will. Nothing else in the pages changes (the same classes,
  so the prebuilt stylesheet is byte for byte the same). Nothing in the program reads that sentence
  (exports take the links, the search index reads the JSON and the database, verification looks for
  message texts); one test expected the old words and now expects the new ones.
- The verification table's status column fits its longest name in both languages (one width for
  both); sized to its contents, it was measured before the style sheet applied and cut "Matched by
  number and content" on a 1300-point window (seen by the repository session). New test. 74 tests.
- The last change before the first public release (Omar's decision): later upstream changes wait for
  the release after it.

## 0.1.26 (2026-12-17), engine 0.14.0+awan.1

For the README's screenshots (asked by the repository session):
- `tools/make_demo_backup.py` 1.0.0: an invented backup that reads like an ordinary phone: five chats
  in Arabic and English (two of them groups), three photos with captions, a PDF document and a
  shared contact card, invented names and +1 555 01xx numbers, none of the test backup's odd cases.
  Encrypted with the test key; writes `Awan_Demo_WhatsApp_Backup.zip`, ready to archive, and prints
  the key. Needs wa-crypt-tools and Pillow (the build environment has both).
- `tests/screens.py --demo`: every screen in both languages from that backup, with one archive and
  the windows as in the public build. The folders it shows name no one: `Awan_Demo` at the root of
  the drive (removed at the end; the run stops if it already exists). The running screen shows the
  run's own counts.
- New test: the demo backup archives cleanly (five chats verified, nothing missing or orphaned, its
  media in place, search in both languages). 73 tests.

## 0.1.25 (2026-12-17), engine 0.14.0+awan.1

From the repository session's review of the 0.1.24 kit, before the first public release:
- "Copy run details" writes the user's own folders as `%USERPROFILE%`, `%APPDATA%`, `%LOCALAPPDATA%`
  and `%TEMP%`, so text pasted in a public bug report does not show the Windows user name
  (`config.hide_user_paths()`; paths outside the user's folder stay as they are).
- The key's note says what the program does: the key is cleared after every run (it said "when the
  window closes").
- `tools/awan_compare_index.py` 1.0.1: both archive folders are required; no folder of a real
  computer is written in it.
- `tools/privacy_check.py` 1.1.0 also stops any path on a drive letter (only Windows and Program
  Files pass); the build notes name "the build folder" instead of one.
- `docs/ENGINE.md`: the stylesheet section is change 2, as the list above it says.
- New tests: user folders hidden, a drive path found, the kit's source clean. 72 tests.

## 0.1.24 (2026-12-17), engine 0.14.0+awan.1

- The result screen shows the program and engine versions at the bottom too, as every other screen
  of a test build does (its footer is made anew for every outcome, so it had none). Seen by Omar on
  a screenshot of a result, which did not say which version made it.
- New test: the version note on every screen, and exactly once on the result screen however many
  times it is shown. 68 tests.

## 0.1.23 (2026-12-17), engine 0.14.0+awan.1

- The search index covers every text message in the archive's pages. It is still built from the
  engine's JSON output, then completed from the database: a text message the archive was asked to
  include, whose page is in the archive, and which the JSON did not bring, is added (chat name from
  its page's title, a group sender by number). Found by comparing two real archives: the engine
  before 0.14.0 named per-chat JSON files by chat name only, so chats of the same name overwrote one
  another, and whole chats (their pages fine and verified) were left out of the search in every
  archive made with 0.1.0 to 0.1.20. Upstream fixed this in 0.14.0 (07170cf); the completion keeps
  the search whole if the JSON ever falls short again, and says so in run.log and summary.txt
  ("added from the database"; `index_added_from_database` in archive.json).
- `verify.text_messages()`: the text messages the archive was asked to include, with the run's
  filters. `search.build()` returns (indexed, added from the database).
- New test: a chat's JSON file removed before indexing; its messages are found by a search and open
  their page, and the index holds as many messages as with the whole JSON. 67 tests.

## 0.1.22 (2026-12-16), engine 0.14.0+awan.1

- Engine built on the official WhatsApp Chat Exporter **0.14.0** (released 2026-12-16). Every fix
  Omar sent upstream is in it (#284, #285, #287, #289, #291, #293, #295, #299, #300, #303, #304,
  #305), and so is the maintainer's security fix (a path in a backup can no longer lead outside its
  folder). Only two changes stay on top: #296 (a document's name, type and size; held upstream for
  the next release) and Awan's prebuilt stylesheet, so archiving needs no internet and pages open
  without any script.
- Pages now carry `<base href="WhatsApp/">` (upstream #274): media links are relative to the media
  folder. Contact cards and the Previous/Next links of a split chat work with it (#304, #303), also
  in a new tab.
- Export chats reads the page's `<base href>` and resolves the links after it as a browser does
  (the stylesheet before it stays the page's own); a `<base>` outside the archive is not followed.
  Media "not downloaded" (the engine's new wording for a row without a path) counts as missing.
- A split chat no longer loses its last message when a new page starts, and a one-page chat no
  longer links a missing page (#305; the program splits pages only if Settings ask for it).
- New tests: archiving with every network route closed (any download would make it fail); every
  media link in every page relative; a media row without a path in the invented backup; links after
  `<base href>` in an export. 66 tests.
- The 0.1.21 kit (engine 0.14.0rc2+awan.9) was not released: it is superseded by this one.

## 0.1.21 (2026-12-12), engine 0.14.0rc2+awan.9

- Engine rebuilt on upstream `dev` 3188a93 (`0.14.0rc2+awan.9`). Upstream merged two of Omar's fixes
  (#285 captions, #295 separated media), so they are no longer patches here; the other open pull
  requests (#284, #287, #289, #291, #293, #296) are applied as patches, see `docs/ENGINE.md`.
- The pages keep a stylesheet built ahead (Omar's choice). Upstream now makes `--offline` download
  Tailwind's browser runtime (JavaScript) from cdnjs when the export is made, stopping the export if
  it cannot, and the pages build their styles in the browser each time they open. The engine here
  carries its own change instead: the template's stylesheet built with Tailwind CSS 4.3.5 (the
  template moved to Tailwind 4) is copied to `Static\tailwind.css` and linked. Archiving needs no
  internet, the pages need no script, and they open faster (a 29 MB page: 7.6 s instead of 12.2 s
  in Chrome); a page looks the same, pixel for pixel, as with the runtime.
- The self-test checks that the stylesheet is the Tailwind 4 build. The whole-archive test checks
  that `Static` holds only `tailwind.css` (no `w3.css`, no `tailwindcss.js`) and that no page loads a
  script from cdnjs.

## 0.1.20 (2026-12-11), engine 0.14.0rc2+awan.8

- A thin orange line no longer stays after the export reminder when its text changes (plural to
  singular on choosing one chat). It was the ClearType edge of a letter of the previous text: only
  the label was drawn again. A coloured box is now drawn again whole when its text changes, and so is
  the export summary. (Omar confirmed: the line went away when the window was resized.)
- The Messages, Size and Missing columns are as wide as their largest possible value from the start.
  They fitted their numbers only when counting ended, so counts kept from an earlier opening were
  cut ("43,6…", "4.13 …").

## 0.1.19 (2026-12-11), engine 0.14.0rc2+awan.8

- The export summary is a numbered list: one number per line, its name on one side and its value on
  the other, with what it means under the name in small text (size, free space on the drive, media
  missing from the archive itself, links that do not find their file). Before, the numbers were in
  one line separated by dots, and in right-to-left text it was not clear which number went with
  which word. The links line is shown only when there are such links, in the warning colour.
- A file whose name has a # ("Invoice #12.pdf", common for documents) was cut at the # when its link
  was read, counted as a link without a file, and left out of the export. The name is now taken
  whole first.

## 0.1.18 (2026-12-11), engine 0.14.0rc2+awan.8

- Wrapped text no longer has the end of a line cut by the edge of its box at some window widths
  (Omar saw "أنت" cut at the end of the export reminder). Qt wraps an Arabic line to a width the
  shaped line can still pass by a few pixels; every wrapped text now has 6 pixels of room on both
  sides (`WRAP_MARGIN` in `widgets.py`). A test draws the reminder at 67 widths in both languages and
  checks that no line touches the edge (18 widths did before).

## 0.1.17 (2026-12-11), engine 0.14.0rc2+awan.8

- Export chats no longer freezes the window on a large archive (Omar's archive: 1,173 chats, pages up
  to 117 MB). The button took long to open the window and then the Search tab stopped responding,
  because the chats were listed on the window's own thread (a title read from every page), and the
  background counting searched each page whole: one search over a 100 MB page held Python's lock for
  seconds. Now the window opens at once and lists and counts in the background; pages are read in
  pieces of 2 MB cut before a message; the names come from the search index where it has them; the
  counts are kept per archive (`%LOCALAPPDATA%\Awan\Awan_Chat_Archiver\Cache`), so the next opening
  shows them at once, and counting stopped half way goes on from there. A line under the list shows
  the counting ("Counting messages and files: 1,200 of 4,681 chats"); choosing and exporting need not
  wait for it.
- The Messages and Size columns no longer cut their numbers ("26,2…").

## 0.1.16 (2026-12-11), engine 0.14.0rc2+awan.8

- Export chats: one chat, or several, from an archive, to send or keep on its own. Each chat goes in
  its own zip file, or all the chosen chats in one (a picture shared by two chats is then stored once,
  and an index page links to each chat). A zip holds the chat's pages, their stylesheet
  (`Static/tailwind.css`) and only the files its pages link to, at the same paths, so the page opens
  with its media on any computer, without internet and without the program.
- The files to take are read from the pages' own links. Media missing from the archive itself shows
  on the page as it does in the archive; it is counted before the export and listed, numbered, with
  date, time and sender (and a document's name), in "Missing media.txt" inside the zip. A link whose
  file has gone from the archive folder does not stop the export; it is counted and listed too.
- The window: the archive, one file per chat or one for all, a list of the chats with their messages,
  size and missing media (counted in the background), a name filter with Select all / Clear
  selection, the folder (by default `Exports` next to the archive folder, never inside it), the size
  and the free space on the drive before starting, and a privacy reminder every time. A zip is
  written under a temporary name and renamed when complete; an existing file is never overwritten
  (`_2`, `_3` ...); Stop keeps the chats already exported. At the end, a numbered report.
- Opened from Search ("Export chats…": the selected result's chat, or the chat chosen in the filter,
  comes selected) and from Manage archives (the selected archive). The archive itself is not changed.

## 0.1.15 (2026-12-11), engine 0.14.0rc2+awan.8

- A period given backwards (the first date after the second) is refused with a message, in Search
  and in Settings; before, the search simply found nothing, as if the button did not work. Each
  date's calendar also keeps to its side of the other date.
- An error in the window is no longer silent: it is shown with where its details are, and written
  to `%LOCALAPPDATA%\Awan\Awan_Chat_Archiver\Logs\errors.log` (the built program has no console).

## 0.1.14 (2026-12-11), engine 0.14.0rc2+awan.8

- Date fields can be picked from a calendar: the search period and the archive date range in
  Settings. Each field can still be typed as YYYY-MM-DD; its calendar button opens a month with
  Today and Clear (empty means no limit). In Search, an empty field's calendar opens on the month of
  the newest message in the chosen archives, and that day is shown in bold. Arabic month and day
  names with digits 0-9, weeks from Sunday, and no red "weekend" days.

## 0.1.13 (2026-12-11), engine 0.14.0rc2+awan.8

- Search: a selected result is readable. On Windows 11 the selected row has a light fill, but the
  message column took the style's highlighted-text colour (white). Selected rows in every table now
  use one light fill (#CCE8FF, as in File Explorer) with the normal dark text, the message column
  included.

## 0.1.12 (2026-12-11), engine 0.14.0rc2+awan.8

- A document is drawn in its own box inside the bubble, as WhatsApp does (engine fix 10): the
  engine's sentence in small grey text, the document's name as the link on its own line, and the
  file's type and size under it ("PDF · 1.45 MB"). Its caption stays under the box, in the bubble's
  own colours, so the file and what was written about it are told apart.

## 0.1.11 (2026-12-10), engine 0.14.0rc2+awan.7

- A document keeps the engine's own sentence, with its name in place of the word "here": "The file
  cannot be displayed here, however it should be located at <name>" (Omar's choice: the smallest
  change to the engine's template). The name is still the coloured, underlined link, and an Arabic
  name keeps its right-to-left order inside the English sentence (`dir="auto"`).

## 0.1.10 (2026-12-10), engine 0.14.0rc2+awan.6

- A successful run no longer leaves an empty `.awan_staging_<number>` folder next to the output. The
  folder holds the decrypted databases only until stage 4 moves them into the archive; it was removed
  after a failed run but not after a successful one (since 0.1.0). A leftover one is empty and can be
  deleted by hand.

## 0.1.9 (2026-12-10), engine 0.14.0rc2+awan.6

- The archive pages work without internet (engine fix 9, `docs/ENGINE.md`). The engine's template
  loaded its look (Tailwind) from `cdn.tailwindcss.com` every time a page was opened: without
  internet, or if that address ever changes or goes away, the pages showed the messages with no
  layout. Now a stylesheet built from the template is copied into each archive as
  `Static\tailwind.css`, and the pages link it. Nothing is downloaded, at export or when reading.
- A document's name is coloured and underlined, so that it reads as the link that opens it
  (Tailwind's base style takes both away from every link).
- Archives made before 0.1.9 still load Tailwind from the internet; archiving again gives them the
  stylesheet.

## 0.1.8 (2026-12-10), engine 0.14.0rc2+awan.5

The first archive with 0.1.7 stopped in stage 5 (code 70): the engine could not write an emoji to the
JSON files. Nothing was lost: the output went to `_Failed` and the previous archive came back.

- Engine fix 8 (`docs/ENGINE.md`): JSON files and the engine's debug log are written as UTF-8. They
  used the system's default encoding, the ANSI code page on Windows (cp1256 on Arabic Windows), which
  cannot hold an emoji.
- The program runs in Python's UTF-8 mode (set in the PyInstaller spec), so nothing depends on the
  Windows code page; the self-test has a "utf-8" line and fails the build if the mode is off.
- When a run fails, its last log line ("Previous archive moved back") went into the restored
  previous archive's `run.log`; it now goes into the failed run's own log, and the previous archive
  is not touched at all.

## 0.1.7 (2026-12-10), engine 0.14.0rc2+awan.4

- A document is shown by its name (engine fix 7, `docs/ENGINE.md`): its title as WhatsApp shows it,
  or the file's own name, is the link that opens it, instead of "The file cannot be displayed here,
  however it should be located at here". A missing document shows its name after "The media is
  missing".
- Search finds documents by their name too; the result opens the page at the document.
- Leaving Settings with changes not saved asks first: "Do you want to save your changes to the
  settings?" with Save, Don't save and Cancel (the buttons Windows uses). It asks on another tab, on
  the language button and on closing the window; "Restore defaults" counts as a change. Save from
  the question shows no "Settings saved." after it, and a wrong date keeps you in Settings.
- A run that ends while another tab is open (Search or Settings) no longer pulls the window to the
  result; the result waits under "New archive".

## 0.1.6 (2026-12-10), engine 0.14.0rc2+awan.3

- Engine rebuilt (`docs/ENGINE.md`): pull request #285 as the maintainer reworked it and with the
  document caption fix (`6ec9f80`): a document's caption now comes from
  `message_media.media_caption`, and its title (file name) is no longer shown as if it were the
  caption. Before, captions of many documents never appeared.
- Three more engine fixes, found while testing it: the first media message of every export was
  drawn as plain text, without its file (fix 4); "Message date inside photo data (EXIF)" alone
  stopped the export (fix 5); "Separate copy per chat" stopped the export (fix 6). Every media
  option in Settings now has a test that runs a whole archive with it.
- Verification samples what the pages show: for a document, its caption, not its title. Without this,
  a chat whose only sample was a document title would be reported "not matching" with the new
  engine; and lost document captions are now caught.
- The free-space check also counts the EXIF and date-in-file-name options, which copy the media too.
- The invented test backup stores documents like real phones (title in `text_data`, caption in
  `message_media.media_caption`).

## 0.1.5 (2026-12-10), fixes from the first real archive

The first archive of a real backup stopped in stage 5, and the failed
output could not be moved to `_Failed`. Both causes are fixed:

- Engine 0.14.0rc2+awan.2 (fix 3, `docs/ENGINE.md`): the text copies took the chat name as the file
  name, removing only "/". A group named with "*" stopped the whole export on Windows
  (`OSError: [Errno 22] Invalid argument`). Characters Windows does not allow, control characters and
  trailing spaces and dots are now removed, device names such as CON get an underscore, and an empty
  name falls back to the chat's ID. Page and JSON names were already safe.
- The message database opened in stage 4 to check it was left open (a `with` block on an SQLite
  connection commits but does not close it). Windows then refused to move the output folder, even
  by hand, while the program was open. It is now closed right after the check; a test lists the files
  the program holds open in the output folder when it rolls back, and there must be none.
- Moving a failed output to `_Failed` is tried again for about 40 seconds (a virus scanner or the
  search indexer may hold a new file for a moment). If it still cannot move, the result says so
  truthfully: the output stays in its folder, rename or move it yourself. (Before, it said the run
  stopped before anything was written.)
- The output of a run that did not succeed (an `Awan` folder with no `archive.json`) is no longer taken
  for a previous archive: the setup screen says so and the run refuses it until it is renamed.
- The free-space check counts "Separate copy per chat" (the media copied a second time).
- The settings line on the setup screen also shows "Separate copy per chat", "Message date inside
  photo data (EXIF)" and "Date in media file names" when they are on.
- The invented test backup has a group named "* Office: A/B? *"; five new tests.

## 0.1.4 (2026-12-10), taskbar link by the exe's path

- The program no longer sets an explicit AppUserModelID, and the shortcuts carry none. Windows joins
  the window to its exe by path, so the taskbar shows the program's icon and pinning works the same
  in the installed copy and in the zip copy (in 0.1.3 the zip copy set an ID that no shortcut carried,
  so pinning it might not follow the program).
- The icon test checks the shortcuts to the program's exe only, not every line of `[Icons]`.

## 0.1.3 (2026-12-10), the program's own icon

- The program has its own icon (`build/awan.ico`, from the Awan icon family 1.0.0): every size from
  16 to 256, with its own simpler drawing for 16, 20 and 24. It is the icon of the exe, the window,
  the setup file and its shortcuts.
- Taskbar: the Start menu and desktop shortcuts now carry the same AppUserModelID as the program
  (`Awan.ChatArchiver`), so Windows joins the window to its shortcut. Before, the taskbar showed a
  generic icon and pinning did not follow the shortcut.
- The window takes its icon from `awan.ico`, or from the exe itself if the file is missing; the
  build warns when `build/awan.ico` is missing instead of skipping it silently.
- "WhatsApp is a trademark of WhatsApp LLC" is added to About, to the License item of «Before you
  start» and to the READMEs. The terms text changed, so it is shown once more for acceptance.
- Self-test: a new "icon" line (awan.ico with every size). Four new tests for the icon and the
  shortcuts.

## 0.1.2 (2026-12-10), «Before you start» terms

- A «Before you start» window (8 numbered items: backups, encryption key, nature of the program,
  your responsibility, privacy, disclaimer, license, acknowledgement) is shown before the main
  window until it is accepted. The checkbox is enabled only after the text is read to its end;
  «I do not agree» closes the program.
- The installer shows the same text in its language instead of the GPL text, with the same
  scroll-to-the-end acceptance; accepting there is recorded so the window does not ask again.
- Acceptance is kept in `%APPDATA%\Awan\terms_accepted.json` with a fingerprint of the text:
  any change to the text asks again.
- The GPL text and the licenses of the bundled components stay in `licenses\` and in About.

## 0.1.1 (2026-12-10), build kit like the other Awan tools

- Delivered as `Awan_Chat_Archiver_Build_Kit_<version>.zip`: extract over the build folder
  (keep `.venv`) and run `Build_Exe.bat`; everything is built inside that folder.
- The engine comes from a wheel in `wheels\` (no git, no tag on the fork needed to build).
- A privacy check stops a kit holding phone numbers, user folders, e-mail addresses or a real key.
- Settings and archive files are written with plain line ends on Windows too.
- No change in what the program does.

## 0.1.0 (2026-12-10), first version

- New archive from an Android end-to-end encrypted backup (crypt15, 64-digit key): a folder or a
  zip / tar file. The key is checked first, before anything is copied or moved.
- Eight numbered stages; nothing is ever deleted: a previous archive goes to `_Previous`, a failed or
  stopped run to `_Failed`, and the previous archive comes back.
- Verification of every chat against the database, aware of filters; numbered reports.
- Orphaned media report; search index with Arabic spelling variants, across several archives;
  opening a result at its message.
- Settings: plain text and JSON copies, page splitting, media options, filters (dates, numbers),
  FAT compatibility, detailed log. Any filter is shown before starting and written in the reports.
- English and Arabic window; one window only.
- Engine: WhatsApp Chat Exporter 0.14.0rc2 with the fixes of pull requests #284 and #285.
