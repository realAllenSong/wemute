"""Install LibreOffice and Calibre the way a new user does, then convert with them."""
import platform, subprocess, sys, time
from pathlib import Path
sys.path.insert(0, "tests")
import doc_fixtures as fx
from docx import Document
print("TRY system", platform.mac_ver()[0], flush=True)
work = Path("try").absolute(); work.mkdir(exist_ok=True); out = work / "out"
d = Document(); d.add_heading("Quarterly report 2026"); d.add_paragraph("Revenue grew. 收入增长了。"); d.save(work / "report.docx")
fx.make_epub(work / "book.epub")
def convert(action, src):
    t = time.time(); p = subprocess.run([sys.executable, "-m", "wemute", "--cli", "convert", "--action", action, "--out", str(out), "--timeout", "900", str(src)], capture_output=True, text=True)
    print("TRY", action, p.returncode, f"{time.time() - t:.0f}s", p.stdout.strip().splitlines()[-2:][0][:300] if p.stdout else p.stderr[-300:], flush=True)
    return p.returncode
bad = {"docx": 0, "epub": 1}[sys.argv[1]] and convert("format:ebook:AZW3", work / "book.epub") or (sys.argv[1] == "docx" and convert("to_pdf", work / "report.docx"))
for f in sorted(out.glob("*")): print("TRY made", f.name, f.stat().st_size)
if sys.argv[1] == "docx" and not bad:
    import pymupdf; text = pymupdf.open(next(out.glob("*.pdf")))[0].get_text(); print("TRY text", repr(text)); bad = "收入增长了" not in text
sys.exit(1 if bad else 0)
