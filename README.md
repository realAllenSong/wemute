<p align="center">
  <img src="docs/images/icon.png" width="88" alt="Wemute logo" />
</p>

<h1 align="center">Wemute</h1>

<p align="center">
  Free, open-source file converter for the Mac.<br/>
  Drop in any files, read one sentence, convert.<br/>
  Everything runs on your Mac: no account, no uploads, no cloud.
</p>

<p align="center">
  <a href="README.zh.md">中文文档</a> · <a href="https://wemute.entropinia.com">Website</a> · <a href="https://github.com/realAllenSong/wemute/releases/latest">Download</a> · <a href="docs/cli.md">Command line</a>
</p>

<p align="center">
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-AGPL--3.0-blue.svg" alt="AGPL-3.0 License" /></a>
  <img src="https://img.shields.io/badge/platform-macOS%2014%2B%20·%20Apple%20Silicon-brightgreen" alt="Platform: macOS 14+ on Apple Silicon" />
  <a href="https://github.com/realAllenSong/wemute/releases/latest"><img src="https://img.shields.io/github/v/release/realAllenSong/wemute?color=orange" alt="Latest release" /></a>
  <a href="https://github.com/realAllenSong/wemute/releases"><img src="https://img.shields.io/github/downloads/realAllenSong/wemute/total?color=blue" alt="Downloads" /></a>
</p>

<p align="center">
  <a href="https://www.opensourcealternatives.to"><img src="https://www.opensourcealternatives.to/badge-osa.svg" alt="As seen on Open Source Alternatives" height="20" /></a>
</p>

<p align="center">
  <img src="docs/images/demo.gif" width="760" alt="Wemute: an empty window, six mixed files described in one sentence per kind, the image menu with formats and photo tools, the ⌘K tool search, and all six files converted" />
  <br/><sub>Real screenshots of Wemute 0.7.1 on macOS 15. The conversions in the last frame really ran on an M3 Max; only the cross-fades are added.</sub>
</p>

---

Wemute is a converter for the Mac. Drop in a mix of files: each kind gets one
line, such as *Convert 3 images to [WebP ▾]*. Change the format in the line,
press **Convert**, and the results appear next to the originals.

It handles images, video, audio, Word, Excel, PowerPoint, Pages, Numbers,
Keynote, PDF, e-books, archives, fonts and data. It adds photo and scanning
tools built on Apple's Vision framework, and a command line that turns any
file into text a language model can read.

