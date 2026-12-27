"""Text recognition on this macOS: as it is, on the processor alone, and the fast level."""
import platform, time, Quartz, Vision
from Foundation import NSData
from PIL import Image, ImageDraw, ImageFont
print("system", platform.mac_ver()[0])
im = Image.new("RGBA", (1000, 260), "white"); d = ImageDraw.Draw(im); f = ImageFont.truetype("/System/Library/Fonts/Helvetica.ttc", 60); d.text((40, 40), "Quarterly report 2026", fill="black", font=f)
f2 = ImageFont.truetype("/System/Library/Fonts/STHeiti Medium.ttc", 60); d.text((40, 140), "收入增长了三成", fill="black", font=f2)
w, h = im.size; data = NSData.dataWithBytes_length_(im.tobytes(), w * h * 4)
cg = Quartz.CGImageCreate(w, h, 8, 32, w * 4, Quartz.CGColorSpaceCreateWithName(Quartz.kCGColorSpaceSRGB), Quartz.kCGImageAlphaNoneSkipLast, Quartz.CGDataProviderCreateWithCFData(data), None, False, 0)
def read(name, setup):
    r = Vision.VNRecognizeTextRequest.alloc().init(); r.setRecognitionLanguages_(["zh-Hans", "en-US"]); t = time.time()
    try:
        setup(r); ok, e = Vision.VNImageRequestHandler.alloc().initWithCGImage_options_(cg, None).performRequests_error_([r], None)
        print("OCR", name, "ok" if ok else f"failed {e}"[:200], [o.topCandidates_(1)[0].string() for o in r.results() or []], f"{time.time() - t:.1f}s")
    except Exception as x: print("OCR", name, "raised", repr(x)[:200])
def device(r):
    stages, e = r.supportedComputeStageDevicesAndReturnError_(None); print("   stages", {str(k): [type(v).__name__ for v in vs] for k, vs in (stages or {}).items()}, e)
    for k, vs in (stages or {}).items():
        for v in vs:
            if "CPU" in type(v).__name__: r.setComputeDevice_forComputeStage_(v, k)
read("accurate", lambda r: r.setRecognitionLevel_(0)); read("accurate, cpu only", lambda r: (r.setRecognitionLevel_(0), r.setUsesCPUOnly_(True))); read("accurate, cpu device", lambda r: (r.setRecognitionLevel_(0), device(r)))
for rev in (1, 2, 3, 4): read(f"accurate, revision {rev}", lambda r: (r.setRecognitionLevel_(0), r.setRevision_(rev), r.setUsesCPUOnly_(True)))
read("fast", lambda r: r.setRecognitionLevel_(1))
