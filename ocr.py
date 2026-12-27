import sys, Quartz, Vision, Foundation
url = Foundation.NSURL.fileURLWithPath_(sys.argv[1]); img = Quartz.CGImageSourceCreateImageAtIndex(Quartz.CGImageSourceCreateWithURL(url, None), 0, None)
def go(label, options, **kw):
    try:
        r = Vision.VNRecognizeTextRequest.alloc().init(); r.setRecognitionLevel_(kw.get("level", 0))
        if "langs" in kw: r.setRecognitionLanguages_(kw["langs"])
        ok, e = Vision.VNImageRequestHandler.alloc().initWithCGImage_options_(img, options).performRequests_error_([r], None)
        print("py", label, ok, e, [o.topCandidates_(1)[0].string() for o in r.results() or []], flush=True)
    except Exception as x: print("py", label, "EXC", x, flush=True)
go("None", None); go("None again", None); go("None fast", None, level=1); go("None zh", None, langs=["zh-Hans", "en-US"]); go("NSDictionary", Foundation.NSDictionary.dictionary()); go("{}", {})
