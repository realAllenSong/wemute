# Changelog

What each Wemute release added and fixed. Downloads are on [GitHub Releases](https://github.com/realAllenSong/wemute/releases).

## Unreleased

- Fixed: photos in print colours (CMYK) could not be converted to PNG.
- Fixed: 16-bit grey pictures, common for scans, came out almost white as JPEG,
  WebP, AVIF, GIF or BMP.
- Fixed: a conversion started from the command line kept running after Ctrl-C.
  It now stops at once, and leaves no unfinished file.
- Updated the image library (Pillow 13), certificates and the website's packages
  to versions without the known security holes. Every conversion in the stability
  run looks the same as in 0.9.8, apart from the two fixes above.
- New release check: the built app converts 21 files four at a time, again and
  again, with a conversion broken off in each round, and must not hang, slow down,
  leave anything behind or change a result.

## v0.9.8

### Highlights

- Fixed on macOS 27: Remove Background and the other tools that use Apple Vision
  stopped with an error.
- Fixed: some Word files could not be read.
- Fixed: on a new Mac, the parts for turning documents into PDF and for e-books
  could not be downloaded, because their old addresses had been taken down.
- Wemute now needs macOS 15 or later.

### Details

- Word files without styles of their own, such as those saved by TextEdit's
  tools, open again.
- Several parts Wemute ships already needed macOS 15. On macOS 14, stay on 0.9.7.

## v0.9.7

### Highlights

- Double-click Wemute in the downloaded disk image: it installs itself and opens.

### Details

- The disk image is ejected once Wemute is open.
- If Wemute is already open, the installer asks before it quits it. A newer version is never replaced by an older one.

## v0.9.6

### Highlights

- The welcome guide lets you try the three steps yourself: drag the photos in,
  pick a format, press Convert.
- Fixed: clicking in the welcome guide opened a file picker.

### Details

- Continue now takes the demo one step at a time, instead of it playing on its own.
- Search tools and Settings sit a little lower in the window.

## v0.9.5

### Highlights

- New here? The first launch now asks for your language, shows how Wemute works
  in three steps, and lets you set your photo format and save folder.
- Been here a while? Help ▸ Welcome Guide opens it any time.

### Details

- The guide ends with three sample photos you can really convert.
- It can be skipped on any page. Quit halfway and it comes back next time; open a
  file from Finder and Wemute converts first, and shows the guide next time.
- The installer window now shows where to drag Wemute.

## v0.9.4

### Highlights

- Every launch starts with an empty list. Files from last time no longer come back.

## v0.9.3

### Highlights

- Updates download quietly in the background. Click Restart to Update at the top
  right, or they install when you quit.
- After an update, Wemute tells you once what's new. Settings ▸ General ▸
  What's New shows it again.

### Details

- Wemute checks for updates 8 seconds after it opens, then every 4 hours while it
  stays open. No more "update now?" alert.
- Restart to Update waits while files are converting or a model is installing.
  Every update is still checked against Wemute's signing key before it installs.
- The "Updated to" note shows only after an update, once, when nothing is
  converting. A new install shows nothing.

## v0.9.2

- Updates in mainland China no longer depend on GitHub. On a Mac set to a mainland
  China time zone, Wemute looks for updates on ModelScope first, then on
  dl.entropinia.com, then on GitHub. Whichever server sends an update, it is
  checked against Wemute's signing key before it installs.
  `WEMUTE_REGION=cn` turns this on anywhere, `WEMUTE_REGION=global` turns it off.
- The download button on the website uses the same order in mainland China.

## v0.9.1

- Search tools (⌘K) lists the convert tools first again and Make smaller after
  them. In 0.9.0 compressing was at the top, so one Enter could make the next
  drop compress instead of convert.
- Searching "compress" or "smaller" now puts "smallest with no visible loss"
  first.

## v0.9.0

- **Make smaller.** Every kind of file now has a Make smaller section: "smallest
  with no visible loss", sizes from 200 KB to 25 MB, or a size of your own. In
  the command line it is `--max-size 2MB`, in the MCP server `max_size`.
- Lossless first, then the smallest copy that still looks or sounds the same.
  No copy is ever larger than the original. When a size can't be reached, the
  card says so in red and gives the smallest usable size.
- Photos: quality and size are searched and each try is measured against the
  original. Video: several picture sizes are tried on short samples at the real
  bitrate, and the best-looking one is kept. PDF and Office files: only the
  pictures shrink; text and drawings stay as they are. Other files go into a ZIP.
- Everything it makes opens on any device. JPEG, PNG, WebP, GIF, MP3, AAC, FLAC,
  WAV, H.264 MP4, PDF and Office files keep their format. HEIC, AVIF and TIFF
  become JPEG (PNG when there is transparency), with the date, location and
  orientation kept. HEVC, AV1, VP9 and HDR video become H.264 MP4 in standard
  range. Opus, WMA and AMR become AAC.
- On my test files: a 1-minute 1080p interview, 19.4 MB to 9.1 MB, still
  1080p; an HDR clip, 3.4 MB to a 984 KB H.264 MP4; an iPhone photo, 1.2 MB HEIC
  to a 941 KB JPEG.
- Converting video to H.264 or H.265 now puts a keyframe every 10 seconds
  instead of every half second. On a 1080p interview, H.265 at the same quality
  came out about a fifth smaller, and H.264 at the same size looked sharper. HDR video converted to H.264 is mapped to standard range, so it
  no longer looks grey.
- Finished cards show the new size and how much was saved.

## v0.8.0

- **Denoise voice.** A new AI tool removes background noise from speech recordings
  and keeps the voice clear: drop a recording, get a cleaned 48 kHz WAV
  ("… Denoised.wav") beside it. It runs ClearerVoice-Studio's MossFormer2 model (Alibaba Speech Lab,
  Apache-2.0) on the CPU at about 0.2 s per second of audio; the 277 MB model is
  downloaded the first time you use it. Also available as `denoise_voice` in the
  command line and the MCP server.
