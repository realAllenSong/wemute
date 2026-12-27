"""Installs a released Mac app on a clean machine and drives it from outside. Shared by the check.py scripts."""
import glob, os, platform, plistlib, shutil, subprocess, sys, time, traceback, urllib.request
import Quartz

OUT = os.path.abspath("out"); os.makedirs(OUT, exist_ok=True)
wrong = []


def say(*w):
    print(*w, flush=True)


def check(ok, what, detail=""):
    say("PASS" if ok else "FAIL", what, f"| {detail}" if detail != "" else "")
    if not ok: wrong.append(what)
    return bool(ok)


def run(*cmd, timeout=120, env=None, **kw):
    try:
        r = subprocess.run([str(c) for c in cmd], capture_output=True, text=True, timeout=timeout, env={**os.environ, **(env or {})}, **kw)
        return r.returncode, r.stdout, r.stderr
    except subprocess.TimeoutExpired as e:
        return 124, str(e.stdout or ""), f"no answer in {timeout} s"


def script(text):
    return run("osascript", "-e", text, timeout=30)


def install(url, name):
    say("system", platform.mac_ver()[0], platform.machine(), run("sysctl", "-n", "hw.model")[1].strip())
    urllib.request.urlretrieve(url, "app.zip"); run("ditto", "-x", "-k", "app.zip", "unpacked")
    app = f"/Applications/{name}.app"; shutil.rmtree(app, ignore_errors=True)
    run("ditto", next(iter(glob.glob(f"unpacked/**/{name}.app", recursive=True))), app)
    run("xattr", "-w", "com.apple.quarantine", "0081;0;Safari;", app)      # as if a browser had fetched it
    info = plistlib.load(open(app + "/Contents/Info.plist", "rb")); say("version", info["CFBundleShortVersionString"], "for macOS", info.get("LSMinimumSystemVersion"))
    code, o, e = run("spctl", "-a", "-vv", app); check(code == 0, "macOS accepts the download", (o + e).replace("\n", " ")[:160])
    check(run("codesign", "--verify", "--deep", "--strict", app)[0] == 0, "signature intact")
    run("xattr", "-dr", "com.apple.quarantine", app)                       # the first-open question needs a person
    return app


def windows(owner=None, layer=None, seen=True):
    found = []
    for w in Quartz.CGWindowListCopyWindowInfo(Quartz.kCGWindowListOptionAll, 0) or []:
        b = w["kCGWindowBounds"]
        if (owner is None or w.get("kCGWindowOwnerName") == owner) and (layer is None or w.get("kCGWindowLayer") == layer) \
                and (not seen or w.get("kCGWindowIsOnscreen")):
            found.append(dict(id=w["kCGWindowNumber"], owner=w.get("kCGWindowOwnerName", ""), name=w.get("kCGWindowName") or "", layer=w.get("kCGWindowLayer"),
                              x=b["X"], y=b["Y"], w=b["Width"], h=b["Height"], on=bool(w.get("kCGWindowIsOnscreen"))))
    return found


def big(owner):
    return [w for w in windows(owner) if w["w"] > 250 and w["h"] > 150]


def wait(test, seconds, step=0.5):
    end = time.time() + seconds
    while True:
        got = test()
        if got or time.time() > end: return got
        time.sleep(step)


def picture(name):
    run("screencapture", "-x", f"{OUT}/{name}.png")


def pids(name):
    return run("pgrep", "-x", name)[1].split()


def close_window(process):
    return script(f'tell application "System Events" to tell process "{process}" to click (first button of window 1 whose subrole is "AXCloseButton")')


def quit_app(process, seconds=20):
    script(f'tell application "{process}" to quit'); return wait(lambda: not pids(process), seconds)


def key(code, using=""):
    return script(f'tell application "System Events" to key code {code}' + (f" using {using}" if using else ""))


def open_close_quit(app, process, settle=12):
    """What everybody does with a window app."""
    say("## open, close, open again, quit")
    t = time.time(); run("open", app); check(wait(lambda: big(process), 60), "a window opens", f"{time.time() - t:.1f} s")
    time.sleep(settle); picture("1-open"); check(pids(process) and big(process), "still there after a while", big(process)[:2])
    _, _, e = close_window(process); time.sleep(4); picture("2-closed")
    gone = not big(process); check(gone, "the close button closes it", e.strip()[:120]); say("   process after closing:", "running" if pids(process) else "gone")
    run("open", app); check(wait(lambda: big(process), 40), "it opens again"); time.sleep(3); picture("3-again")
    check(quit_app(process), "it quits"); return gone


def finish(*words):
    time.sleep(6); crashes = []
    for d in (os.path.expanduser("~/Library/Logs/DiagnosticReports"), "/Library/Logs/DiagnosticReports"):
        for f in glob.glob(d + "/*"):
            if any(w.lower() in os.path.basename(f).lower() for w in words): crashes.append(os.path.basename(f)); run("cp", f, OUT)
    check(not crashes, "no crash or hang report", crashes)
    say("\nRESULT", platform.mac_ver()[0], f"{len(wrong)} wrong", wrong); sys.exit(1 if wrong else 0)


def steps(*functions):
    """Every step runs even when one before it broke."""
    for f in functions:
        say(f"\n## {f.__doc__ or f.__name__}")
        try: f()
        except Exception: traceback.print_exc(); check(False, f"step {f.__name__} ran")
