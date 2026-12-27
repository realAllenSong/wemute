"""压缩 · Make smaller: any file, and whatever comes out opens on any device.

Two ways to ask:
- no target ("as small as it looks"): lossless first, then the smallest copy
  that still looks or sounds the same; the original is kept when neither saves
  real space;
- a target in bytes: the best-looking copy that fits, lossless whenever that
  fits. A file already under the target is kept exactly as it is. When the
  target cannot be met with a usable result, the smallest usable one is made
  and the result line says so.

Formats: what every phone, computer and browser opens. A file already in such
a format keeps it (JPEG, PNG, WebP, GIF, MP3, AAC, FLAC, WAV, H.264 MP4, PDF,
Office, ZIP); anything else is written in the nearest one (HEIC, AVIF and TIFF
become JPEG or PNG, HEVC/AV1/VP9 and HDR video become H.264 MP4 in standard
range, Opus and other sound becomes AAC). Such a copy is made even when the
original is already small enough, since that is the point of sending it.

Every compressor returns a :class:`Result`; :func:`run` writes it to the
worker's output path and reports the extension (when it changed) and a note.
"""

from __future__ import annotations

import shutil
from pathlib import Path

from wemute.domain import MediaKind
from wemute.engines.common import Reporter, remove_tree, scratch_dir
from wemute.engines.compress.result import Result

def compressor(kind: MediaKind, suffix: str):  # noqa: ANN201 - a callable
    suffix = suffix.lower()
    if kind == MediaKind.IMAGE:
        from wemute.engines.compress.image import image_format

        if image_format(suffix):
            return _image
    if kind == MediaKind.VIDEO:
        from wemute.engines.compress.media import compress_video

        return compress_video
    if kind == MediaKind.AUDIO:
        from wemute.engines.compress.media import compress_audio

        return compress_audio
    if kind == MediaKind.PDF:
        from wemute.engines.compress.pdf import compress_pdf

        return compress_pdf
    from wemute.engines.compress.package import PACKAGE_SUFFIXES, compress_package

    if suffix in PACKAGE_SUFFIXES:
        return compress_package
    from wemute.engines.compress.generic import compress_generic

    return compress_generic


def plays_anywhere(kind: MediaKind, source: Path) -> bool:
    """Whether ``source`` already opens on every device (so it may be kept as is)."""
    try:
        if kind == MediaKind.IMAGE:
            from wemute.engines.compress.image import plays_anywhere as picture

            return picture(source.suffix)
        if kind in {MediaKind.VIDEO, MediaKind.AUDIO}:
            from wemute.engines.compress.media import plays_anywhere as media

            return media(source)
    except Exception:  # noqa: BLE001 - when unsure, behave as before: keep it
        return True
    return True


def _image(source: Path, target: int, work: Path, progress) -> Result:  # noqa: ANN001
    from PIL import UnidentifiedImageError

    from wemute.engines.compress.image import compress_image

    try:
        outcome = compress_image(source, target, work, progress)
    except (UnidentifiedImageError, OSError, ValueError):
        # RAW and other pictures Pillow cannot open are packed losslessly.
        from wemute.engines.compress.generic import compress_generic

        return compress_generic(source, target, work, progress)
    if outcome.kept:
        return Result(None, source.suffix, lossless=True, missed=outcome.missed)
    output = work / f"picture{outcome.extension}"
    output.write_bytes(outcome.data)
    label = outcome.extension[1:].upper().replace("JPG", "JPEG")
    scaled = ""
    if not outcome.lossless and target > 0:
        made, original = _dimensions(output), _dimensions(source)
        if made and original and made != original:
            scaled = f"{made[0]}×{made[1]}"
    if outcome.converted:
        note = "compress_universal_scaled" if scaled else "compress_universal"
        values: dict[str, object] = {"format": label, "size": scaled}
    elif outcome.extension != source.suffix.lower():
        note, values = "compress_as", {"format": label}
    elif scaled:
        note, values = "compress_scaled", {"size": scaled}
    else:
        note, values = "", {}
    return Result(output, outcome.extension, outcome.lossless, outcome.missed, note, values,
                  converted=outcome.converted)


def _dimensions(path: Path) -> tuple[int, int] | None:
    """Pixel size; HEIC through the system's own reader."""
    if path.suffix.lower() in {".heic", ".heif"}:
        from wemute.native_images import heic_dimensions

        try:
            return heic_dimensions(path)
        except Exception:  # noqa: BLE001 - only the note depends on it
            return None
    from PIL import Image

    try:
        with Image.open(path) as image:
            return image.size
    except Exception:  # noqa: BLE001
        return None


def run(request: dict, reporter: Reporter) -> None:
    from wemute.presentation import format_bytes, size_label

    source = Path(request["sources"][0])
    output = Path(request["output"])
    kind = MediaKind(request["source_kind"])
    target = int(request.get("target_bytes") or 0)
    original = source.stat().st_size
    reporter.stage("stage_compressing")
    target_label = size_label(target // 1000) if target else ""

    if target and original <= target and plays_anywhere(kind, source):
        note, values = "compress_under", {"target": target_label}
        _write(source, output, reporter)
        reporter.note(note, **values)
        return

    work = scratch_dir("compress-")
    try:
        result = compressor(kind, source.suffix)(source, target, work, reporter.progress)
        made = result.path
        if made is not None and not result.converted and made.stat().st_size >= original:
            made = None
        if made is None:
            _write(source, output, reporter)
            if target and original > target:
                reporter.note("compress_missed", target=target_label, size=format_bytes(original))
            else:
                reporter.note("compress_kept")
            return
        _write(made, output, reporter)
        size = made.stat().st_size
        if result.extension.lower() != output.suffix.lower():
            reporter.extension(result.extension.lower())
        if result.missed or (target and size > target):
            reporter.note("compress_missed", target=target_label, size=format_bytes(size))
        elif result.note:
            reporter.note(result.note, **{key: str(value) for key, value in result.values.items()})
        elif result.lossless:
            reporter.note("compress_lossless")
    finally:
        remove_tree(work)


def _write(path: Path, output: Path, reporter: Reporter) -> None:
    output.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(path, output)
    reporter.progress(1.0)