- On 11 real noisy recordings (babble, vacuum cleaner, keyboard, rain, wind and a
  washing machine, at 0 and 10 dB) it scored the same as ClearerVoice's own code
  (DNSMOS 3.00, PESQ 2.40, STOI 0.875; the noisy input scored 1.89 / 1.34 /
  0.812), and clearly ahead of DeepFilterNet 3 (2.81 / 1.84 / 0.755).
- Wemute runs the model without PyTorch: we exported it to ONNX for any length and
  rewrote its feature and synthesis steps. The export also fixes the upstream
  code leaving the last half second of some long files silent.

## v0.7.6

- **Settings › About**, [NOTICE](NOTICE) and the [CLA](CLA.md) state the
  copyright holder's legal name.

## v0.7.5

- **Settings › About** names realAllenSong as the copyright holder, matching
  [NOTICE](NOTICE). Contributors now sign a [Contributor License
  Agreement](CLA.md) on their first pull request.

## v0.7.4

- **Wemute for AI agents.** `wemute mcp` is an MCP server, so Claude Code,
  Codex, Cursor, Claude Desktop and other agents can read and convert files
  with Wemute. **Settings › Integrations** also installs a `wemute` skill
  that teaches Claude Code and Codex the command line. See
  [docs/cli.md](docs/cli.md#wemute-mcp--wemute-for-ai-agents).
- `wemute convert --out DIR` saves one run's outputs in a folder you choose.

## v0.7.3

- **Erase no longer quits the app.** Pressing **Erase** after painting could
  crash Wemute. The mask is now drawn from your brush strokes at the photo's
  full size, without a large on-screen canvas.

## v0.7.2

- **Downloads that work everywhere.** The app now carries its own HTTPS
  certificates. Before, Macs without Homebrew could not download models or
  components.
- **Downloads that never hang.** A stalled connection gives up after 30
  seconds and moves on to a mirror. The Erase and Upscale models now come
  from Wemute's own GitHub mirror first.
- **`wemute models` and `wemute doctor`:** install models from the command
  line, and check what works on this Mac.

## v0.7.1

- **One place for every tool:** the toolbar's Tools menu and ⌘K search showed the same tools, so the Tools menu is gone. **Find a tool ⌘K** searches every tool, and shows the full list when you type nothing.

## v0.7.0

- **First signed release.** Wemute is signed with a Developer ID and notarized
  by Apple, and it updates itself through Sparkle.
- **`wemute extract`** turns any file or folder into Markdown, text or JSON
  lines for language models. It reads:
  - PDF pages and tables, with OCR for scanned pages;
  - Word headings, Excel sheets, and slides with their speaker notes;
  - screenshots;
  - call recordings, with speaker labels;
  - e-mails with their attachments, and archives.

  See [For scripts and AI agents](#for-scripts-and-ai-agents).
- **Subtitles and read-aloud through ThunderTalk.** Subtitles can be SRT,
  VTT, a transcript, or a transcript that labels each speaker. Transcription
  uses the most accurate model you have downloaded. Read-aloud uses VoxCPM2.
- **Better photo tools:**
  - ID photos and the new portrait blur use Apple's subject cut-out, and keep
    loose hair clean on red and blue backdrops.
  - Erase no longer leaves a ghost or a dark smear on larger objects.
- **Built into macOS:** Finder Quick Actions, a Shortcuts action, a `wemute`
  shell command, a Settings window, the native menu bar, and ⌘K search.
