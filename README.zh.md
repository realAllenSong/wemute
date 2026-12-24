<p align="center">
  <img src="docs/images/icon.png" width="88" alt="Wemute 图标" />
</p>

<h1 align="center">Wemute</h1>

<p align="center">
  免费开源的 Mac 文件转换工具。<br/>
  拖进任何文件，读一句话，开始转换。<br/>
  一切都在你的 Mac 上完成：不用账号，不上传，不走云端。
</p>

<p align="center">
  <a href="README.md">English</a> · <a href="https://wemute.entropinia.com/zh">网站</a> · <a href="https://github.com/realAllenSong/wemute/releases/latest">下载</a> · <a href="docs/cli.md">命令行</a>
</p>

<p align="center">
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-AGPL--3.0-blue.svg" alt="AGPL-3.0 许可证" /></a>
  <img src="https://img.shields.io/badge/platform-macOS%2014%2B%20·%20Apple%20Silicon-brightgreen" alt="平台：macOS 14+，Apple 芯片" />
  <a href="https://github.com/realAllenSong/wemute/releases/latest"><img src="https://img.shields.io/github/v/release/realAllenSong/wemute?color=orange" alt="最新版本" /></a>
  <a href="https://github.com/realAllenSong/wemute/releases"><img src="https://img.shields.io/github/downloads/realAllenSong/wemute/total?color=blue" alt="下载量" /></a>
</p>

<p align="center">
  <a href="https://www.opensourcealternatives.to"><img src="https://www.opensourcealternatives.to/badge-osa.svg" alt="As seen on Open Source Alternatives" height="20" /></a>
</p>

<p align="center">
  <img src="docs/images/demo-zh.gif" width="760" alt="Wemute：空窗口；六个不同类型的文件，每种一句话；图片菜单里的格式和照片工具；⌘K 搜索工具；六个文件全部转换完成" />
  <br/><sub>Wemute 0.7.1 在 macOS 15 上的真实截图。最后一帧的转换是在 M3 Max 上真实运行的结果，只额外加了淡入淡出。</sub>
</p>

---

Wemute 是一个 Mac 上的文件转换工具。随便拖进一批文件，每种文件占一行，比如「把 3 张图片 转成 [WebP ▾]」。在这一行里换个格式，按**开始转换**，结果就出现在原文件旁边。

- **格式**：图片、视频、音频、Word、Excel、PPT、Pages、Numbers、Keynote、PDF、电子书、压缩包、字体和数据文件。
- **照片和扫描工具**：基于 Apple Vision 框架。
- **命令行**：能把任何文件变成大模型能读的文字。

