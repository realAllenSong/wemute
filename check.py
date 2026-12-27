"""The released Wemute, on the macOS this runs on: its window, its conversions and three of its AI tools."""
import glob, json, os, time, zipfile
from common import *

URL = "https://github.com/realAllenSong/wemute/releases/download/v0.9.7/Wemute-0.9.7-macos-arm64.zip"
app = install(URL, "Wemute"); X = app + "/Contents/MacOS/Wemute"; FF = app + "/Contents/Resources/wemute/runtime/bin/"
IN = os.path.abspath("in"); os.makedirs(IN, exist_ok=True); ENV = {"WEMUTE_LANGUAGE": "en"}


def cli(*args, timeout=240):
    code, o, e = run(X, "--cli", *args, timeout=timeout, env=ENV); rows = []
    for line in o.splitlines():
        try: rows.append(json.loads(line))
        except ValueError: pass
    if not rows: say("   ", code, o[-300:], e[-900:])
    return code, rows, o + e


def convert(what, name, *action, look=None, timeout=240):
    out = os.path.abspath("made/" + what.replace(" ", "-")); t = time.time()
    code, rows, raw = cli("convert", f"{IN}/{name}", *(("--action", action[0]) if action else ()), "--out", out, timeout=timeout)
    files = [r for r in rows if r.get("type") == "file"]; made = [r["output"] for r in files if r.get("ok") and os.path.exists(r["output"])]
    fine = bool(made) and all(os.path.getsize(m) > 0 for m in made if os.path.isfile(m)) and (look is None or look(made[0]))
    check(fine, what, f"{time.time() - t:.1f} s {[os.path.basename(m) for m in made]} {[r.get('error') for r in files if r.get('error')]}"); 
    if not fine: say("   ", raw[-900:])
    return made


def probe(path):
    code, o, e = run(FF + "ffprobe", "-v", "error", "-show_entries", "stream=codec_name,width:format=duration", "-of", "csv=p=0", path); say("     ", o.replace("\n", " ")); return code == 0 and o.strip()


def person():
    """the window, the way a person has it"""
    open_close_quit(app, "Wemute")


def screens():
    """its own start check, and pictures"""
    code, o, e = run(X, "--smoke-test", "--dump-menu", timeout=90); check(code == 0, "the start check passes", (o + e)[-200:].strip())
    for name, args in dict(main_zh=["--language", "zh", "--appearance", "light"], main_en_dark=["--language", "en", "--appearance", "dark"], tools=["--language", "en", "--show-ai-tools"],
                           settings=["--language", "zh", "--show-settings", "general"], welcome=["--language", "en", "--show-welcome", "0"]).items():
        p = f"{OUT}/{name}.png"; code, o, e = run(X, *args, "--screenshot", p, timeout=90); check(code == 0 and os.path.exists(p), f"picture {name}", e[-200:].strip())


def inputs():
    """made-up files"""
    import imageio_ffmpeg
    ff = lambda *a: run(imageio_ffmpeg.get_ffmpeg_exe(), "-y", "-v", "error", *a)
    say(ff("-f", "lavfi", "-i", "testsrc2=s=1280x720:r=30", "-f", "lavfi", "-i", "sine=440", "-t", "4", "-pix_fmt", "yuv420p", "-c:v", "libx264", "-c:a", "aac", f"{IN}/clip.mov"))
    say(ff("-f", "lavfi", "-i", "sine=330:r=44100", "-t", "6", f"{IN}/tone.wav")); say(ff("-f", "lavfi", "-i", "testsrc2=s=1200x800", "-frames:v", "1", f"{IN}/picture.png"))
    open("page.html", "w").write("<meta charset=utf-8><h1>Quarterly report 2026</h1><p>Revenue grew by 12 percent. 收入增长了百分之十二。</p>")
    say(run("textutil", "-convert", "docx", "page.html", "-output", f"{IN}/report.docx")); open(f"{IN}/table.csv", "w").write("name,amount\n咖啡,12.5\nTea,8\n")
    run("cp", f"{IN}/clip.mov", f"{IN}/视频 with ‘quotes’ é.mov")
    import AppKit
    im = AppKit.NSImage.alloc().initWithSize_((900, 300)); im.lockFocus(); AppKit.NSColor.whiteColor().set(); AppKit.NSRectFill(((0, 0), (900, 300)))
    AppKit.NSString.stringWithString_("Invoice 4711 你好").drawAtPoint_withAttributes_((60, 110), {AppKit.NSFontAttributeName: AppKit.NSFont.systemFontOfSize_(72)}); im.unlockFocus()
    AppKit.NSBitmapImageRep.imageRepWithData_(im.TIFFRepresentation()).representationUsingType_properties_(AppKit.NSBitmapImageFileTypePNG, {}).writeToFile_atomically_(f"{IN}/scan.png", True)
    # A person-like blob on a plain ground, for the cut-out.
    im = AppKit.NSImage.alloc().initWithSize_((800, 1000)); im.lockFocus(); AppKit.NSColor.colorWithRed_green_blue_alpha_(.55, .75, .9, 1).set(); AppKit.NSRectFill(((0, 0), (800, 1000)))
    AppKit.NSColor.colorWithRed_green_blue_alpha_(.45, .2, .15, 1).set(); AppKit.NSBezierPath.bezierPathWithOvalInRect_(((270, 560), (260, 320))).fill(); AppKit.NSBezierPath.bezierPathWithRoundedRect_xRadius_yRadius_(((160, 0), (480, 580)), 160, 160).fill(); im.unlockFocus()
    AppKit.NSBitmapImageRep.imageRepWithData_(im.TIFFRepresentation()).representationUsingType_properties_(AppKit.NSBitmapImageFileTypePNG, {}).writeToFile_atomically_(f"{IN}/person.png", True)
    say(sorted(os.listdir(IN)))


