# Third-party components

Awan Chat Archiver is free software under the GNU General Public License, version 3 or later
(see `LICENSE`). The program you install also contains the components below, each under its own
license. The full license texts are in the `licenses` folder next to the program (copied at build
time from each component), and the source code of each is available at the address given.

| # | Component | Used for | License | Source |
|---|---|---|---|---|
| 1 | WhatsApp Chat Exporter 0.14.0, Copyright (c) 2021-2026 Knugi, with two changes by OMAR A ALHWAIRTH (upstream pull request #296, merged for the release after 0.14.0, and a prebuilt stylesheet for the pages; listed in docs/ENGINE.md) | The engine: reads the WhatsApp database and writes the archive pages | MIT | https://github.com/KnugiHK/WhatsApp-Chat-Exporter (changes: docs/engine_patches in this project) |
| 2 | Qt 6 and Qt for Python (PySide6) | The window | LGPL-3.0 | https://www.qt.io, https://code.qt.io/cgit/pyside/pyside-setup.git |
| 3 | PyCryptodome | Decrypting crypt15 backups | BSD-2-Clause, Unlicense | https://github.com/Legrandin/pycryptodome |
| 4 | javaobj-py3 | Reading the key file format | Apache-2.0 | https://github.com/tcalmant/python-javaobj |
| 5 | Jinja2, MarkupSafe | Page templates (used by the engine) | BSD-3-Clause | https://github.com/pallets |
| 6 | tqdm | Progress (used by the engine) | MPL-2.0 and MIT | https://github.com/tqdm/tqdm |
| 7 | piexif | Message dates in photo data (optional setting) | MIT | https://github.com/hMatoba/Piexif |
| 8 | Pillow | Images (optional settings) | MIT-CMU | https://github.com/python-pillow/Pillow |
| 9 | Python | Runtime | PSF License | https://www.python.org |
| 10 | Tailwind CSS 4.3.5, Copyright (c) Tailwind Labs, Inc. (a stylesheet generated from the engine's template, in the engine's `static` folder and copied into every archive as `Static/tailwind.css`, with its license at the top) | The look of the archive pages, without internet | MIT | https://github.com/tailwindlabs/tailwindcss |
| 11 | PyInstaller bootloader | Starting the program | GPL-2.0 with a bootloader exception | https://github.com/pyinstaller/pyinstaller |

Qt and PySide6 are used as separate libraries (the `.dll` files in the program folder); under the
LGPL you may replace them with your own compatible build.

WhatsApp is a trademark of WhatsApp LLC. Awan Chat Archiver is not affiliated with, sponsored or
endorsed by WhatsApp or Meta.
