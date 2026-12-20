"""压缩 · Make smaller: choices, wording, sizes, and the worker on every kind."""

from __future__ import annotations

import io
import shutil
import subprocess
import uuid
import zipfile
from pathlib import Path

import pytest

import doc_fixtures as fx
from wemute.capabilities import (
    COMPRESS,
    SMALLER_PDF,
    compress_choice,
    compress_choices,
    compress_target,
    is_compatible,
    is_compress,
    release_output,
)
from wemute.cli import parse_size
from wemute.domain import JobRecord, MediaKind
from wemute.engine import FfmpegAdapter, finalize_output
from wemute.paths import resolve_engine
from wemute.presentation import choice_label, sentence_words, size_label
from wemute.probe import probe_file

needs_ffmpeg = pytest.mark.skipif(not resolve_engine("ffmpeg"), reason="FFmpeg is not available")


def compress(path: Path, choice: str, out: Path, language: str = "en") -> tuple[Path, str]:
    """Run the real worker as the app does; (final output, result note)."""
    job = JobRecord(str(uuid.uuid4()), probe_file(path, create_preview=False), choice)
    adapter = FfmpegAdapter()
    adapter.language = language
    plan = adapter.plan(job, out)
    result = subprocess.run(plan.command, capture_output=True, text=True, timeout=600)
    assert result.returncode == 0, result.stderr
    lines = dict(line.partition("=")[::2] for line in result.stdout.splitlines() if "=" in line)
    extension = lines.get("wemute_extension", "")
    if extension and extension != plan.final_output.suffix.lower():
        release_output(plan.final_output)
        plan.final_output = plan.final_output.with_suffix(extension)
    finalize_output(plan)
    return plan.final_output, lines.get("wemute_note", "")


def photo(path: Path, size: tuple[int, int] = (1600, 1200)) -> Path:
    """A smooth, photo-like picture (gradients and soft shapes, a little grain)."""
    import numpy as np
    from PIL import Image, ImageDraw, ImageFilter

    width, height = size
    y, x = np.mgrid[0:height, 0:width]
    rng = np.random.default_rng(7)
    base = np.stack(
        [120 + 80 * np.sin(x / 210.0), 110 + 70 * np.cos(y / 170.0), 140 + 60 * np.sin((x + y) / 260.0)], axis=-1
    )
    image = Image.fromarray(np.clip(base + rng.normal(0, 6, base.shape), 0, 255).astype("uint8"))
    draw = ImageDraw.Draw(image)
    for index in range(14):
        cx, cy = rng.integers(0, width), rng.integers(0, height)
        radius = int(rng.integers(40, 220))
        draw.ellipse((cx - radius, cy - radius, cx + radius, cy + radius), fill=tuple(int(v) for v in rng.integers(30, 230, 3)))
    image = image.filter(ImageFilter.GaussianBlur(2))
    image.save(path, quality=97)
    return path


# ── choices and wording ──────────────────────────────────────────────────


def test_compress_choices_and_targets() -> None:
    assert compress_target(COMPRESS) == 0
    assert compress_target("Smaller:2000") == 2_000_000
    assert compress_target(SMALLER_PDF) == 0  # older queues keep working
    assert compress_target("Smaller:0") is None and compress_target("Smaller:x") is None
    assert compress_target("PNG") is None
    assert compress_choice(500) == "Smaller:500" and compress_choice(0) == COMPRESS
    for kind in MediaKind:
        assert is_compatible(kind, "Smaller:2000") is (kind != MediaKind.OTHER)
    assert compress_choices(MediaKind.OTHER) == []
    assert compress_choices(MediaKind.IMAGE)[:2] == [COMPRESS, "Smaller:200"]
    assert is_compress("Smaller:25000") and not is_compress("Smaller PNG")


def test_compress_wording() -> None:
    assert size_label(200) == "200 KB" and size_label(2000) == "2 MB" and size_label(2500) == "2.5 MB"
    assert choice_label("Smaller:2000", "zh") == "2 MB 以内"
    assert choice_label("Smaller:500", "en") == "under 500 KB"
    assert choice_label(COMPRESS, "zh") == "最小，肉眼无损"
    assert sentence_words(MediaKind.VIDEO, "Smaller:2000", "zh") == ("把", "压缩到")
    assert sentence_words(MediaKind.PDF, "Smaller:2000", "en") == ("Compress", "to")