Wemute 采用 AGPL 许可证，可以看作 Permute、CloudConvert、Convertio、iLovePDF 等转换工具的开源、离线替代品。想先比一比，可以看[和其他开源转换软件的对比](https://wemute.entropinia.com/zh/open-source-file-converter-mac)，以及[和 Permute 的对比](https://wemute.entropinia.com/zh/permute-alternative)。

## 为什么用 Wemute

- **不同类型的文件可以一起转。** 照片、视频、录音、Office 和 iWork 文档、PDF、电子书、字体、压缩包都能一次拖进来，Wemute 会按类型分组，你给每组选个格式就行。现在有一百多种格式和工具。
- **可以指定压缩后的大小。** 比如要压到 2 MB 以内：无损压缩够用，就用无损；不够的话，Wemute 会试不同的画质和尺寸，逐个和原图比较，选最接近的一个。如果怎么都到不了 2 MB，卡片上会用红字写出还能用的最小大小。PDF 和 PPT 只压缩里面的图片。
- **压缩后的文件在别的设备上也能打开。** HEIC 存成 JPEG，HEVC 和 HDR 视频存成 H.264 MP4，Opus 存成 AAC，发给用 Windows 或安卓的人也没问题。
- **人声降噪。** 我用 11 段真实的嘈杂录音测过，语音可懂度（STOI）从 0.812 提高到 0.875，和模型的官方代码一样。官方代码处理某些长录音时，最后半秒会没有声音，Wemute 修好了这个问题，而且不需要装 PyTorch。
- **有命令行和 MCP。** `wemute extract` 可以把 PDF、扫描件、表格、带备注的 PPT、带附件的邮件和压缩包转成 Markdown。装上 `wemute mcp` 后，Claude Code、Codex、Cursor 也能用这些工具。
- **所有处理都在你的 Mac 上完成。** 文件不会上传，也不用注册账号。软件免费，不加水印，也不会保存你转过哪些文件。

### 一些细节

| 情况 | Wemute 的处理 |
|---|---|
| Windows 上打的中文压缩包 | 中文文件名正常显示，不会乱码 |
| CSV 里有邮编、身份证号 | 保留开头的 0；16 位以上的号码按文本存，Excel 不会改掉后几位 |
| 斜着拍的一页纸 | 按纸张真实的长宽比拉平。一张倾斜 32° 的 A4 测试页，结果是 1:1.412，真正的 A4 是 1:1.414 |
| 双栏的扫描件 | 先读完左栏，再读右栏 |
| 有几页是扫描的 PDF | 只对扫描的那几页做文字识别 |
| iPhone 拍的 HDR 视频 | 转 H.264 时会调到标准亮度，画面不会发灰 |
| 带日期和地点的 HEIC 照片 | 转成 JPEG 后保留日期和地点 |
| 2019 年的老照片 | 新文件的日期也是 2019 年，按时间排序不会乱 |
| 几个同名的文件 | 新文件自动编号，不会覆盖已有的文件 |
| 一批里有一个坏文件 | 其他文件照常转换，坏的那个可以重试 |
| 连拍了一串差不多的照片 | 把疑似重复和模糊的照片复制到一个文件夹，并附一份报告，原片不会动 |
| 有好几张工作表的 Excel | 每张表存成一个 CSV |
| 转到一半按了停止 | 不会留下没转完的文件 |
| 下载模型时卡住 | 30 秒没有响应就换镜像，继续下载 |
| 更新之后打不开 | 自动恢复到之前的版本 |

## v0.9 新功能

- **压缩（v0.9.0）**：任何文件都能压。选一个大小（200 KB 到 25 MB，或者自己填），或者选「肉眼无损，尽量小」。一段 1 分钟的 1080p 访谈从 19.4 MB 压到 9.1 MB，还是 1080p；一张 iPhone 照片从 1.2 MB 的 HEIC 变成 941 KB 的 JPEG。
- **人声降噪（v0.8.0）**：拖入一段讲话的录音，拿回去掉背景噪音的版本（ClearerVoice MossFormer2，在 CPU 上运行）。在 11 段真实带噪录音上，得分与 ClearerVoice 官方代码相同。
- **给 AI 智能体用**：`wemute mcp` 是一个 MCP 服务器，Claude Code、Codex、Cursor、Claude Desktop 等智能体可以直接用 Wemute 读取和转换文件。**设置 › 集成** 里还能一键安装 `wemute` 技能，教 Claude Code 和 Codex 使用命令行。详见 [docs/cli.md](docs/cli.md#wemute-mcp--wemute-for-ai-agents)。

所有版本：[更新记录](CHANGELOG.zh.md) · [GitHub Releases](https://github.com/realAllenSong/wemute/releases)。

## 功能

### 几乎什么都能转

| 文件 | 可以变成 |
|---|---|
| 图片：HEIC、JPG、PNG、WebP、AVIF、TIFF、GIF、BMP、RAW | 上述任意格式、合成一个 PDF、打包 ZIP |
| 视频：MOV、MP4、MKV、WebM、AVI | MP4 H.264 或 H.265（硬件编码）、ProRes、MKV、WebM、GIF、字幕 |
| 音频：WAV、MP3、M4A、FLAC、AIFF、OGG、Opus | 上述任意格式、文字稿 |
| Word、Pages、RTF、ODT | PDF、DOCX、ODT、RTF、TXT、HTML |
| Excel、Numbers、CSV | XLSX、CSV、JSON、PDF、ODS |
| PowerPoint、Keynote | PDF、PPTX、ODP、每页一张 PNG |
| PDF | Word、页面图片、文字、合并 PDF、可搜索 PDF |
| 电子书：EPUB、MOBI、AZW3 | EPUB、MOBI、AZW3、PDF |
| Markdown、HTML、JSON | DOCX、PDF、HTML、CSV、XLSX |
| 字体、SVG、压缩包 | WOFF2、TTF、OTF、WOFF；PNG、PDF；解压后的文件夹 |

- **记住你的选择**：每种文件在设置里都有默认格式，你每次选的格式会成为下一次的默认。
- **从不覆盖文件**：可以保存到原文件夹，也可以保存到你指定的文件夹；还可以给每个输出文件名加上"-wemute"后缀。
- **批量并行**：图片用多个核心同时处理，视频用硬件编码，文档单独排队。
- **什么都能压小**：任何文件压到你选的大小，或者在肉眼无损的前提下压到最小，压出来的格式任何设备都能打开。

<p align="center"><img src="docs/images/menu-image-zh.jpg" width="760" alt="图片菜单：格式、照片工具、识别并排" /></p>

### 基于 Apple 框架的照片和扫描工具

这些工具不用下载任何东西，在神经网络引擎上运行：

- **文字识别（OCR）**：识别中英文，输出文字、Word 或可搜索的 PDF；扫描版 PDF 也能变成可搜索的。
- **扫描矫正**：手机拍的纸张，拉平、裁边成扫描件，可选彩色或黑白。
- **证件照换底**：白、蓝、红三种底色，发丝间露出的旧背景也会一起去掉。
- **背景虚化**：背景模糊，人物保持清晰。
- **智能裁剪**：围绕主体裁成 1:1、4:5、16:9、9:16。
- **人脸打码**：模糊或马赛克。
- **自动扶正**：把拍歪的地平线扶正。
- **识别二维码和条码。**
- **挑出模糊和重复的照片。**
- **去背景**：Apple 的主体抠图。

<p align="center"><img src="docs/images/photo-tools.jpg" width="760" alt="原图、去背景、证件照、背景虚化，以及手机拍的纸张变成扫描件" /></p>

### 可选的本地模型

第一次用到时才下载：

- **图片放大** 2× 或 4×（Real-ESRGAN）。
- **擦除**：涂抹想去掉的东西（LaMa）。最适合文字、水印和小物体；复杂背景前的人物可能会糊。
- **人声分离**（Demucs，在 MLX 上运行）。
- **人声降噪**：去掉录音里的背景噪音，保留清楚的人声（ClearerVoice MossFormer2，48 kHz，在 CPU 上运行，处理 1 秒音频约 0.2 秒）。

### 字幕和朗读（借助 ThunderTalk）

装了 [ThunderTalk](https://github.com/realAllenSong/ThunderTalk) 以后，Wemute 会多出两种选择：

- **字幕**：视频和音频可以生成 SRT、VTT、文字稿，或者分说话人的文字稿。用的是 ThunderTalk 里你下载的最准的模型。
- **朗读**：TXT、Markdown、Word、PDF 可以读成 M4A，声音用 VoxCPM2。

Wemute 找到 ThunderTalk 后，**设置 › 集成**里会显示**已连接**。

### 和 macOS 融为一体

- **⌘K（右上角的「搜索工具」）**：输入"转 pdf""去背景""ocr"，或直接往下翻全部工具。菜单栏里的**工具**菜单列着同样的工具。先选工具再拖文件，下一次拖进来的文件就直接用它。
- **访达快速操作**：右键文件 › 快速操作 ›「Wemute：去背景」「转成 PDF」「生成字幕」等。
- **快捷指令**：一个「Wemute 转换」快捷指令，可以接进你的自动化流程。
- **设置窗口**：外观（浅色、深色或跟随系统）、每种文件的默认格式、保存位置、可选组件。
- **Quick Look**：每个文件都有缩略图，按空格键可以预览。

| | |
|---|---|
| ![全部工具一屏浏览](docs/images/tools-zh.jpg) | ![设置 › 集成](docs/images/settings-zh.jpg) |

## 给脚本和 AI 智能体用

`wemute extract` 能把任何文件或文件夹变成大模型能读的 Markdown、纯文本或 JSON 行。研究报告、业绩电话会、截图、表格、邮件都可以交给它。

```sh
wemute extract 季度报告.pdf                    # Markdown 输出到 stdout
wemute extract 业绩电话会.m4a --speakers       # 谁说了什么，带时间戳
wemute extract 研究资料/ --format json > docs.jsonl   # 每个文件一行 JSON
wemute convert --action remove_background *.jpg      # 不开窗口，调用任意工具
wemute actions                                       # 列出所有工具的 id
```

- stdout 只输出结果，第三方库的日志一律进 stderr。
- 退出码是 0 或 1，错误码稳定。
- 每种文件类型都有一项验收测试，在打包后的 app 上运行。

在**设置 › 集成 › 命令行工具**里安装这个命令。完整说明见 [docs/cli.md](docs/cli.md)。

智能体也可以直接用 Wemute：`claude mcp add wemute -- wemute mcp`（或 `codex mcp add …`）把它加成 MCP 服务器；**设置 › 集成 › AI 智能体技能** 会教 Claude Code 和 Codex 使用这些命令。

## 安装

1. 从[最新版本](https://github.com/realAllenSong/wemute/releases/latest)下载 `.dmg` 安装包。
2. 打开 DMG，双击 Wemute，它会自己装好并打开。
3. 把文件拖进窗口。

需要 macOS 14 或更高版本，Apple 芯片。Wemute 使用 Developer ID 签名、经过 Apple 公证，打开时不会有警告，之后会自动更新。

下面这些不随 app 打包，文件第一次需要时才提示下载：

| 组件 | 大小 | 用途 |
|---|---|---|
| LibreOffice | 约 300 MB | Office 文档、Pages、Numbers、Keynote |
| Calibre | 约 360 MB | MOBI、AZW3 |
| Pandoc | 约 40 MB | Markdown、网页转 Word |

每个组件都从官方来源下载，并按固定的 SHA-256 校验。可以在**设置 › 组件**里随时移除。

### 从源码构建

```sh
git clone https://github.com/realAllenSong/wemute.git && cd wemute
uv sync --dev
uv run wemute                      # 从源码运行
./scripts/build-macos.sh           # 构建 dist/Wemute.app（自带 FFmpeg）
./scripts/package-macos.sh         # 签名并公证的 DMG（需要 Developer ID）
```

## 网页版

最常用的图片、视频、音频转换也可以在浏览器里完成：[wemute.entropinia.com](https://wemute.entropinia.com/zh)。

- 文件不会上传。
- 图片用浏览器自带的编码器处理。
- 视频用编译成 WebAssembly 的 FFmpeg 处理。

网站源码在 [`apps/web`](apps/web)。

## 隐私

不需要账号，不上传文件，不收集遥测。文件都由你 Mac 上的进程处理。只有在下载你选择的组件或模型、以及检查 app 更新时才会联网。

## 开发

```sh
uv run pytest                          # 单元和集成测试
uv run python -m wemute --smoke-test   # 加载完整界面后退出
```

- `src/wemute/`：app（PySide6 + QML）和各个 worker。
  - `engines/`：转换引擎。
  - `extract.py`、`cli.py`：命令行。
- `apps/web/`：网页版，一个 Astro 站点，有 119 项浏览器测试。
- `docs/plans/`：每一轮开发的设计文档。

## 许可证

Wemute 是自由软件，采用 [GNU Affero 通用公共许可证 v3.0](LICENSE)，署名要求见 [NOTICE](NOTICE)。如果分发 Wemute 或基于它的作品，或通过网络把它提供给别人使用，需要以同样的许可证公开源代码，并保留 NOTICE 要求的署名。

**商业授权：**如果想在闭源产品或服务中使用 Wemute 的代码，或需要 AGPL 以外的条款，请[联系我们](mailto:song@entropinia.com)。欢迎按 [CONTRIBUTING](CONTRIBUTING.md) 中的条款贡献代码。

它建立在下面这些项目之上，它们各自保留自己的许可证：

- Apple 的 Vision 和 Core Image 框架；
- FFmpeg、LibreOffice、Calibre、Pandoc；
- PyMuPDF、pdfium；
- LaMa、Real-ESRGAN、Demucs、ClearerVoice；
- Qt for Python；
- Sparkle。

**设置 › 关于**里逐一列出了这些项目，并附有许可证链接。
