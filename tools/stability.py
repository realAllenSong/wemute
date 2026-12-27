"""Use the built Wemute over and over and fail on anything a user would notice.

    uv run python tools/stability.py dist/Wemute.app [--seconds 60] [--reference /Applications/Wemute.app]

Each round converts the same files through the app's command line, asks its MCP server the same questions, breaks off
a conversion half way and opens the window's code without a screen. It fails on a hang, a crash report, a failed or
missing output, a result that differs from the first round, a process or an unfinished file left behind, a last third
clearly slower than the first, and an MCP server that keeps growing.

With --reference, every result is also compared with another build's: run it before and after a dependency update.
It uses its own home folder, never the user's settings or files, and takes neither the screen nor the network.
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import signal
import statistics
import subprocess
import sys
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REPORTS = Path.home() / "Library/Logs/DiagnosticReports"
AT_ONCE = 4  # people drop several files, and agents call it in parallel
CALL_S = 60  # no conversion here takes more than a few seconds
LOSSY = (3.0, 24)  # another build's picture: mean difference per channel (0-255), and at the 99.9th percentile


def make_files(folder: Path) -> dict[str, Path]:
    """The kinds of picture that break converters, plus text, a table and a sound."""
    import math
    import struct
    import wave

    from PIL import Image, ImageCms, ImageDraw

    folder.mkdir(parents=True, exist_ok=True)

    def picture(mode: str, size: tuple[int, int] = (640, 420)) -> Image.Image:
        ramp = Image.linear_gradient("L").resize(size)
        image = Image.merge("RGB", (ramp, ramp.transpose(Image.Transpose.FLIP_LEFT_RIGHT), ramp.transpose(Image.Transpose.ROTATE_180)))
        draw = ImageDraw.Draw(image)
        draw.ellipse((60, 60, 260, 260), fill=(210, 40, 40))
        draw.rectangle((330, 90, 560, 330), outline=(20, 30, 160), width=9)
        if mode == "RGBA":
            image.putalpha(ramp)
        return image.convert(mode)

    files = {name: folder / name for name in ("photo.jpg", "clear.png", "print.jpg", "deep.png", "moving.gif", "pages.tiff",
                                              "notes.md", "table.csv", "tone.wav")}
    exif = Image.Exif()
    exif[0x0112] = 6  # taken upright: must come out turned
    picture("RGB").save(files["photo.jpg"], quality=92, exif=exif, icc_profile=ImageCms.ImageCmsProfile(ImageCms.createProfile("sRGB")).tobytes())
    picture("RGBA").save(files["clear.png"])
    picture("CMYK").save(files["print.jpg"], quality=92)
    Image.linear_gradient("L").resize((400, 300)).convert("I").point(lambda v: v * 257).convert("I;16").save(files["deep.png"])
    frames = [picture("RGB", (200, 140)).rotate(angle) for angle in (0, 30, 60)]
    frames[0].save(files["moving.gif"], save_all=True, append_images=frames[1:], duration=120, loop=0)
    frames[0].save(files["pages.tiff"], save_all=True, append_images=frames[1:])
    files["notes.md"].write_text("# Report 报告\n\n- one 一\n- two 二\n\n| a | b |\n|---|---|\n| 1 | 2 |\n", encoding="utf-8")
    files["table.csv"].write_text("name,count\n苹果,3\npear,4\n", encoding="utf-8")
    with wave.open(str(files["tone.wav"]), "wb") as sound:
        sound.setparams((1, 2, 16000, 0, "NONE", ""))
        sound.writeframes(b"".join(struct.pack("<h", int(9000 * math.sin(i / 11))) for i in range(16000)))
    return files


JOBS = [
    ("photo.jpg", "format:image:WebP"), ("photo.jpg", "format:image:PNG"), ("photo.jpg", "format:image:HEIC"),
    ("photo.jpg", "compress_200kb"), ("photo.jpg", "images_to_pdf"), ("clear.png", "format:image:TIFF"), ("clear.png", "format:image:JPEG"),
    ("clear.png", "format:image:AVIF"), ("clear.png", "compress"), ("print.jpg", "format:image:PNG"), ("print.jpg", "compress"),
    ("deep.png", "format:image:JPEG"), ("deep.png", "format:image:WebP"), ("deep.png", "compress"), ("moving.gif", "format:image:WebP"), ("pages.tiff", "format:image:PNG"),
    ("notes.md", "format:data:HTML"), ("notes.md", "format:data:PDF"), ("table.csv", "format:spreadsheet:XLSX"),
    ("tone.wav", "format:audio:FLAC"), ("tone.wav", "format:audio:MP3"),
]


def look(path: Path):
    """What a person would see in the file, not its bytes: ('picture', [arrays]) or ('text', str) or ('size', n)."""
    import numpy
    from PIL import Image, ImageSequence

    kind = path.suffix.lower()
    if kind == ".heic":  # Pillow has no HEIC reader; macOS has one
        turned = path.with_suffix(".heic.png")
        subprocess.run(["sips", "-s", "format", "png", str(path), "--out", str(turned)], check=True, capture_output=True, timeout=CALL_S)
        path, kind = turned, ".png"
    if kind in {".png", ".jpg", ".jpeg", ".webp", ".tiff", ".tif", ".gif", ".avif", ".bmp"}:
        with Image.open(path) as image:
            return "picture", [numpy.asarray(frame.convert("RGBA"), dtype="int16") for frame in ImageSequence.Iterator(image)]
    if kind == ".pdf":
        import pypdfium2

        document = pypdfium2.PdfDocument(path)
        return "picture", [numpy.asarray(page.render(scale=1).to_pil().convert("RGBA"), dtype="int16") for page in document]
    if kind == ".xlsx":
        import openpyxl

        return "text", repr([[cell.value for cell in row] for row in openpyxl.load_workbook(path).active.iter_rows()])
    if kind in {".html", ".txt", ".md", ".csv", ".json"}:
        return "text", path.read_text(encoding="utf-8")
    return "size", path.stat().st_size


def differs(now, before, exact: bool) -> str:
    """'' when both look the same. `exact` for two rounds of one build; another build may round a pixel differently."""
    import numpy

    if now[0] != before[0]:
        return f"{before[0]} became {now[0]}"
    if now[0] == "size":
        return "" if abs(now[1] - before[1]) <= (0 if exact else 0.02 * before[1]) else f"{before[1]} bytes became {now[1]}"
    if now[0] == "text":
        return "" if now[1] == before[1] else "the text changed"
    if [a.shape for a in now[1]] != [a.shape for a in before[1]]:
        return f"{[a.shape for a in before[1]]} became {[a.shape for a in now[1]]}"
    for a, b in zip(now[1], before[1], strict=True):
        gap = numpy.abs(a - b)
        if exact and gap.any():
            return f"pixels changed (up to {gap.max()})"
        if gap.mean() > LOSSY[0] or numpy.percentile(gap, 99.9) > LOSSY[1]:
            return f"looks different (mean {gap.mean():.1f}, 99.9 % below {numpy.percentile(gap, 99.9):.0f})"
    return ""


class App:
    def __init__(self, command: list[str], home: Path):
        self.command = command
        home.mkdir(parents=True, exist_ok=True)
        self.env = {**os.environ, "HOME": str(home), "QT_QPA_PLATFORM": "offscreen", "TMPDIR": str(home)}

    def run(self, *args: str, timeout: float = CALL_S) -> subprocess.CompletedProcess:
        return subprocess.run([*self.command, *args], capture_output=True, text=True, timeout=timeout, env=self.env, cwd="/")

    def convert(self, source: Path, action: str, out: Path) -> list[Path]:
        done = self.run("--cli", "convert", "--action", action, "--out", str(out), str(source))
        lines = [json.loads(line) for line in done.stdout.splitlines() if line.startswith("{")]
        files = [Path(line["output"]) for line in lines if line.get("output")]
        if done.returncode or not files or not all(f.is_file() and f.stat().st_size for f in files):
            raise RuntimeError(f"exit {done.returncode}, {len(files)} files: {[line['error'] for line in lines if line.get('error')] or done.stderr.strip()[-200:]}")
        return sorted(files)

    def broken_off(self, source: Path, out: Path, delay: float) -> str:
        """Quit half way: nothing may keep running, and no unfinished file may look like a result."""
        job = subprocess.Popen([*self.command, "--cli", "convert", "--action", "format:image:HEIC", "--out", str(out), "--plain", str(source)],
                               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, env=self.env, cwd="/", start_new_session=True)
        time.sleep(delay)
        job.send_signal(signal.SIGINT)
        try:
            job.wait(15)
        except subprocess.TimeoutExpired:
            os.killpg(job.pid, signal.SIGKILL)
            return "did not stop within 15 s"
        time.sleep(0.3)
        left = subprocess.run(["pgrep", "-g", str(job.pid)], capture_output=True, text=True).stdout.split()
        if left:
            os.killpg(job.pid, signal.SIGKILL)
            return f"left {len(left)} process(es) running"
        for file in out.glob("*") if out.exists() else []:
            try:
                look(file)
            except Exception as error:  # noqa: BLE001
                return f"left an unfinished {file.name}: {type(error).__name__}"
        return ""


class Mcp:
    def __init__(self, app: App):
        self.process = subprocess.Popen([*app.command, "--cli", "mcp"], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                        stderr=subprocess.DEVNULL, text=True, env=app.env, cwd="/")
        self.number = 0
        self.ask("initialize", {"protocolVersion": "2025-06-18", "capabilities": {}, "clientInfo": {"name": "stability", "version": "1"}})

    def ask(self, method: str, params: dict) -> dict:
        import select

        self.number += 1
        self.process.stdin.write(json.dumps({"jsonrpc": "2.0", "id": self.number, "method": method, "params": params}) + "\n")
        self.process.stdin.flush()
        while select.select([self.process.stdout], [], [], CALL_S)[0]:
            line = self.process.stdout.readline()
            if not line:
                raise RuntimeError("the MCP server ended")
            answer = json.loads(line)
            if answer.get("id") == self.number:
                return answer
        raise subprocess.TimeoutExpired("mcp " + method, CALL_S)

    def size(self) -> tuple[int, int]:
        """(memory in MB, open files)"""
        pid = str(self.process.pid)
        memory = int(subprocess.run(["ps", "-o", "rss=", "-p", pid], capture_output=True, text=True).stdout or 0) // 1024
        return memory, len(subprocess.run(["lsof", "-p", pid], capture_output=True, text=True).stdout.splitlines())

    def close(self) -> str:
        self.process.stdin.close()  # the client goes away
        try:
            self.process.wait(10)
            return ""
        except subprocess.TimeoutExpired:
            self.process.kill()
            return "the MCP server stays when its client has gone"


def verdict(rounds: list[float], sizes: list[tuple[int, int]], problems: list[str]) -> list[str]:
    """What is wrong over the whole run, besides what single rounds reported."""
    out = list(problems)
    if len(rounds) < 3:
        out.append(f"only {len(rounds)} round(s): too few to judge")
    third = len(rounds) // 3
    if third and statistics.median(rounds[-third:]) > 1.5 * statistics.median(rounds[:third]) + 1:
        out.append(f"slows down: {statistics.median(rounds[:third]):.1f} s → {statistics.median(rounds[-third:]):.1f} s a round")
    if len(sizes) > 1:
        if sizes[-1][0] - sizes[0][0] > 40:
            out.append(f"the MCP server grows: {sizes[0][0]} → {sizes[-1][0]} MB")
        if sizes[-1][1] - sizes[0][1] > 8:
            out.append(f"the MCP server keeps files open: {sizes[0][1]} → {sizes[-1][1]}")
    return out


def reports() -> set[str]:
    return {p.name for p in REPORTS.glob("Wemute*")} if REPORTS.exists() else set()


def command_of(target: str) -> list[str]:
    path = Path(target).resolve()
    return [str(path / "Contents/MacOS/Wemute")] if path.suffix == ".app" else [str(path)]


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("app")
    parser.add_argument("--reference", help="another build: every result must look the same there")
    parser.add_argument("--seconds", type=float, default=60)
    options = parser.parse_args(argv)
    crashed_before, problems, first, rounds, sizes = reports(), [], {}, [], []
    work = Path(tempfile.mkdtemp(prefix="wemute-stability-"))

    def note(text: str) -> None:
        if text not in problems:
            problems.append(text)
            print("  ✗", text, flush=True)

    def result(which: App, name: str, action: str, out: Path) -> list:
        return [look(f) for f in which.convert(files[name], action, out / action.replace(":", "_") / name)]

    try:
        files = make_files(work / "in")
        app = App(command_of(options.app), work / "home")
        server = Mcp(app)
        started = time.monotonic()
        while time.monotonic() - started < options.seconds or len(rounds) < 3:
            began, out = time.monotonic(), work / f"round{len(rounds)}"
            with ThreadPoolExecutor(AT_ONCE) as pool:
                jobs = [(name, action, pool.submit(result, app, name, action, out)) for name, action in JOBS]
            for name, action, job in jobs:
                try:
                    seen = job.result()
                except subprocess.TimeoutExpired:
                    note(f"{name} → {action}: no end after {CALL_S} s")
                    continue
                except Exception as error:  # noqa: BLE001
                    note(f"{name} → {action}: {error}")
                    continue
                before = first.setdefault((name, action), seen)
                if len(before) != len(seen):
                    note(f"{name} → {action}: {len(before)} files became {len(seen)}")
                for now, old in zip(seen, before, strict=False):
                    if changed := differs(now, old, exact=True):
                        note(f"{name} → {action}: a later round differs, {changed}")
            if trouble := app.broken_off(files["photo.jpg"], out / "stopped", 0.3 + 0.1 * (len(rounds) % 6)):
                note(f"conversion broken off: {trouble}")
            if app.run("--smoke-test").returncode:
                note("the window's code does not load")
            for tool, arguments, good in (("extract", {"paths": [str(files["notes.md"])]}, True), ("list_actions", {}, True),
                                          ("extract", {"paths": ["/nowhere/at-all.pdf"]}, False), ("no_such_tool", {}, False)):
                answer = server.ask("tools/call", {"name": tool, "arguments": arguments})
                failed = "error" in answer or bool(answer.get("result", {}).get("isError"))
                if failed == good:
                    note(f"MCP {tool} {arguments}: {'failed' if failed else 'did not say it failed'}")
            shutil.rmtree(out, ignore_errors=True)
            rounds.append(time.monotonic() - began)
            sizes.append(server.size())
        if trouble := server.close():
            note(trouble)
        if options.reference:
            other = App(command_of(options.reference), work / "home-reference")
            with ThreadPoolExecutor(AT_ONCE) as pool:
                jobs = {key: pool.submit(result, other, *key, work / "reference") for key in first}
            for (name, action), mine in first.items():
                try:
                    theirs = jobs[name, action].result()
                except Exception as error:  # noqa: BLE001
                    print(f"  ? {name} → {action}: the reference fails here: {error}")
                    continue
                changed = [d for now, old in zip(mine, theirs, strict=False) if (d := differs(now, old, exact=False))]
                if len(mine) != len(theirs) or changed:
                    note(f"{name} → {action}: not as in the reference: {changed or 'number of files'}")
    finally:
        shutil.rmtree(work, ignore_errors=True)
    if new := reports() - crashed_before:
        note(f"crash reports: {', '.join(sorted(new))}")
    wrong = verdict(rounds, sizes, problems)
    print(json.dumps({"ok": not wrong, "rounds": len(rounds), "conversions": len(rounds) * len(JOBS),
                      "seconds_a_round": [round(rounds[0], 1), round(rounds[-1], 1)] if rounds else [],
                      "mcp_mb_and_files": [sizes[0], sizes[-1]] if sizes else [], "compared": bool(options.reference), "problems": wrong},
                     ensure_ascii=False))
    print("STABILITY", "FAIL" if wrong else "PASS")
    return 1 if wrong else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
