# The engine: WhatsApp Chat Exporter with the Awan fixes

Awan Chat Archiver uses [WhatsApp Chat Exporter](https://github.com/KnugiHK/WhatsApp-Chat-Exporter)
(MIT) to read the WhatsApp database and write the pages. Its source is **not** copied into this
project: `requirements.txt` installs the built wheel in `wheels/`:

`whatsapp_chat_exporter-0.14.0+awan.2-py3-none-any.whl`
SHA-256 `8b8670be08845cdb921fbddf58352e7e1718dae8c0b037e045117b6463aa654c`

## What the wheel holds

The official release **0.14.0** (tag `0.14.0`, commit `5b21ead`, 2026-12-16). It holds every fix
Omar sent upstream and the maintainer merged: #284 (contact cards in LID chats), #285 (captions),
#287 (first media row), #289 (text-copy names on Windows), #291 (JSON as UTF-8), #293
(`--embed-exif` in place), #295 (separated media inside the output), #299 (downloads with a
User-Agent), #300 (a media row with no path), #303 (Previous/Next under `<base href>`), #304 (contact
card links under `<base href>`) and #305 (split chats). On top of it, two changes (the patch files
are in `docs/engine_patches/`):

| # | Change | Upstream |
|---|---|---|
| 1 | A document is shown by its name in place of the word "here" in the template's sentence, coloured and underlined, with `dir="auto"`, in its own box inside the bubble with the file's type and size ("PDF · 1.45 MB"); the caption under the box; a missing document shows its name; `file_name`, `file_size` and `file_type` in the JSON output | pull request #296, **merged upstream** in `dev` (`7f7d370`, 2026-12-17) for the release after 0.14.0. Applied here onto 0.14.0 as one commit, with the sentence of the merged version ("File can't be displayed here; check:"), so the pages already read as the next release will write them |
| 2 | **Awan's own change, kept here only:** with `--offline` and the default template, a stylesheet built ahead from the template with Tailwind CSS 4.3.5 (`static/tailwind.css`, 15,139 bytes, with Tailwind's MIT notice) is copied to the offline folder and linked. Nothing is downloaded when archiving or when a page is opened, and the pages need no script. This program passes `--offline Static`. | not proposed: in issue #238 the maintainer chose to download Tailwind's browser runtime (JavaScript) from cdnjs, and W3.CSS from w3schools, when the export is made; the export stops if it cannot. Omar's rule (2026-12-12, 2026-12-16): the program must work without internet, whatever happens to a site. Pages also open faster (a 29 MB page: 7.6 s instead of 12.2 s in Chrome) and look the same, pixel for pixel |

and the version `0.14.0+awan.2`, shown in the About window. (`awan.1`, app 0.1.22 to 0.1.26, had the same two changes with the sentence of #296 before it was merged: "The file cannot be displayed here, however it should be located at".)

History: `awan.1` to `awan.8` (app 0.1.0 to 0.1.20) were built on `dev` `85836c2` with up to ten
fixes; `0.14.0rc2+awan.9` (app 0.1.21, not released) on `dev` `3188a93`. Since 0.14.0, pages carry
`<base href="WhatsApp/">` (#274): media links are relative to the media folder.

## Rebuilding the stylesheet (change 2)

When `whatsapp.html` changes (a new class, or a new colour in its `@theme` block):

```
npm install tailwindcss@4.3.5 @tailwindcss/cli@4.3.5
python scripts/tailwind/build_stylesheet.py <path>/node_modules/.bin/tailwindcss
```

The script takes the `@theme` block from the template itself, so the two cannot drift apart. The
engine's test `tests/test_offline_prebuilt_css.py` fails if a colour of the template's theme, or
one of its main classes, is missing from the stylesheet.

## Making the same wheel from source (optional, for anyone who wants to check it)

```
git clone https://github.com/KnugiHK/WhatsApp-Chat-Exporter.git
cd WhatsApp-Chat-Exporter
git checkout -b awan-release 0.14.0
git am <path>/docs/engine_patches/000[1-2]-*.patch
```

Then change the version line in `pyproject.toml` from `version = "0.14.0"` to
`version = "0.14.0+awan.2"`, and:

```
git commit -am "Awan release: version 0.14.0+awan.2"
python -m pip wheel --no-deps -w wheels .
```

## When upstream merges or releases

1. When the release after 0.14.0 comes out (it holds #296), change 1 drops out and the engine is the release with change 2
   alone on top of it. Change 2 stays unless upstream ships a stylesheet itself.
2. The app's test `test_archive_needs_no_internet` closes every network route while archiving: any
   download a new engine tries makes it fail.
3. Before any engine change is shipped: run the tests, then archive real backups and check that the
   verification result is OK. Only then raise the app version and release.
4. If upstream development stops, the MIT license allows continuing the fork.
