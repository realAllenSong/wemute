import { text, type Text } from "./locale";
import type { Faq } from "./tools";

// Pages about the Mac app. Facts follow the README, docs/cli.md and the
// competitors' own pages (checked 2026-11-22); keep comparisons fair.

export type MacSlug = "mac" | "open-source-file-converter-mac" | "permute-alternative" | "file-to-text-for-ai";

export interface MacPage {
  slug: MacSlug;
  metaTitle: Text;
  metaDescription: Text;
  /** Breadcrumb and link label. */
  name: Text;
  h1: Text;
  answer: Text;
  pointsTitle: Text;
  points: { title: Text; body: Text }[];
  /** Situations the app already handles: what you have, what it does. */
  details?: { title: Text; columns: [Text, Text]; rows: { label: Text; cell: Text }[] };
  steps: Text[];
  compare: {
    title: Text;
    columns: Text[];
    rows: { label: Text; cells: Text[] }[];
    note?: Text;
  };
  /** Where the facts about other products come from, with the date they were read. */
  sources?: { checked: Text; links: { name: string; url: string }[] };
  elseTitle: Text;
  otherChoices: Text[];
  faqs: Faq[];
}

const STEPS_INSTALL = [
  text(
    "Download Wemute.dmg, open it and double-click Wemute. It installs itself and opens. It is signed and notarized by Apple.",
    "下载并打开 Wemute.dmg，双击 Wemute，它会自己装好并打开。安装包已经过 Apple 签名和公证。",
  ),
];