Wemute is AGPL licensed. It is an open-source, offline alternative to
Permute, CloudConvert, Convertio, iLovePDF and other online converters. See how
it compares with [other open-source converters](https://wemute.entropinia.com/open-source-file-converter-mac)
and with [Permute](https://wemute.entropinia.com/permute-alternative).

## Why use Wemute

- **Mixed files in one go.** You can drop photos, video, recordings, Office and
  iWork files, PDFs, e-books, fonts and archives in together. Wemute groups them
  by kind and you choose a format for each group. It has over 100 formats and tools.
- **Compress to a size you choose.** Say you need a file under 2 MB. Wemute
  compresses it losslessly if that is enough. Otherwise it tries different
  quality settings and picture sizes, compares each result with the original and
  keeps the closest match. If 2 MB can't be reached, the card shows the smallest
  usable size in red. In PDF and PowerPoint files only the pictures are compressed.
- **Compressed files open on any device.** HEIC is saved as JPEG, HEVC and HDR
  video as H.264 MP4, and Opus as AAC, so you can send them to someone on
  Windows or Android.
- **Voice denoising.** I tested it on 11 real noisy recordings: speech
  intelligibility (STOI) went from 0.812 to 0.875, the same as the model's own
  code. That code sometimes left the last half second of a long file silent;
  Wemute fixes this, and doesn't need PyTorch.
- **Command line and MCP.** `wemute extract` turns PDFs, scans, spreadsheets,
  slides with speaker notes, e-mails with attachments, and archives into Markdown.
  With `wemute mcp`, Claude Code, Codex and Cursor can use the same tools.
- **Everything runs on your Mac.** Files are never uploaded and you don't need an
  account. The app is free, with no watermark, and doesn't keep a list of the
  files you converted.

### Small details

| Situation | What Wemute does |
|---|---|
| A ZIP made on a Chinese Windows PC | Shows the Chinese file names correctly |
| A CSV with postcodes or ID numbers | Keeps leading zeros, and stores numbers of 16 digits or more as text so Excel doesn't round them |
| A page photographed at an angle | Restores the page's real proportions. An A4 test page tilted by 32° came out at 1:1.412; real A4 is 1:1.414 |
| A two-column scan | Reads the left column to the end, then the right |
| A PDF with some scanned pages | Runs OCR on the scanned pages and leaves the others alone |
| An HDR clip from an iPhone | Maps it to standard range for H.264, so it doesn't look grey |
| A HEIC photo with a date and a place | Keeps both in the JPEG |
| A photo from 2019 | Gives the converted file the same 2019 date, so sorting still works |
| Several files with the same name | Numbers the new ones and never replaces a file |
| One damaged file in a batch | Converts the rest; you can retry the damaged one |
| A burst of nearly identical shots | Copies the likely duplicates and blurry ones to a review folder with a report. The originals are not moved or deleted |
| A workbook with several sheets | Writes one CSV per sheet |
| A conversion you stop halfway | Leaves no half-finished file behind |
| A model download that stalls | Moves to a mirror after 30 seconds and continues where it stopped |
| An update that won't open | Puts the version you had back |

## What's new in v0.9

- **Make smaller (v0.9.0).** Pick a size for any file (200 KB to 25 MB, or
  your own) or "smallest with no visible loss". A 1-minute 1080p interview went
  from 19.4 MB to 9.1 MB and stayed 1080p. An iPhone photo went from a 1.2 MB
  HEIC to a 941 KB JPEG.
- **Denoise voice (v0.8.0).** Drop a speech recording and get it back without the
  background noise (ClearerVoice MossFormer2, on the CPU). It scored the same as
  ClearerVoice's own code on 11 real noisy recordings.
- **Wemute for AI agents (v0.7.4).** `wemute mcp` is an MCP server, so Claude Code,
  Codex, Cursor, Claude Desktop and other agents can read and convert files
  with Wemute. **Settings › Integrations** also installs a `wemute` skill
  that teaches Claude Code and Codex the command line. See
  [docs/cli.md](docs/cli.md#wemute-mcp--wemute-for-ai-agents).

Every release: [Changelog](CHANGELOG.md) · [GitHub Releases](https://github.com/realAllenSong/wemute/releases).

## Features

### Convert almost anything

| Files | Become |
|---|---|
| Images: HEIC, JPG, PNG, WebP, AVIF, TIFF, GIF, BMP, RAW | any of those, one PDF, a ZIP |
| Video: MOV, MP4, MKV, WebM, AVI | MP4 H.264 or H.265 (hardware encoded), ProRes, MKV, WebM, GIF, subtitles |
| Audio: WAV, MP3, M4A, FLAC, AIFF, OGG, Opus | any of those, a transcript |
| Word, Pages, RTF, ODT | PDF, DOCX, ODT, RTF, TXT, HTML |
| Excel, Numbers, CSV | XLSX, CSV, JSON, PDF, ODS |
| PowerPoint, Keynote | PDF, PPTX, ODP, one PNG per slide |
| PDF | Word, page images, text, merged PDFs, searchable PDFs |
| E-books: EPUB, MOBI, AZW3 | EPUB, MOBI, AZW3, PDF |
| Markdown, HTML, JSON | DOCX, PDF, HTML, CSV, XLSX |
| Fonts, SVG, archives | WOFF2, TTF, OTF, WOFF; PNG, PDF; extracted folders |

- **Defaults are remembered.** Every kind of file has a default format in
  Settings, and each choice you make becomes the next default.
- **Outputs never overwrite anything.** Save to the same folder as the
  original or to a folder you choose. You can add a "-wemute" suffix to every
  output name.
- **Batches run in parallel.** Images use several cores, video uses the
  hardware encoder, and documents run in their own queue.
- **Anything can be made smaller.** Any file to a size you pick, or as small as
  it goes with no visible loss, in a format every device opens.

<p align="center"><img src="docs/images/menu-image-en.jpg" width="760" alt="The image menu: formats, photo tools and recognition side by side" /></p>

### Photo and scan tools on Apple's frameworks

These need no download and run on the Neural Engine:

- **Recognize text (OCR):** Chinese and English, to text, Word or a
  searchable PDF. Scanned PDFs become searchable.
- **Scan and flatten:** turns a phone photo of a page into a straight,
  cropped scan, in colour or black and white.
- **ID photo:** a white, blue or red backdrop. The old backdrop between loose
  strands of hair is removed as well.
- **Portrait blur:** blurs the background and keeps the subject sharp.
- **Smart crop** to 1:1, 4:5, 16:9 or 9:16 around the subject.
- **Blur or pixelate faces.**
- **Straighten** a tilted horizon.
- **Read QR codes and barcodes.**
- **Find blurry and duplicate photos** in a batch.
- **Remove background:** Apple's subject cut-out.

<p align="center"><img src="docs/images/photo-tools.jpg" width="760" alt="Original, background removed, ID photo, portrait blur, and a page scanned from a phone photo" /></p>

### Optional local models

These are downloaded only when you first use them:

- **Upscale** 2× or 4× (Real-ESRGAN).
- **Erase:** paint over something to remove it (LaMa). It works best on text,
  watermarks and small objects. A person in front of a busy background may
  smear.
- **Separate vocals** from music (Demucs on MLX).
- **Denoise voice:** removes background noise from speech recordings and keeps
  the voice clear (ClearerVoice MossFormer2, 48 kHz, on the CPU, about 0.2 s per
  second of audio).

### Subtitles and read-aloud, with ThunderTalk

When [ThunderTalk](https://github.com/realAllenSong/ThunderTalk) is
installed, Wemute offers two more choices:

- **Subtitles**, for video and audio: SRT, VTT, a transcript, or a transcript
  that labels each speaker. They are made with ThunderTalk's most accurate
  downloaded model.
- **Read aloud**, for text, Markdown, Word and PDF files: an M4A read by
  VoxCPM2.

Once Wemute finds ThunderTalk, **Settings › Integrations** shows it as
**Connected**.

### Built into macOS

- **⌘K, the *Find a tool* button:** type "to pdf", "去背景" or "ocr", or
  scroll the full list. The **Tools** menu in the menu bar lists the same
  tools. Choose a tool before dropping files, and the next drop uses it.
- **Finder Quick Actions:** right-click files › Quick Actions ›
  *Wemute: Remove Background*, *Convert to PDF*, *Make Subtitles* and more.
- **Shortcuts:** a *Convert with Wemute* shortcut for your automations.
- **The Settings window:** light, dark or system appearance, a default format
  for every kind of file, the save location, and optional components.
- **Quick Look:** every file shows a thumbnail; press Space to preview it.

| | |
|---|---|
| ![Every tool, one scroll away](docs/images/tools-en.jpg) | ![Settings › Integrations](docs/images/settings-en.jpg) |

## For scripts and AI agents

`wemute extract` turns any file or folder into Markdown, plain text or JSON
lines that a language model can read. Use it on research reports, earnings
calls, screenshots, spreadsheets and e-mails.

```sh
wemute extract quarterly-report.pdf                  # Markdown on stdout
wemute extract earnings-call.m4a --speakers          # who said what, with timestamps
wemute extract research/ --format json > docs.jsonl  # one JSON document per file
wemute convert --action remove_background *.jpg      # any tool, without the window
wemute actions                                       # every tool id
```

- stdout carries only results; library logs go to stderr.
- The exit status is 0 or 1, and errors have stable codes.
- Every file type has an acceptance test that runs against the packaged app.

Install the command from **Settings › Integrations › Command line**. The full
reference is in [docs/cli.md](docs/cli.md).

Agents can also use Wemute directly. `claude mcp add wemute -- wemute mcp`
(or `codex mcp add …`) adds it as an MCP server, and **Settings ›
Integrations › AI agent skill** teaches Claude Code and Codex the commands.

## Install

1. Download the `.dmg` from the
   [latest release](https://github.com/realAllenSong/wemute/releases/latest).
2. Open it and double-click Wemute. It installs itself and opens.
3. Drop files on the window.

Wemute needs macOS 14 or later on Apple Silicon. It is signed with a Developer
ID and notarized by Apple, so it opens without warnings and updates itself.

These parts are not bundled. Wemute offers them the first time a file needs
them:

| Component | Size | Used for |
|---|---|---|
| LibreOffice | ~300 MB | Office documents, Pages, Numbers, Keynote |
| Calibre | ~360 MB | MOBI and AZW3 |
| Pandoc | ~40 MB | Markdown and HTML to Word |

Each component is downloaded from its official source and checked against a
pinned SHA-256. You can remove any of them in **Settings › Components**.

### Build from source

```sh
git clone https://github.com/realAllenSong/wemute.git && cd wemute
uv sync --dev
uv run wemute                      # run from source
./scripts/build-macos.sh           # build dist/Wemute.app (bundles FFmpeg)
./scripts/package-macos.sh         # signed, notarized DMG (needs a Developer ID)
```

## On the web

The most common image, video and audio conversions also run in the browser at
[wemute.entropinia.com](https://wemute.entropinia.com). Nothing is uploaded:
images use the browser's encoder, and video uses FFmpeg compiled to
WebAssembly. The site's source is in [`apps/web`](apps/web).

## Privacy

Wemute has no account, no uploads and no telemetry. Files are converted by
processes on your Mac. Wemute goes online only to download a component or
model you choose, and to check for app updates.

## Development

```sh
uv run pytest                          # unit and integration tests
uv run python -m wemute --smoke-test   # loads the full interface and exits
```

- `src/wemute/`: the app (PySide6 and QML) and its workers.
  - `engines/`: the converters.
  - `extract.py` and `cli.py`: the command line.
- `apps/web/`: the browser edition, an Astro site with 119 browser tests.
- `docs/plans/`: design notes for each round of work.

## License

Wemute is free software under the [GNU Affero General Public License
v3.0](LICENSE), with the attribution terms in [NOTICE](NOTICE). If you distribute
Wemute or a work based on it, or let people use it over a network, publish your
source under the same licence and keep the credit required by
[NOTICE](NOTICE).

**Commercial licence:** to use Wemute's code in a closed-source product or
service, or on terms other than the AGPL, [contact us](mailto:song@entropinia.com).
Contributions are welcome under the terms in [CONTRIBUTING](CONTRIBUTING.md).

It builds on these projects, which keep their own licenses:

- Apple's Vision and Core Image frameworks;
- FFmpeg, LibreOffice, Calibre and Pandoc;
- PyMuPDF and pdfium;
- LaMa, Real-ESRGAN, Demucs and ClearerVoice;
- Qt for Python;
- Sparkle.

**Settings › About** lists each one with a link to its license.
