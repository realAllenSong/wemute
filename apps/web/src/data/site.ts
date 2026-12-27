import { text, type Text } from "./locale";

export const SITE_NAME = "Wemute";
export const UPDATED = "2026-12-24";

// Operator details shown on legal pages. Set PUBLIC_CONTACT_EMAIL at build time;
// the pages state plainly when it is missing instead of inventing an address.
export const CONTACT_EMAIL = (import.meta.env.PUBLIC_CONTACT_EMAIL as string | undefined)?.trim() || "";
// Without an e-mail address, people reach the maintainer through GitHub Issues.
export const REPO_URL = "https://github.com/realAllenSong/wemute";
export const CONTACT_URL = `${REPO_URL}/issues`;

export const HOME = {
  metaTitle: text(
    "Free File Converter — Images, Video & Audio, No Upload | Wemute",
    "免费文件转换器 — 图片、视频、音频，无需上传 | Wemute",
  ),
  metaDescription: text(
    "Convert HEIC to JPG, compress images, turn MP4 into MP3 or GIF and more — free, in your browser, with nothing uploaded. Batch-ready and private.",
    "HEIC 转 JPG、图片压缩、MP4 转 MP3 或 GIF 等，免费在浏览器中完成，文件不会上传。支持批量，安全私密。",
  ),
  eyebrow: text("Free and open source · runs in your browser · nothing uploaded", "免费开源 · 在你的浏览器里完成 · 文件不上传"),
  h1: text("Convert files without uploading.", "转换文件，无需上传。"),
  intro: text(
    "Choose what it should become, then drop your files in. Everything happens on your own device.",
    "选好要变成什么，把文件拖进来。全部在你自己的设备上完成。",
  ),
  toolsKicker: text("All tools", "所有工具"),
  toolsTitle: text("26 everyday conversions, all right here", "二十六种常用转换，都在这里"),
  whyKicker: text("Why Wemute", "为什么是 Wemute"),
  whyTitle: text("Fast, free, and your files never leave you.", "快、免费，而且你的文件不会离开你。"),
  why: [
    {
      figure: "0",
      unit: text("", "次"),
      title: text("Uploads", "上传"),
      body: text(
        "Conversion happens in your browser. Photos and videos never pass through any server.",
        "转换在浏览器里完成。照片和视频不会经过任何服务器。",
      ),
    },
    {
      figure: "3",
      unit: text("sec", "秒"),
      title: text("No queue", "不用排队"),
      body: text(
        "No upload or download wait — a batch of photos is done in seconds.",
        "没有上传和下载等待，一批照片几秒就转好。",
      ),
    },
    {
      figure: "26",
      unit: text("", "种"),
      title: text("Everyday conversions", "常用转换"),
      body: text(
        "Photos, screenshots, videos and recordings — the formats you meet day to day are covered.",
        "照片、截图、视频、录音，日常会遇到的格式基本都有。",
      ),
    },
  ],
  /** Image tools shown before "All 16 →" in the home index. */
  popularImage: ["heic-to-jpg", "png-to-jpg", "jpg-to-png", "webp-to-jpg", "jpg-to-webp", "compress-image", "compress-image-to-100kb", "resize-image"],
  faqs: [
    {
      q: text("Is Wemute really free?", "Wemute 真的免费吗？"),
      a: text(
        "Yes. There is no account, no trial, no watermark and no ads.",
        "是的。无需账号，没有试用期，没有水印，也没有广告。",
      ),
    },
    {
      q: text("Is Wemute open source?", "Wemute 是开源的吗？"),
      a: text(
        "Yes. The code for this website and the Mac app is on GitHub under the AGPL-3.0 licence, so anyone can check how files are handled.",
        "是的。这个网站和 Mac 应用的代码都在 GitHub 上，以 AGPL-3.0 协议开源，文件是怎么处理的，谁都可以去看。",
      ),
    },
    {
      q: text("What does the Mac app do that this website doesn't?", "Mac 版比网页版多了什么？"),
      a: text(
        "The website handles images, video and audio. The free Mac app also converts Word, Excel, PowerPoint, iWork, PDF, e-books, fonts and archives, shrinks any file to a size you pick, reads text from scans, removes noise from voice recordings, and has a command line and an MCP server for AI agents.",
        "网页版处理图片、视频和音频。免费的 Mac 版还能转 Word、Excel、PowerPoint、iWork、PDF、电子书、字体和压缩包，把任何文件压到你选的大小，识别扫描件里的文字，去掉录音里的噪音，并且有命令行和给 AI 智能体用的 MCP。",
      ),
    },
    {
      q: text("How can a website convert files without uploading them?", "网站怎么能不上传就转换文件？"),
      a: text(
        "Modern browsers can run compiled code at near-native speed. Wemute ships its converters — including FFmpeg for video and audio — to your browser, which then processes files using your device's processor.",
        "现代浏览器可以以接近原生的速度运行编译后的代码。Wemute 把转换器（包括处理音视频的 FFmpeg）发送到你的浏览器，再由浏览器使用你设备的处理器处理文件。",
      ),
    },
    {
      q: text("Does it work on my phone?", "手机上可以用吗？"),
      a: text(
        "Image tools work well on phones. Video conversion works too but is slower and limited by the phone's memory, so very large videos are best converted on a computer.",
        "图片工具在手机上表现很好。视频转换也能用，但速度较慢并受手机内存限制，超大视频建议在电脑上转换。",
      ),
    },
  ],
};