def test_parse_size() -> None:
    assert parse_size("2MB") == 2000
    assert parse_size("500 kb") == 500
    assert parse_size("1.5M") == 1500
    assert parse_size("smallest") == 0
    assert parse_size("2000") == 2000
    assert parse_size("two") is None and parse_size("0KB") is None


def test_compress_menu_section_and_custom_size(tmp_path: Path) -> None:
    from PySide6.QtCore import QCoreApplication

    from wemute.components import ComponentManager
    from wemute.components_qt import ComponentController
    from wemute.controller import JobController
    from wemute.persistence import QueueStore
    from wemute.queue_model import QueueModel

    QCoreApplication.instance() or QCoreApplication([])
    job = JobRecord(str(uuid.uuid4()), probe_file(fx.make_docx(tmp_path / "a.docx"), create_preview=False), "PDF")
    model = QueueModel([job])
    model.set_language("zh")
    components = ComponentController(ComponentManager(tmp_path / "components", []))
    controller = JobController(model, QueueStore(tmp_path / "queue.json"), components=components)
    try:
        (group,) = controller.groups
        entries = group["entries"]
        auto = next(entry for entry in entries if entry.get("key") == COMPRESS and "label" in entry)
        assert auto["label"] == "肉眼无损，尽量小" and auto["icon"] == "shrink"
        sizes = next(entry for entry in entries if entry.get("grid") and entry["grid"][0]["key"] == "Smaller:200")
        assert [chip["label"] for chip in sizes["grid"]][-2:] == ["25 MB", "自定义…"]
        controller.setGroupCompressSize("document", 1500)
        (group,) = controller.groups
        assert group["targetLabel"] == "1.5 MB 以内" and group["compressKb"] == 1500
        assert (group["lead"], group["verb"]) == ("把", "压缩到")
        sizes = next(entry for entry in group["entries"] if entry.get("grid") and entry["grid"][0]["key"] == "Smaller:200")
        assert any(chip["key"] == "Smaller:1500" and chip["checked"] for chip in sizes["grid"])
    finally:
        controller.shutdown()


# ── the worker ───────────────────────────────────────────────────────────


def test_photo_fits_the_target_in_its_own_format(tmp_path: Path) -> None:
    from PIL import Image

    source = photo(tmp_path / "beach.jpg")
    output, _note = compress(source, "Smaller:100", tmp_path / "out")
    assert output.name == "beach compressed.jpg"
    assert output.stat().st_size <= 100_000
    with Image.open(output) as image:
        assert image.format == "JPEG"


def test_file_already_under_target_is_kept(tmp_path: Path) -> None:
    source = fx.make_jpeg(tmp_path / "small.jpg")
    output, note = compress(source, "Smaller:2000", tmp_path / "out")
    assert output.read_bytes() == source.read_bytes()
    assert "Already under 2 MB" in note


def test_auto_prefers_lossless_unless_lossy_saves_a_third() -> None:
    from wemute.engines.compress.result import lossy_worth_it

    assert not lossy_worth_it(80, 100, 500)  # lossless is close enough: keep every pixel
    assert lossy_worth_it(60, 100, 500)
    assert lossy_worth_it(90, None, 100) and not lossy_worth_it(97, None, 100)


def test_screenshot_auto_looks_the_same_and_says_so_honestly(tmp_path: Path) -> None:
    import numpy as np
    from PIL import Image, ImageDraw

    from wemute.engines.compress.quality import INVISIBLE, Reference

    image = Image.new("RGB", (1200, 800), "white")
    draw = ImageDraw.Draw(image)
    for row in range(40):
        draw.text((20, 20 + row * 18), f"Line {row}: the quick brown fox jumps over the lazy dog", fill=(20, 30, 60))
    source = tmp_path / "shot.png"
    image.save(source, compress_level=1)
    output, note = compress(source, COMPRESS, tmp_path / "out")
    assert output.suffix == ".png" and output.stat().st_size < source.stat().st_size / 5
    with Image.open(output) as made:
        rgb = made.convert("RGB")
        identical = np.array_equal(np.asarray(rgb), np.asarray(image))
        assert identical or Reference(image).score(rgb) >= INVISIBLE
    # "Lossless" is only ever said of an identical copy.
    assert note.startswith("Lossless") == identical