def vision():
    """the two Vision calls on their own, with the whole error"""
    import traceback, Quartz, Vision, objc, Foundation
    url = Foundation.NSURL.fileURLWithPath_(f"{IN}/scan.png"); image = Quartz.CGImageSourceCreateImageAtIndex(Quartz.CGImageSourceCreateWithURL(url, None), 0, None); say("pyobjc", objc.__version__)
    for name, options in (("RecognizeText", {}), ("RecognizeText", None), ("GenerateForegroundInstanceMask", {}), ("GenerateForegroundInstanceMask", None)):
        try:
            request = getattr(Vision, f"VN{name}Request").alloc().init(); say("  ", name, options, Vision.VNImageRequestHandler.alloc().initWithCGImage_options_(image, options).performRequests_error_([request], None))
        except Exception: say("  ", name, options, traceback.format_exc()[-700:])


def conversions():
    """conversions people use"""
    code, rows, raw = cli("doctor"); say("   doctor:", [(r["name"], r["ok"]) for r in rows if "name" in r])
    for what, name, action, look in [("video to H.264", "clip.mov", "format:video:MP4 (H.264)", probe), ("video to H.265", "clip.mov", "format:video:MP4 (H.265)", probe), ("video to WebM", "clip.mov", "format:video:WebM (VP9)", probe),
                                     ("video to GIF", "clip.mov", "format:video:Animated GIF", probe), ("odd file name", "视频 with ‘quotes’ é.mov", "format:video:MP4 (H.264)", probe), ("sound to MP3", "tone.wav", "format:audio:MP3", probe),
                                     ("sound to M4A", "tone.wav", "format:audio:M4A (AAC)", probe), ("picture to HEIC", "picture.png", "format:image:HEIC", None), ("picture to AVIF", "picture.png", "format:image:AVIF", None),
                                     ("picture to WebP", "picture.png", "format:image:WebP", None), ("picture to PDF", "picture.png", "to_pdf", None), ("compress a picture", "picture.png", "compress_200kb", lambda p: os.path.getsize(p) <= 200000),
                                     ("table to Excel", "table.csv", "format:spreadsheet:XLSX", zipfile.is_zipfile), ("read text in a picture", "scan.png", "ocr_text", lambda p: "4711" in open(p, encoding="utf-8").read())]:
        convert(what, name, action, look=look)
    code, rows, raw = cli("extract", f"{IN}/report.docx"); check("Quarterly report" in raw and "百分之十二" in raw, "text out of a Word file", raw[-200:])


def ai():
    """AI tools, with their models"""
    for m in ("birefnet", "realesrgan-photo", "mlx-audio-separator"): t = time.time(); code, rows, raw = cli("models", "install", m, timeout=420); check(code == 0, f"model {m} installs", f"{time.time() - t:.0f} s {raw[-160:] if code else ''}")
    for what, name, action in (("remove background", "person.png", "remove_background"), ("upscale 2x", "picture.png", "upscale_photo_2"), ("separate vocals", "tone.wav", "separate_vocals")):
        for f in convert(what, name, action, timeout=420): run("cp", "-r", f, OUT)


steps(person, screens, inputs, vision, conversions, ai); finish("wemute")