export const MAC_PAGES: MacPage[] = [
  {
    slug: "mac",
    metaTitle: text("Wemute for Mac — Free, Offline File Converter for macOS", "Wemute Mac 版 — 免费、离线的 Mac 文件转换器"),
    metaDescription: text(
      "A free, open-source Mac app that converts images, video, audio, Office, iWork, PDF and e-books, and shrinks any file to a size you pick. Nothing is uploaded.",
      "免费开源的 Mac 应用：图片、视频、音频、Office、iWork、PDF、电子书都在本机转换，还能把文件压到你选的大小、识别文字。文件不上传。",
    ),
    name: text("Wemute for Mac", "Mac 版"),
    h1: text("Wemute for Mac", "Wemute Mac 版"),
    answer: text(
      "Wemute for Mac is a free, open-source file converter for macOS 15 or later on Apple silicon. Drop in any mix of files, read one sentence per kind, press Convert. Images, video, audio, Word, Excel, PowerPoint, Pages, Numbers, Keynote, PDF and e-books are all handled on your Mac, with no account and nothing uploaded.",
      "Wemute Mac 版是一款免费开源的文件转换器，适用于 macOS 15 及以上、Apple 芯片的 Mac。把一堆文件拖进去，每类文件一句话，点“转换”就好。图片、视频、音频、Word、Excel、PowerPoint、Pages、Numbers、Keynote、PDF 和电子书，都在你的 Mac 上完成，不用注册，也不上传。",
    ),
    pointsTitle: text("Why use Wemute", "为什么用 Wemute"),
    points: [
      {
        title: text("Mixed files in one go", "不同类型的文件可以一起转"),
        body: text(
          "You can drop photos, video, recordings, Office and iWork files, PDFs, e-books, fonts and archives in together. Wemute groups them by kind and you choose a format for each group. It has over 100 formats and tools.",
          "照片、视频、录音、Office 和 iWork 文档、PDF、电子书、字体、压缩包都能一次拖进来，Wemute 会按类型分组，你给每组选个格式就行。现在有一百多种格式和工具。",
        ),
      },
      {
        title: text("Compress to a size you choose", "可以指定压缩后的大小"),
        body: text(
          "Say you need a file under 2 MB. Wemute compresses it losslessly if that is enough. Otherwise it compares different versions with the original and keeps the closest match. A 1-minute 1080p interview went from 19.4 MB to 9.1 MB and stayed 1080p.",
          "比如要压到 2 MB 以内：无损压缩够用，就用无损；不够的话，会拿不同的版本和原图比较，选最接近的一个。一段 1 分钟的 1080p 访谈从 19.4 MB 压到 9.1 MB，还是 1080p。",
        ),
      },
      {
        title: text("Compressed files open on any device", "压缩后的文件在别的设备上也能打开"),
        body: text(
          "HEIC is saved as JPEG, HEVC and HDR video as H.264 MP4, and Opus as AAC, so you can send them to someone on Windows or Android.",
          "HEIC 存成 JPEG，HEVC 和 HDR 视频存成 H.264 MP4，Opus 存成 AAC，发给用 Windows 或安卓的人也没问题。",
        ),
      },
      {
        title: text("Voice denoising", "人声降噪"),
        body: text(
          "In a test on 11 real noisy recordings, speech intelligibility (STOI) went from 0.812 to 0.875, the same as the model's own code. One second of audio takes about 0.2 s.",
          "用 11 段真实的嘈杂录音测过，语音可懂度（STOI）从 0.812 提高到 0.875，和模型的官方代码一样。处理 1 秒录音约 0.2 秒。",
        ),
      },
      {
        title: text("Command line and MCP", "有命令行和 MCP"),
        body: text(
          "The wemute command turns PDFs, scans, spreadsheets, slides with speaker notes, and e-mails with attachments into Markdown. With wemute mcp, Claude Code, Codex, Cursor and Claude Desktop can use the same tools.",
          "wemute 命令可以把 PDF、扫描件、表格、带备注的 PPT 和带附件的邮件转成 Markdown。装上 wemute mcp 后，Claude Code、Codex、Cursor、Claude Desktop 也能用这些工具。",
        ),
      },
      {
        title: text("Everything runs on your Mac", "所有处理都在你的 Mac 上完成"),
        body: text(
          "Files are never uploaded and you don't need an account. The app is free, with no watermark, and doesn't keep a list of the files you converted. The code is on GitHub.",
          "文件不会上传，也不用注册账号。软件免费，不加水印，也不会保存你转过哪些文件。代码在 GitHub 上公开。",
        ),
      },
    ],
    details: {
      title: text("Small details", "一些细节"),
      columns: [text("Situation", "情况"), text("What Wemute does", "Wemute 的处理")],
      rows: [
        { label: text("A ZIP made on a Chinese Windows PC", "Windows 上打的中文压缩包"), cell: text("Shows the Chinese file names correctly", "中文文件名正常显示，不会乱码") },
        { label: text("A CSV with postcodes or ID numbers", "CSV 里有邮编、身份证号"), cell: text("Keeps leading zeros, and stores numbers of 16 digits or more as text so Excel doesn't round them", "保留开头的 0；16 位以上的号码按文本存，Excel 不会改掉后几位") },
        { label: text("A page photographed at an angle", "斜着拍的一页纸"), cell: text("Restores the page's real proportions. An A4 test page tilted by 32° came out at 1:1.412; real A4 is 1:1.414", "按纸张真实的长宽比拉平。一张倾斜 32° 的 A4 测试页，结果是 1:1.412，真正的 A4 是 1:1.414") },
        { label: text("A two-column scan", "双栏的扫描件"), cell: text("Reads the left column to the end, then the right", "先读完左栏，再读右栏") },
        { label: text("A PDF with some scanned pages", "有几页是扫描的 PDF"), cell: text("Runs OCR on the scanned pages and leaves the others alone", "只对扫描的那几页做文字识别") },
        { label: text("An HDR clip from an iPhone", "iPhone 拍的 HDR 视频"), cell: text("Maps it to standard range for H.264, so it doesn't look grey", "转 H.264 时会调到标准亮度，画面不会发灰") },
        { label: text("A HEIC photo with a date and a place", "带日期和地点的 HEIC 照片"), cell: text("Keeps both in the JPEG", "转成 JPEG 后保留日期和地点") },
        { label: text("A photo from 2019", "2019 年的老照片"), cell: text("Gives the converted file the same 2019 date, so sorting still works", "新文件的日期也是 2019 年，按时间排序不会乱") },
        { label: text("Several files with the same name", "几个同名的文件"), cell: text("Numbers the new ones and never replaces a file", "新文件自动编号，不会覆盖已有的文件") },
        { label: text("One damaged file in a batch", "一批里有一个坏文件"), cell: text("Converts the rest; you can retry the damaged one", "其他文件照常转换，坏的那个可以重试") },
        { label: text("A burst of nearly identical shots", "连拍了一串差不多的照片"), cell: text("Copies the likely duplicates and blurry ones to a review folder with a report. The originals are not moved or deleted", "把疑似重复和模糊的照片复制到一个文件夹，并附一份报告，原片不会动") },
        { label: text("A workbook with several sheets", "有好几张工作表的 Excel"), cell: text("Writes one CSV per sheet", "每张表存成一个 CSV") },
        { label: text("A conversion you stop halfway", "转到一半按了停止"), cell: text("Leaves no half-finished file behind", "不会留下没转完的文件") },
        { label: text("A model download that stalls", "下载模型时卡住"), cell: text("Moves to a mirror after 30 seconds and continues where it stopped", "30 秒没有响应就换镜像，继续下载") },
        { label: text("An update that won't open", "更新之后打不开"), cell: text("Puts the version you had back", "自动恢复到之前的版本") },
      ],
    },
    steps: [
      ...STEPS_INSTALL,
      text("Drop files onto the window. Each kind of file gets one sentence, such as “Convert 3 images to WebP”.", "把文件拖进窗口。每类文件一句话，比如“把 3 张图片转成 WebP”。"),
      text("Change a format by clicking the word in the sentence, then press Convert. Results appear next to the originals.", "想换格式，点句子里的那个词，然后点“转换”。结果就放在原文件旁边。"),
    ],
    compare: {
      title: text("What it converts", "能转什么"),
      columns: [text("Files", "文件"), text("Become", "转成")],
      rows: [
        { label: text("Images", "图片"), cells: [text("HEIC, RAW, JPG, PNG, WebP, AVIF, TIFF, GIF", "HEIC、RAW、JPG、PNG、WebP、AVIF、TIFF、GIF"), text("any of those, one PDF, a ZIP", "以上任意格式、合成一个 PDF、打包 ZIP")] },
        { label: text("Video", "视频"), cells: [text("MOV, MP4, MKV, WebM, AVI", "MOV、MP4、MKV、WebM、AVI"), text("H.264 or H.265 (hardware encoded), ProRes, WebM, GIF, subtitles", "H.264 或 H.265（硬件编码）、ProRes、WebM、GIF、字幕")] },
        { label: text("Audio", "音频"), cells: [text("WAV, MP3, M4A, FLAC, AIFF, OGG", "WAV、MP3、M4A、FLAC、AIFF、OGG"), text("any of those, a transcript, a recording with the background noise removed", "以上任意格式、文字稿、去掉背景噪音的录音")] },
        { label: text("Documents", "文档"), cells: [text("Word, Excel, PowerPoint, Pages, Numbers, Keynote", "Word、Excel、PowerPoint、Pages、Numbers、Keynote"), text("PDF, DOCX, XLSX, PPTX, CSV, one PNG per slide", "PDF、DOCX、XLSX、PPTX、CSV、每页幻灯片一张 PNG")] },
        { label: text("PDF", "PDF"), cells: [text("PDF, scanned PDF", "PDF、扫描版 PDF"), text("Word, page images, text, a smaller PDF, a searchable PDF", "Word、逐页图片、文字、更小的 PDF、可搜索的 PDF")] },
        { label: text("E-books", "电子书"), cells: [text("EPUB, MOBI, AZW3", "EPUB、MOBI、AZW3"), text("EPUB, MOBI, AZW3, PDF", "EPUB、MOBI、AZW3、PDF")] },
      ],
      note: text(
        "Fonts, SVG, archives, Markdown, HTML and JSON are covered too. Denoise voice removes background noise from a speech recording and keeps the voice clear (on the CPU, about 0.2 s per second of audio). Subtitles and read-aloud need ThunderTalk, a free companion app.",
        "字体、SVG、压缩包、Markdown、HTML、JSON 也都支持。人声降噪去掉录音里的背景噪音，保留清楚的人声（在 CPU 上运行，处理 1 秒音频约 0.2 秒）。生成字幕和朗读需要另装免费的 ThunderTalk。",
      ),
    },
    elseTitle: text("When this website is enough", "什么时候用网页版就够了"),
    otherChoices: [
      text("You only need a quick image, video or audio conversion: the tools on this site run in your browser with nothing to install.", "只是临时转一下图片、视频或音频：这个网站上的工具在浏览器里就能用，什么都不用装。"),
      text("You are on Windows, Linux, an Intel Mac or a phone: the Mac app needs Apple silicon and macOS 15 or later.", "你用的是 Windows、Linux、Intel Mac 或手机：Mac 版需要 Apple 芯片和 macOS 15 及以上。"),
    ],
    faqs: [
      {
        q: text("Is Wemute for Mac free?", "Wemute Mac 版免费吗？"),
        a: text("Yes. It is free and open source under the AGPL-3.0 licence, with no account, trial, watermark or in-app purchase.", "免费。它以 AGPL-3.0 协议开源，不用注册，没有试用期、水印或内购。"),
      },
      {
        q: text("Which Macs does it run on?", "哪些 Mac 能用？"),
        a: text("Macs with Apple silicon (M1 or later) running macOS 15 Sequoia or later. Intel Macs are not supported.", "Apple 芯片（M1 及以后）、macOS 15 Sequoia 及以上的 Mac。不支持 Intel Mac。"),
      },
      {
        q: text("Are my files uploaded anywhere?", "文件会被上传吗？"),
        a: text("No. Every conversion, OCR pass and transcript runs on your Mac. Optional models are downloaded once, the first time you use them, and then work offline.", "不会。转换、文字识别、转写都在你的 Mac 上完成。少数可选模型会在第一次使用时下载一次，之后离线可用。"),
      },
      {
        q: text("Where do I get it?", "在哪里下载？"),
        a: text("Click Download for Mac. Downloads come from our mirrors (ModelScope in mainland China, dl.entropinia.com elsewhere), with GitHub Releases as backup. The download is a DMG signed and notarized by Apple. The source code is on GitHub at realAllenSong/wemute.", "点「下载 Mac 版」。下载走镜像：国内用魔搭，其他地区用 dl.entropinia.com；GitHub Releases 作为备用。安装包是经过 Apple 签名和公证的 DMG。源代码在 GitHub 的 realAllenSong/wemute。"),
      },
    ],
  },
  {
    slug: "open-source-file-converter-mac",
    metaTitle: text("Open-Source File Converters for Mac, Compared (2026)", "Mac 开源格式转换软件对比（2026）"),
    metaDescription: text(
      "Six free or open-source file converters for Mac compared: Wemute, Moonvert, Frame, Shutter Encoder, HandBrake and ConvertX. Formats, price, macOS version, offline use.",
      "六款能在 Mac 上用的开源格式转换软件对比：Wemute、Moonvert、Frame、Shutter Encoder、HandBrake、ConvertX，看格式、价格、系统要求和是否离线。",
    ),
    name: text("Open-source converters compared", "开源转换软件对比"),
    h1: text("Open-source file converters for Mac, compared", "Mac 上的开源格式转换软件，怎么选"),
    answer: text(
      "For a mix of photos, video, audio, Office files, PDFs and e-books, pick Wemute: it is free, open source and converts everything on your Mac without uploading. For video only, HandBrake is the established choice. Shutter Encoder suits video editors, Frame covers media on Intel Macs, Moonvert adds map formats, and ConvertX runs on your own server.",
      "图片、视频、音频、Office、PDF 和电子书都要转，选 Wemute：免费开源，全部在你的 Mac 上完成，不上传。只转视频，HandBrake 是最老牌的选择。剪辑师适合 Shutter Encoder，Intel Mac 转音视频可以用 Frame，要转地图数据用 Moonvert，想架在自己服务器上用 ConvertX。",
    ),
    pointsTitle: text("Three things to check first", "选之前先看三件事"),
    points: [
      {
        title: text("What you convert", "你要转什么"),
        body: text(
          "Most open-source converters are built on FFmpeg and stop at video, audio and images. If Word, PowerPoint, Keynote, PDF or EPUB files are in the pile too, the list gets short: Wemute, ConvertX, and Moonvert for some of them.",
          "多数开源转换软件基于 FFmpeg，只管视频、音频和图片。要是还有 Word、PPT、Keynote、PDF、EPUB，能选的就少了：Wemute、ConvertX，以及支持其中一部分的 Moonvert。",
        ),
      },
      {
        title: text("Where the work happens", "在哪里转"),
        body: text(
          "Desktop apps read your files from the disk. Online services such as CloudConvert copy them to a server first, and its free plan allows 10 conversions a day. For contracts, ID scans and family photos, a local app is the simpler answer.",
          "桌面软件直接读硬盘上的文件。CloudConvert 这类在线服务要先把文件传到服务器，免费版每天 10 次。合同、证件扫描件、家人的照片，用本地软件更省心。",
        ),
      },
      {
        title: text("How it installs", "装起来麻不麻烦"),
        body: text(
          "A notarized app opens with one confirmation. Frame's Mac builds are not notarized yet, so its README asks you to run a Terminal command first. ConvertX needs Docker.",
          "经过 Apple 公证的应用，确认一次就能打开。Frame 的 Mac 版还没有公证，说明里要求先在终端运行一条命令。ConvertX 需要 Docker。",
        ),
      },
    ],
    steps: [
      ...STEPS_INSTALL,
      text("Drop in the whole pile. Wemute sorts it into images, video, audio, documents and so on.", "把一堆文件整个拖进来，Wemute 会按图片、视频、音频、文档分好。"),
      text("Pick a format for each kind and press Convert. The originals stay as they were.", "给每一类选好格式，点“转换”。原文件不会动。"),
    ],
    compare: {
      title: text("Six converters side by side", "六款软件放在一起看"),
      columns: [text("Wemute", "Wemute"), text("Moonvert", "Moonvert"), text("Frame", "Frame"), text("Shutter Encoder", "Shutter Encoder"), text("HandBrake", "HandBrake"), text("ConvertX", "ConvertX")],
      rows: [
        {
          label: text("Price", "价格"),
          cells: [
            text("Free", "免费"),
            text("Paid app, one-time; free if you build it yourself", "成品一次买断；自己编译免费"),
            text("Free", "免费"),
            text("Free", "免费"),
            text("Free", "免费"),
            text("Free, on your own server", "免费，需自备服务器"),
          ],
        },
        {
          label: text("Licence", "许可证"),
          cells: [text("AGPL-3.0", "AGPL-3.0"), text("AGPL-3.0", "AGPL-3.0"), text("GPL-3.0", "GPL-3.0"), text("GPL-3.0", "GPL-3.0"), text("Open source", "开源"), text("AGPL-3.0", "AGPL-3.0")],
        },
        {
          label: text("Runs on", "运行环境"),
          cells: [
            text("macOS 15+, Apple silicon", "macOS 15+，Apple 芯片"),
            text("Mac; version not stated", "Mac，未写明版本"),
            text("macOS 12+, Intel and Apple silicon; Windows, Linux", "macOS 12+，Intel 和 Apple 芯片；Windows、Linux"),
            text("macOS 11.3+, Apple silicon; Windows, Linux", "macOS 11.3+，Apple 芯片；Windows、Linux"),
            text("Mac (Intel and Apple silicon), Windows, Linux", "Mac（Intel 和 Apple 芯片）、Windows、Linux"),
            text("Docker, used in a browser", "Docker，在浏览器里用"),
          ],
        },
        {
          label: text("Video", "视频"),
          cells: [text("Yes", "支持"), text("Yes", "支持"), text("Yes", "支持"), text("Yes, with pro codecs", "支持，含专业编码"), text("Yes", "支持"), text("Yes", "支持")],
        },
        {
          label: text("Audio and images", "音频和图片"),
          cells: [text("Yes", "支持"), text("Yes", "支持"), text("Yes", "支持"), text("Yes", "支持"), text("No", "不支持"), text("Yes", "支持")],
        },
        {
          label: text("Office and PDF", "Office 和 PDF"),
          cells: [
            text("Word, Excel, PowerPoint, iWork, PDF", "Word、Excel、PPT、iWork、PDF"),
            text("DOCX, ODT, RTF; no PDF listed", "DOCX、ODT、RTF；未列出 PDF"),
            text("No", "不支持"),
            text("PDF as image input only", "只能把 PDF 当图片读入"),
            text("No", "不支持"),
            text("Yes, through LibreOffice and others", "支持，借助 LibreOffice 等"),
          ],
        },
        {
          label: text("E-books", "电子书"),
          cells: [text("Yes", "支持"), text("Yes", "支持"), text("No", "不支持"), text("No", "不支持"), text("No", "不支持"), text("Yes, through Calibre", "支持，借助 Calibre")],
        },
        {
          label: text("Also does", "还能做"),
          cells: [
            text("OCR, background removal, command line, MCP for AI agents", "文字识别、抠图、命令行、给 AI 用的 MCP"),
            text("Map data (GeoJSON, KML, Shapefile)", "地图数据（GeoJSON、KML、Shapefile）"),
            text("Subtitle and metadata settings", "字幕和元数据设置"),
            text("Lossless cuts, loudness, LUTs, subtitles", "无损剪切、响度、LUT、字幕"),
            text("Presets for devices", "各种设备的预设"),
            text("Accounts for several people", "多人账号"),
          ],
        },
      ],
      note: text("“No” means the product's own site or README does not list it.", "“不支持”指该产品的官网或说明里没有列出。"),
    },
    sources: {
      checked: text("Facts about the other products were read on their own pages on December 23, 2026:", "其他产品的信息来自各自的官网或说明，2026 年 12 月 23 日核对："),
      links: [
        { name: "Moonvert", url: "https://github.com/kavostudio/moonvert" },
        { name: "Frame", url: "https://github.com/66HEX/frame" },
        { name: "Shutter Encoder", url: "https://www.shutterencoder.com/" },
        { name: "HandBrake", url: "https://handbrake.fr/" },
        { name: "ConvertX", url: "https://github.com/C4illin/ConvertX" },
        { name: "CloudConvert", url: "https://cloudconvert.com/pricing" },
      ],
    },
    elseTitle: text("When another app is the better pick", "什么时候别的软件更合适"),
    otherChoices: [
      text("HandBrake: you only convert video and want fine control over the encode.", "HandBrake：只转视频，想细调编码参数。"),
      text("Shutter Encoder: you edit for a living and need ProRes, DNxHR or lossless cuts.", "Shutter Encoder：以剪辑为生，要用 ProRes、DNxHR 或无损剪切。"),
      text("Frame: your Mac has an Intel chip, or you also work on Windows or Linux.", "Frame：你的 Mac 是 Intel 芯片，或者同时用 Windows、Linux。"),
      text("ConvertX: a team wants one converter in the browser, on its own server.", "ConvertX：一个团队想在自己的服务器上架一个网页版。"),
    ],
    faqs: [
      {
        q: text("What is the best free, open-source file converter for Mac?", "Mac 上最好的免费开源格式转换软件是哪个？"),
        a: text(
          "It depends on the files. For video alone, HandBrake. For a mix of images, video, audio, Office documents, PDFs and e-books in one app, Wemute, which is free, open source and works offline on Apple silicon Macs with macOS 15 or later.",
          "看你转什么。只转视频，用 HandBrake。图片、视频、音频、Office 文档、PDF、电子书都要转，用 Wemute：免费开源，离线可用，需要 Apple 芯片、macOS 15 及以上。",
        ),
      },
      {
        q: text("Is there an offline alternative to CloudConvert for Mac?", "有没有能离线用的 CloudConvert 替代品？"),
        a: text(
          "Yes. Wemute converts common image, video, audio, document and e-book formats on the Mac itself, with no upload and no daily limit. CloudConvert supports more unusual formats and works on any system; it copies files to its servers and deletes them within 24 hours.",
          "有。Wemute 在 Mac 本机转换常见的图片、视频、音频、文档和电子书，不上传，也没有每日次数限制。CloudConvert 支持更多冷门格式，什么系统都能用；文件会先传到它的服务器，24 小时内删除。",
        ),
      },
      {
        q: text("Is there something like Format Factory for Mac?", "Mac 上有没有类似格式工厂的软件？"),
        a: text(
          "Wemute works in a similar way: drop in a batch, choose an output format, convert. It covers images, video, audio, documents, PDFs and e-books, and it is free.",
          "Wemute 的用法差不多：拖进一批文件，选好输出格式，点转换。图片、视频、音频、文档、PDF、电子书都能转，而且免费。",
        ),
      },
      {
        q: text("Can I convert HEIC photos to JPG in bulk without uploading them?", "能不能批量把 HEIC 照片转成 JPG，又不上传？"),
        a: text(
          "Yes. For a few photos, macOS can do it alone: select them in Finder, Control-click, then Quick Actions, Convert Image. For whole folders, or HEIC mixed with other files, drop everything into Wemute, choose JPG and press Convert.",
          "能。只有几张的话，macOS 自己就行：在访达里选中照片，右键，快速操作，转换图像。整个文件夹，或者和别的文件混在一起，就全部拖进 Wemute，选 JPG，点“转换”。",
        ),
      },
    ],
  },
  {
    slug: "permute-alternative",
    metaTitle: text("Free Permute Alternative for Mac — Wemute", "免费的 Permute 替代品 — Wemute Mac 版"),
    metaDescription: text(
      "A free, open-source Permute alternative for Mac. Wemute runs on macOS 15 or later and converts documents, PDFs and e-books as well as video, audio and images.",
      "想找免费的 Permute 替代品？Wemute 开源免费，支持 macOS 15 及以上，除了音视频和图片，还能转文档、PDF 和电子书。",
    ),
    name: text("Permute alternative", "Permute 替代品"),
    h1: text("A free Permute alternative for Mac", "一个免费的 Permute 替代品"),
    answer: text(
      "Wemute is a free, open-source alternative to Permute. Both are drag-and-drop converters that work offline. Wemute costs nothing, runs on macOS 15 or later, and also handles Word, Excel, PowerPoint, iWork, PDF and e-books. Permute 4 is a polished paid app ($14.99) that needs macOS 26.",
      "Wemute 是 Permute 的免费开源替代品。两者都是拖进去就能转、离线可用的转换器。Wemute 不要钱，macOS 15 及以上就能用，还能处理 Word、Excel、PowerPoint、iWork、PDF 和电子书。Permute 4 是一款打磨得很好的付费应用（14.99 美元），需要 macOS 26。",
    ),
    pointsTitle: text("Why people switch", "为什么换"),
    points: [
      {
        title: text("Free, and the code is open", "免费，代码公开"),
        body: text("No licence to buy and no upgrade to pay for. Anyone can read the source on GitHub.", "不用买授权，也没有升级费。源代码在 GitHub 上，谁都能看。"),
      },
      {
        title: text("Runs on the macOS you already have", "不用先升级系统"),
        body: text("Wemute needs macOS 15 Sequoia or later. Permute 4 needs macOS 26; older systems stay on Permute 3.", "Wemute 从 macOS 15 Sequoia 起就能用。Permute 4 需要 macOS 26，旧系统只能用 Permute 3。"),
      },
      {
        title: text("Documents in the same window", "文档也在同一个窗口里转"),
        body: text("Word to PDF, PDF to Word, Keynote to PowerPoint, EPUB to PDF, scanned PDF to searchable PDF, next to your video and photo conversions.", "Word 转 PDF、PDF 转 Word、Keynote 转 PowerPoint、EPUB 转 PDF、扫描件转可搜索 PDF，和音视频、照片放在一起处理。"),
      },
    ],
    steps: [
      ...STEPS_INSTALL,
      text("Drop the files you used to give Permute. Video, audio and images each get one line.", "把原来交给 Permute 的文件拖进来。视频、音频、图片各占一行。"),
      text("Pick the format in each line and press Convert. Your choice becomes the default next time.", "在每一行里选好格式，点“转换”。这次的选择会成为下次的默认值。"),
    ],
    compare: {
      title: text("Wemute and Permute side by side", "Wemute 和 Permute 对比"),
      columns: [text("Wemute", "Wemute"), text("Permute 4", "Permute 4")],
      rows: [
        { label: text("Price", "价格"), cells: [text("Free", "免费"), text("$14.99, one-time", "14.99 美元，一次买断")] },
        { label: text("Source code", "源代码"), cells: [text("Open (AGPL-3.0)", "开源（AGPL-3.0）"), text("Closed", "闭源")] },
        { label: text("System", "系统"), cells: [text("macOS 15 or later, Apple silicon", "macOS 15 及以上，Apple 芯片"), text("macOS 26 or later, Apple silicon", "macOS 26 及以上，Apple 芯片")] },
        { label: text("Video, audio, images", "视频、音频、图片"), cells: [text("Yes", "支持"), text("Yes", "支持")] },
        { label: text("Office, iWork, PDF, e-books", "Office、iWork、PDF、电子书"), cells: [text("Yes", "支持"), text("PDF; the others are not listed", "支持 PDF，其余未列出")] },
        { label: text("OCR, background removal", "文字识别、抠图"), cells: [text("Yes, on Apple Vision", "支持，基于 Apple Vision"), text("—", "—")] },
        { label: text("Command line, MCP for AI agents", "命令行、给 AI 用的 MCP"), cells: [text("Yes", "支持"), text("—", "—")] },
      ],
      note: text("Permute details from its developer's site, December 2026.", "Permute 信息来自其开发者官网，2026 年 12 月。"),
    },
    elseTitle: text("When Permute is the better pick", "什么时候 Permute 更合适"),
    otherChoices: [
      text("You want a paid app with years of polish and a developer you can buy support from.", "你更想要一款打磨多年、有开发者提供支持的付费应用。"),
      text("You already own Permute, or use it through a Downie bundle, and only convert video and audio.", "你已经买了 Permute，或者通过 Downie 套装在用，而且只转音视频。"),
    ],
    faqs: [
      {
        q: text("Is Wemute really free, or is there a Pro version?", "Wemute 真的免费吗？有没有专业版？"),
        a: text("It is free. There is no trial, no watermark and no paid tier in the app. The code is open under AGPL-3.0.", "真的免费。应用里没有试用期、水印，也没有付费档。代码以 AGPL-3.0 开源。"),
      },
      {
        q: text("Can I use it on an older Mac?", "旧一点的 Mac 能用吗？"),
        a: text("Any Mac with Apple silicon on macOS 15 Sequoia or later. Intel Macs are not supported; Permute 3 still runs on them.", "只要是 Apple 芯片、macOS 15 Sequoia 及以上就行。不支持 Intel Mac，Intel Mac 上仍可以用 Permute 3。"),
      },
      {
        q: text("Does Wemute use the hardware video encoder?", "Wemute 用硬件编码吗？"),
        a: text("Yes. H.264 and H.265 output is encoded with the Mac's hardware encoder, and images use several cores at once.", "用。H.264 和 H.265 走 Mac 的硬件编码器，图片会同时用多个核心。"),
      },
      {
        q: text("Does it overwrite my originals?", "会覆盖原文件吗？"),
        a: text("Never. Results go next to the originals or into a folder you choose, and you can add a “-wemute” suffix to every output name.", "不会。结果放在原文件旁边，或者你指定的文件夹；还可以给所有输出文件名加上“-wemute”后缀。"),
      },
    ],
  },
  {
    slug: "file-to-text-for-ai",
    metaTitle: text("Turn Any File into Text for AI on Mac — wemute extract", "在 Mac 上把任何文件变成 AI 能读的文字 — wemute extract"),
    metaDescription: text(
      "wemute extract turns PDFs, scans, Office files, screenshots, recordings and e-mails into Markdown for language models, on your Mac. Local OCR and an MCP server.",
      "wemute extract 在你的 Mac 上把 PDF、扫描件、Office 和 iWork 文件、截图、录音、邮件变成大模型能读的 Markdown。本地文字识别，区分说话人，自带 MCP。",
    ),
    name: text("File to text for AI", "文件转 AI 可读文字"),
    h1: text("Turn any file into text an AI can read", "把任何文件，变成 AI 读得懂的文字"),
    answer: text(
      "On a Mac, wemute extract turns a file or a whole folder into Markdown, plain text or JSON lines for a language model. Scanned pages and screenshots are read with Apple's on-device OCR, recordings become transcripts with speaker labels, and nothing leaves the Mac. AI agents can call it through wemute mcp.",
      "在 Mac 上，wemute extract 能把一个文件或整个文件夹变成 Markdown、纯文本或 JSON 行，交给大模型。扫描页和截图用 Apple 的本机文字识别读取，录音变成区分说话人的文字稿，文件不出这台 Mac。AI 智能体可以通过 wemute mcp 直接调用。",
    ),
    pointsTitle: text("Why use it", "为什么用它"),
    points: [
      {
        title: text("Scans and screenshots work offline", "扫描件和截图，离线也能读"),
        body: text("PDF pages and images without a text layer go through Apple Vision OCR, in Chinese and English. No API key and no cloud service.", "没有文字层的 PDF 页和图片，走 Apple Vision 文字识别，中英文都行。不需要 API Key，也不经过云端。"),
      },
      {
        title: text("Structure survives", "结构不丢"),
        body: text("Headings, lists and tables stay Markdown. PDFs keep their pages, slides keep their speaker notes, sheets keep computed values, e-mails bring every attachment along.", "标题、列表、表格保留成 Markdown。PDF 分页，幻灯片带演讲者备注，表格是计算后的值，邮件连附件一起读出来。"),
      },
      {
        title: text("Made for agents", "为智能体准备好了"),
        body: text("wemute mcp is an MCP server for Claude Code, Codex, Cursor and Claude Desktop, and the app installs a wemute skill for Claude Code and Codex.", "wemute mcp 是给 Claude Code、Codex、Cursor、Claude Desktop 用的 MCP 服务；应用还会给 Claude Code 和 Codex 装好 wemute 技能。"),
      },
    ],
    steps: [
      ...STEPS_INSTALL,
      text("In Settings › Integrations › Command line, choose Install. This adds the wemute command.", "在“设置 › 集成 › 命令行”里点“安装”，就有了 wemute 命令。"),
      text("Run wemute extract report.pdf for Markdown, add --speakers for recordings, or --format json for a folder.", "运行 wemute extract report.pdf 得到 Markdown；录音加 --speakers，整个文件夹可以用 --format json。"),
    ],
    compare: {
      title: text("wemute extract, MarkItDown and Docling", "wemute extract、MarkItDown 和 Docling"),
      columns: [text("wemute extract", "wemute extract"), text("MarkItDown", "MarkItDown"), text("Docling", "Docling")],
      rows: [
        { label: text("Runs on", "运行平台"), cells: [text("macOS 15+, Apple silicon", "macOS 15+，Apple 芯片"), text("Any system with Python", "装了 Python 的任何系统"), text("Any system with Python", "装了 Python 的任何系统")] },
        { label: text("Install", "安装方式"), cells: [text("Mac app, then the CLI", "Mac 应用，再装命令行"), text("pip", "pip"), text("pip", "pip")] },
        { label: text("Scanned PDFs", "扫描版 PDF"), cells: [text("Local OCR (Apple Vision)", "本机文字识别（Apple Vision）"), text("Needs a plugin and a vision LLM, or Azure", "需要插件加视觉大模型，或 Azure"), text("Local OCR", "本机文字识别")] },
        { label: text("Recordings", "录音"), cells: [text("Transcript with speaker labels (via ThunderTalk)", "区分说话人的文字稿（借助 ThunderTalk）"), text("Transcript", "文字稿"), text("Transcript", "文字稿")] },
        { label: text("Pages, Numbers, Keynote", "Pages、Numbers、Keynote"), cells: [text("Yes", "支持"), text("No", "不支持"), text("No", "不支持")] },
        { label: text("MCP server", "MCP 服务"), cells: [text("Yes", "有"), text("Yes", "有"), text("Yes", "有")] },
        { label: text("Licence", "协议"), cells: [text("AGPL-3.0", "AGPL-3.0"), text("MIT", "MIT"), text("MIT", "MIT")] },
      ],
      note: text("MarkItDown and Docling details from their GitHub pages, November 2026.", "MarkItDown 和 Docling 信息来自它们的 GitHub 页面，2026 年 11 月。"),
    },
    elseTitle: text("When MarkItDown or Docling is the better pick", "什么时候 MarkItDown 或 Docling 更合适"),
    otherChoices: [
      text("You work on Linux or Windows, or run conversions on a server: both are Python packages that run anywhere.", "你在 Linux 或 Windows 上，或者要在服务器上跑：这两个都是 Python 包，哪里都能用。"),
      text("You need to import a converter into your own Python code under the MIT licence.", "你要把转换器嵌进自己的 Python 代码，并且需要 MIT 协议。"),
      text("Your PDFs are dense papers with complex layouts and formulas: Docling's layout models are built for that.", "你的 PDF 是版式复杂、带公式的论文：Docling 的版面模型就是为此做的。"),
    ],
    faqs: [
      {
        q: text("What file types can wemute extract read?", "wemute extract 能读哪些文件？"),
        a: text("PDF, Word, Excel, PowerPoint, Pages, Numbers, Keynote, RTF, ODT, HTML, EPUB, MOBI, images, audio and video, .eml e-mails with attachments, and ZIP, 7Z, TAR and RAR archives.", "PDF、Word、Excel、PowerPoint、Pages、Numbers、Keynote、RTF、ODT、HTML、EPUB、MOBI、图片、音视频、带附件的 .eml 邮件，以及 ZIP、7Z、TAR、RAR 压缩包。"),
      },
      {
        q: text("Does it need an API key or the internet?", "需要 API Key 或联网吗？"),
        a: text("No. OCR uses Apple's on-device Vision framework and transcripts use ThunderTalk's local models. A few optional components download once, then work offline.", "不需要。文字识别用的是 Apple 本机的 Vision 框架，转写用的是 ThunderTalk 的本地模型。少数可选组件下载一次后即可离线使用。"),
      },
      {
        q: text("How do I connect it to Claude Code or Cursor?", "怎么接入 Claude Code 或 Cursor？"),
        a: text("Add wemute mcp as an MCP server in your client, or install the wemute skill from Settings › Integrations. The command line reference is in docs/cli.md on GitHub.", "在客户端里把 wemute mcp 加为 MCP 服务，或者在“设置 › 集成”里安装 wemute 技能。命令行说明见 GitHub 上的 docs/cli.md。"),
      },
      {
        q: text("What does the JSON output look like?", "JSON 输出是什么样的？"),
        a: text("One JSON object per line, one line per document, with the extracted text and metadata such as page count and how many pages needed OCR.", "每行一个 JSON 对象，一个文件一行，包含提取出的文字，以及页数、有几页用了文字识别等元数据。"),
      },
    ],
  },
];

export const MAC_PAGE_BY_SLUG = new Map(MAC_PAGES.map((page) => [page.slug, page]));