def test_unreachable_target_says_so(tmp_path: Path) -> None:
    source = photo(tmp_path / "big.jpg", (2400, 1600))
    output, note = compress(source, "Smaller:1", tmp_path / "out")
    assert output.stat().st_size < source.stat().st_size
    assert note.startswith("Couldn't reach 1 KB")


@needs_ffmpeg
def test_wav_becomes_flac_then_aac(tmp_path: Path) -> None:
    ffmpeg = str(resolve_engine("ffmpeg"))
    source = tmp_path / "voice.wav"
    subprocess.run(
        [ffmpeg, "-v", "error", "-f", "lavfi", "-i", "sine=frequency=440:duration=8", "-ac", "2", str(source)],
        check=True,
    )
    lossless, note = compress(source, COMPRESS, tmp_path / "out")
    assert lossless.name == "voice compressed.flac" and "FLAC" in note
    small, _note = compress(source, "Smaller:60", tmp_path / "out")
    assert small.suffix in {".m4a", ".flac"} and small.stat().st_size <= 60_000


@needs_ffmpeg
def test_video_lands_under_target(tmp_path: Path) -> None:
    ffmpeg = str(resolve_engine("ffmpeg"))
    source = tmp_path / "clip.mov"
    subprocess.run(
        [ffmpeg, "-v", "error", "-f", "lavfi", "-i", "testsrc2=size=1280x720:rate=30:duration=6",
         "-f", "lavfi", "-i", "sine=duration=6", "-c:v", "mjpeg", "-q:v", "3", "-c:a", "pcm_s16le", "-shortest", str(source)],
        check=True,
    )
    output, note = compress(source, "Smaller:500", tmp_path / "out")
    # MJPEG in a .mov plays in few places: the copy is H.264 MP4.
    assert output.suffix == ".mp4" and "opens on any device" in note
    assert 0 < output.stat().st_size <= 500_000
    assert plays_anywhere(output)


def test_pptx_pictures_shrink_and_package_still_opens(tmp_path: Path) -> None:
    from pptx import Presentation
    from pptx.util import Inches

    picture = photo(tmp_path / "picture.jpg", (3000, 2000))
    deck = Presentation()
    for _ in range(2):
        slide = deck.slides.add_slide(deck.slide_layouts[6])
        slide.shapes.add_picture(str(picture), Inches(0), Inches(0), width=Inches(10))
    source = tmp_path / "deck.pptx"
    deck.save(source)
    output, _note = compress(source, "Smaller:300", tmp_path / "out")
    assert output.suffix == ".pptx" and output.stat().st_size <= 300_000
    assert len(Presentation(str(output)).slides) == 2
    with zipfile.ZipFile(output) as archive:
        assert archive.testzip() is None


def test_other_files_are_zipped_losslessly(tmp_path: Path) -> None:
    source = tmp_path / "log.txt"
    source.write_text("2026-12-20 INFO request served in 12 ms\n" * 20000)
    output, note = compress(source, COMPRESS, tmp_path / "out")
    # ZIP, never 7Z: it opens on every device without an extra app.
    assert output.suffix == ".zip" and output.stat().st_size < source.stat().st_size / 10
    assert "lossless" in note
    with zipfile.ZipFile(output) as archive:
        assert archive.read("log.txt") == source.read_bytes()


# ── whatever comes out opens on any device ───────────────────────────────


def plays_anywhere(path: Path) -> bool:
    from wemute.engines.compress.media import plays_anywhere as media

    return media(path)


def make_video(path: Path, *arguments: str) -> Path:
    ffmpeg = str(resolve_engine("ffmpeg"))
    subprocess.run(
        [ffmpeg, "-v", "error", "-f", "lavfi", "-i", "testsrc2=size=1280x720:rate=30:duration=4",
         "-f", "lavfi", "-i", "sine=duration=4", "-shortest", *arguments, str(path)],
        check=True,
    )
    return path


def stream(path: Path, field: str, kind: str = "v") -> str:
    ffprobe = str(resolve_engine("ffprobe"))
    result = subprocess.run(
        [ffprobe, "-v", "error", "-select_streams", f"{kind}:0", "-show_entries", f"stream={field}",
         "-of", "csv=p=0", str(path)],
        capture_output=True, text=True, check=True,
    )
    return result.stdout.strip()


