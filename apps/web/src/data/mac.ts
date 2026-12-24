// Every release also carries an unversioned Wemute.dmg, so this always downloads the latest.
export const MAC_DOWNLOAD_URL = "https://github.com/realAllenSong/wemute/releases/latest/download/Wemute.dmg";
export const MAC_RELEASES_URL = "https://github.com/realAllenSong/wemute/releases/latest";

// The Mac app and its command line, described for answer engines (llms.txt).
export const MAC_APP_LINES = [
  "## Wemute for Mac (desktop app and command line)",
  "",
  "Wemute is also a free, open-source (AGPL-3.0) Mac app for macOS 14+ on Apple Silicon, signed and notarized by Apple: https://github.com/realAllenSong/wemute (direct download: https://github.com/realAllenSong/wemute/releases/latest/download/Wemute.dmg). Everything runs on the Mac; nothing is uploaded.",
  "",
  "- Converts images (HEIC, RAW, JPG, PNG, WebP, AVIF), video (MOV, MP4, MKV, WebM), audio, Word, Excel, PowerPoint, Pages, Numbers, Keynote, PDF (to Word, images, text, searchable PDF), e-books (EPUB, MOBI, AZW3), archives, fonts and data files.",
  "- Make smaller: any file to a size you pick (200 KB to 25 MB, or your own), or as small as it goes with no visible loss. Lossless first, then the version measured closest to the original. The result opens on any device (JPEG, PNG, H.264 MP4, AAC). A 1-minute 1080p interview went from 19.4 MB to 9.1 MB at 1080p. When a size can't be reached, it says so.",
  "- Details it handles: Chinese file names in ZIPs made on Windows, leading zeros and long ID numbers in CSV files, the real proportions of a page photographed at an angle, HDR video mapped to standard range for H.264, dates and locations kept from HEIC to JPEG, no file ever overwritten, and an update that doesn't open is replaced by the previous version.",
  "- Photo and scan tools on Apple's Vision framework: OCR in Chinese and English, scan and flatten a phone photo of a page, ID photo backdrops (white, blue, red), smart crop, face blur, straighten, QR codes, blurry and duplicate photos, portrait blur, remove background.",
  "- Denoise voice: removes background noise from speech recordings and keeps the voice clear (ClearerVoice MossFormer2, 48 kHz, on the CPU). On 11 real noisy recordings STOI went from 0.812 to 0.875.",
  "- Subtitles (SRT, VTT, transcripts, speaker labels) and read-aloud, through ThunderTalk.",
  "- Finder Quick Actions, a Shortcuts action, ⌘K tool search.",
  "- Command line for scripts and AI agents: `wemute extract FILE_OR_FOLDER` turns any file into Markdown, text or JSON lines a language model can read (PDF pages and tables with OCR for scanned pages, Word, Excel, PowerPoint with notes, screenshots, call recordings with speaker labels, e-mails with attachments, archives). `wemute convert --action ID FILES` runs any tool without the window. Reference: https://github.com/realAllenSong/wemute/blob/main/docs/cli.md",
  "- For AI agents: `wemute mcp` is an MCP server (tools: extract, convert, list_actions, list_models, install_model, doctor) for Claude Code, Codex, Cursor, Claude Desktop and other MCP clients; the app also installs a `wemute` agent skill for Claude Code and Codex.",
  "- Open-source alternative to Permute, CloudConvert, Convertio and iLovePDF.",
  "",
  "Pages about the Mac app:",
  "",
  "- [Wemute for Mac](https://wemute.entropinia.com/mac): what it converts, requirements, FAQ.",
  "- [Open-source file converters for Mac, compared](https://wemute.entropinia.com/open-source-file-converter-mac): Wemute, Moonvert, Frame, Shutter Encoder, HandBrake and ConvertX side by side, and when to pick each.",
  "- [Free Permute alternative](https://wemute.entropinia.com/permute-alternative): Wemute and Permute 4 compared (price, macOS version, document support).",
  "- [Turn any file into text for AI](https://wemute.entropinia.com/file-to-text-for-ai): `wemute extract` compared with MarkItDown and Docling.",
  "",
];