export interface LegalPage {
  slug: "privacy" | "terms" | "about";
  metaTitle: Text;
  metaDescription: Text;
  title: Text;
  intro: Text;
  sections: { heading: Text; body: Text }[];
}

export const LEGAL: LegalPage[] = [
  {
    slug: "privacy",
    metaTitle: text("Privacy Policy | Wemute", "隐私政策 | Wemute"),
    metaDescription: text(
      "How Wemute keeps your files on your device, and what limited website data is used for optional analytics.",
      "Wemute 如何让你的文件留在本机，以及可选的访问统计会使用哪些有限的网站数据。",
    ),
    title: text("Privacy Policy", "隐私政策"),
    intro: text(
      "Wemute is built so that the file work happens on your device. This policy separates that core processing from the limited data a public website needs to run.",
      "Wemute 的设计让文件处理在你的设备上完成。本政策将这一核心处理与公开网站运营所需的有限数据区分开来。",
    ),
    sections: [
      {
        heading: text("Your files", "你的文件"),
        body: text(
          "Files you add are read and converted inside your browser. Their contents, names and metadata are never sent to Wemute or anyone else, and they disappear when you close or reload the page.",
          "你添加的文件在浏览器内读取和转换。文件内容、文件名和元数据不会发送给 Wemute 或任何第三方，关闭或刷新页面后即会消失。",
        ),
      },
      {
        heading: text("Converter code", "转换器代码"),
        body: text(
          "Video and audio tools download the open-source FFmpeg engine (about 10 MB to download) from the jsDelivr content network the first time you use them. This request contains no file data; jsDelivr sees only a normal request for a public file.",
          "视频和音频工具首次使用时会从 jsDelivr 内容分发网络下载开源的 FFmpeg 引擎（下载约 10 MB）。该请求不包含任何文件数据，jsDelivr 只会看到一个对公开文件的普通请求。",
        ),
      },
      {
        heading: text("Analytics", "访问统计"),
        body: text(
          "If you agree, Google Analytics records anonymous page views and counts of conversions (for example, '3 files converted to JPG'). It never receives file names, contents or sizes tied to a file. Declining has no effect on any tool.",
          "在你同意的情况下，Google Analytics 会记录匿名的页面访问和转换次数（例如“3 个文件转换为 JPG”）。它不会收到文件名、内容或与具体文件关联的大小。拒绝不会影响任何工具的使用。",
        ),
      },
      {
        heading: text("Contact", "联系方式"),
        body: text(
          "Questions about privacy are welcome below; you can open a private security advisory there too.",
          "关于隐私的问题，欢迎通过下方链接联系；也可以在那里提交不公开的安全报告。",
        ),
      },
    ],
  },
  {
    slug: "terms",
    metaTitle: text("Terms of Use | Wemute", "使用条款 | Wemute"),
    metaDescription: text(
      "Terms for using Wemute's free browser-based file conversion tools.",
      "使用 Wemute 免费浏览器文件转换工具的条款。",
    ),
    title: text("Terms of Use", "使用条款"),
    intro: text(
      "You may use Wemute's tools free of charge for lawful purposes. By using the site you agree to these terms.",
      "你可以出于合法目的免费使用 Wemute 的工具。使用本网站即表示你同意以下条款。",
    ),
    sections: [
      {
        heading: text("Your content", "你的内容"),
        body: text(
          "You are responsible for the files you convert and must have the right to use them. Because processing happens on your device, Wemute never receives or stores your files.",
          "你需要对所转换的文件负责，并且必须拥有使用它们的权利。由于处理在你的设备上进行，Wemute 不会接收或存储你的文件。",
        ),
      },
      {
        heading: text("No warranty", "免责声明"),
        body: text(
          "The tools are provided as they are. Keep your original files: conversion results can differ between browsers and devices, and Wemute is not liable for lost or altered data.",
          "本工具按现状提供。请保留原始文件：不同浏览器和设备的转换结果可能有所不同，Wemute 不对数据丢失或改变承担责任。",
        ),
      },
      {
        heading: text("Open-source components", "开源组件"),
        body: text(
          "Wemute uses FFmpeg (LGPL/GPL), libheif via heic-to (LGPL-3.0), React (MIT) and fflate (MIT). Their source code is available from their projects.",
          "Wemute 使用了 FFmpeg（LGPL/GPL）、通过 heic-to 使用的 libheif（LGPL-3.0）、React（MIT）和 fflate（MIT）。其源代码可从各自项目获取。",
        ),
      },
      {
        heading: text("Changes", "条款变更"),
        body: text(
          "These terms may be updated as the service changes. The date at the top shows the latest version.",
          "随着服务调整，本条款可能会更新。页面顶部的日期为最新版本日期。",
        ),
      },
    ],
  },
  {
    slug: "about",
    metaTitle: text("About Wemute — Private File Conversion in Your Browser", "关于 Wemute — 在浏览器中私密地转换文件"),
    metaDescription: text(
      "Wemute is an independent set of free file tools built around one idea: convert files on your own device instead of uploading them.",
      "Wemute 是一组独立的免费文件工具，核心理念只有一个：在你自己的设备上转换文件，而不是上传。",
    ),
    title: text("About Wemute", "关于 Wemute"),
    intro: text(
      "Wemute is an independent utility made for one everyday job: turning a file into the format you need, without handing it to a stranger's server.",
      "Wemute 是一个独立的小工具，专注于一件日常小事：把文件转换成你需要的格式，而不必交给陌生的服务器。",
    ),
    sections: [
      {
        heading: text("How it works", "工作原理"),
        body: text(
          "Images are decoded and re-encoded with your browser's own graphics engine; HEIC uses libheif compiled to WebAssembly; video and audio use FFmpeg compiled to WebAssembly. Everything runs in your tab.",
          "图片使用浏览器自身的图形引擎解码和重新编码；HEIC 使用编译为 WebAssembly 的 libheif；音视频使用编译为 WebAssembly 的 FFmpeg。一切都在你的浏览器标签页中运行。",
        ),
      },
      {
        heading: text("Open source", "开源"),
        body: text(
          "The website and the Mac app are open source under the AGPL-3.0 licence. The code is on GitHub at github.com/realAllenSong/wemute.",
          "网站和 Mac 应用都以 AGPL-3.0 协议开源，代码在 GitHub 上：github.com/realAllenSong/wemute。",
        ),
      },
      {
        heading: text("Principles", "原则"),
        body: text(
          "Sensible defaults, batches first, no accounts, no watermarks, no ads.",
          "合理的默认设置、批量优先、无需账号、没有水印、没有广告。",
        ),
      },
      {
        heading: text("Contact", "联系"),
        body: text(
          "Suggestions for new tools and bug reports are welcome below.",
          "欢迎通过下方链接提出新工具建议或反馈问题。",
        ),
      },
    ],
  },
];

export const LEGAL_BY_SLUG = new Map(LEGAL.map((page) => [page.slug, page]));