@needs_ffmpeg
def test_video_some_devices_cannot_play_becomes_h264_even_under_target(tmp_path: Path) -> None:
    source = make_video(tmp_path / "clip.webm", "-c:v", "libvpx-vp9", "-b:v", "300k", "-c:a", "libopus")
    assert not plays_anywhere(source)
    output, note = compress(source, "Smaller:25000", tmp_path / "out")
    assert output.suffix == ".mp4" and plays_anywhere(output)
    assert stream(output, "codec_name") == "h264" and stream(output, "codec_name", "a") == "aac"
    assert output.stat().st_size <= 25_000_000 and "H.264" in note


@needs_ffmpeg
def test_h264_mp4_under_target_is_kept(tmp_path: Path) -> None:
    source = make_video(tmp_path / "clip.mp4", "-c:v", "h264_videotoolbox", "-b:v", "400k", "-c:a", "aac")
    if not plays_anywhere(source):
        pytest.skip("no H.264 encoder to make the fixture")
    output, note = compress(source, "Smaller:25000", tmp_path / "out")
    assert output.read_bytes() == source.read_bytes() and note.startswith("Already under")


@needs_ffmpeg
@pytest.mark.skipif(shutil.which("sw_vers") is None, reason="VideoToolbox tone mapping is macOS only")
def test_hdr_video_comes_out_in_standard_range(tmp_path: Path) -> None:
    from wemute.engines.compress.media import _can_tone_map

    if not _can_tone_map():
        pytest.skip("this Mac cannot tone map")
    source = make_video(
        tmp_path / "hdr.mov", "-vf", "setparams=color_primaries=bt2020:color_trc=arib-std-b67:colorspace=bt2020nc",
        "-c:v", "hevc_videotoolbox", "-profile:v", "main10", "-pix_fmt", "p010le", "-c:a", "aac",
    )
    assert stream(source, "color_transfer") == "arib-std-b67"
    output, _note = compress(source, COMPRESS, tmp_path / "out")
    assert output.suffix == ".mp4" and plays_anywhere(output)
    assert stream(output, "pix_fmt") == "yuv420p" and stream(output, "color_transfer") == "bt709"


@needs_ffmpeg
@pytest.mark.skipif(shutil.which("sw_vers") is None, reason="VideoToolbox tone mapping is macOS only")
def test_hdr_converted_to_h264_is_tone_mapped(tmp_path: Path) -> None:
    from wemute.engines.compress.media import _can_tone_map

    if not _can_tone_map():
        pytest.skip("this Mac cannot tone map")
    source = make_video(
        tmp_path / "hdr.mov", "-vf", "setparams=color_primaries=bt2020:color_trc=arib-std-b67:colorspace=bt2020nc",
        "-c:v", "hevc_videotoolbox", "-profile:v", "main10", "-pix_fmt", "p010le", "-c:a", "aac",
    )
    job = JobRecord(str(uuid.uuid4()), probe_file(source, create_preview=False), "MP4 (H.264)")
    assert job.source.hdr
    plan = FfmpegAdapter().plan(job, tmp_path / "out")
    subprocess.run(plan.command, capture_output=True, check=True, timeout=600)
    finalize_output(plan)
    assert stream(plan.final_output, "codec_name") == "h264"
    assert stream(plan.final_output, "pix_fmt") == "yuv420p" and stream(plan.final_output, "color_transfer") == "bt709"


@needs_ffmpeg
def test_opus_becomes_aac(tmp_path: Path) -> None:
    ffmpeg = str(resolve_engine("ffmpeg"))
    source = tmp_path / "note.opus"
    subprocess.run([ffmpeg, "-v", "error", "-f", "lavfi", "-i", "sine=duration=20", "-c:a", "libopus",
                    "-b:a", "64k", str(source)], check=True)
    output, note = compress(source, COMPRESS, tmp_path / "out")
    assert output.suffix == ".m4a" and stream(output, "codec_name", "a") == "aac"
    assert output.stat().st_size < source.stat().st_size and "M4A" in note


@needs_ffmpeg
@pytest.mark.parametrize(("rate", "channels", "target"), [(8000, 1, 20), (11025, 1, 30), (96000, 2, 60), (48000, 1, 90)])
def test_sound_fits_at_awkward_sample_rates(tmp_path: Path, rate: int, channels: int, target: int) -> None:
    """Phone voice notes (8 kHz), studio takes (96 kHz), mono at HE-AAC's limit."""
    ffmpeg = str(resolve_engine("ffmpeg"))
    source = tmp_path / f"take-{rate}.wav"
    subprocess.run([ffmpeg, "-v", "error", "-f", "lavfi", "-i", f"sine=duration=12:sample_rate={rate}",
                    "-ac", str(channels), str(source)], check=True)
    output, _note = compress(source, f"Smaller:{target}", tmp_path / "out")
    assert output.suffix in {".m4a", ".flac"} and 0 < output.stat().st_size <= target * 1000


@pytest.mark.skipif(shutil.which("sips") is None, reason="HEIC needs macOS")
def test_heic_becomes_jpeg_with_its_metadata(tmp_path: Path) -> None:
    from PIL import Image

    picture = photo(tmp_path / "picture.jpg", (2400, 1800))
    with Image.open(picture) as image:
        exif = image.getexif()
        exif[274] = 6
        exif[306] = "2026:12:20 10:00:00"
        image.save(tmp_path / "tagged.jpg", quality=97, exif=exif)
    source = tmp_path / "IMG_0001.HEIC"
    subprocess.run(["sips", "-s", "format", "heic", str(tmp_path / "tagged.jpg"), "--out", str(source)],
                   check=True, capture_output=True)
    for choice in (COMPRESS, "Smaller:150", "Smaller:50000"):
        output, note = compress(source, choice, tmp_path / "out")
        assert output.suffix == ".jpg" and "JPEG" in note
        with Image.open(output) as made:
            assert made.format == "JPEG"
            assert made.getexif().get(274) == 6 and made.getexif().get(306) == "2026:12:20 10:00:00"
        if choice == "Smaller:150":
            assert output.stat().st_size <= 150_000
        else:
            # Already small enough: as small as it looks, never bigger than the HEIC.
            assert output.stat().st_size < source.stat().st_size


def test_tiff_becomes_png_losslessly_or_jpeg(tmp_path: Path) -> None:
    import numpy as np
    from PIL import Image

    flat = tmp_path / "chart.tif"
    canvas = Image.new("RGB", (1200, 800), "white")
    from PIL import ImageDraw

    ImageDraw.Draw(canvas).rectangle((100, 100, 700, 500), fill=(30, 90, 200))
    canvas.save(flat, compression=None)
    output, _note = compress(flat, COMPRESS, tmp_path / "out")
    assert output.suffix == ".png"
    with Image.open(output) as made:
        assert np.array_equal(np.asarray(made.convert("RGB")), np.asarray(canvas))

    scan = tmp_path / "scan.tiff"
    with Image.open(photo(tmp_path / "scan.jpg", (2400, 1800))) as image:
        image.save(scan, compression=None)
    output, note = compress(scan, "Smaller:400", tmp_path / "out")
    assert output.suffix == ".jpg" and output.stat().st_size <= 400_000 and "any device" in note


def test_chinese_names_and_notes(tmp_path: Path) -> None:
    source = photo(tmp_path / "海边.jpg")
    output, note = compress(source, "Smaller:80", tmp_path / "out", language="zh")
    assert output.name == "海边 压缩.jpg" and output.stat().st_size <= 80_000
    assert not note or not note.isascii()


def test_png_palette_target_has_no_banding_surprises(tmp_path: Path) -> None:
    """A flat-colour graphic fits a small target losslessly (exact palette)."""
    from PIL import Image, ImageDraw

    image = Image.new("RGB", (1600, 1000), "#F4F6FB")
    draw = ImageDraw.Draw(image)
    for index in range(12):
        draw.rectangle((40 + index * 120, 100, 140 + index * 120, 900), fill=("#2F6BFF", "#18A0A0", "#F2B84B")[index % 3])
    source = tmp_path / "chart.png"
    buffer = io.BytesIO()
    image.save(buffer, "PNG", compress_level=0)
    source.write_bytes(buffer.getvalue())
    output, _note = compress(source, "Smaller:50", tmp_path / "out")
    assert output.stat().st_size <= 50_000
    with Image.open(output) as made:
        assert made.size == image.size
        assert made.convert("RGB").getcolors(16) is not None


def test_cleanup_leaves_no_scratch(tmp_path: Path) -> None:
    from wemute.engines.common import scratch_dir

    probe = scratch_dir("compress-")
    root = probe.parent
    shutil.rmtree(probe, ignore_errors=True)
    before = {path.name for path in root.glob("compress-*")}
    compress(photo(tmp_path / "a.jpg"), "Smaller:60", tmp_path / "out")
    assert {path.name for path in root.glob("compress-*")} == before
