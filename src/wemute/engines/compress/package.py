"""Word, PowerPoint, Excel, OpenDocument and EPUB files are ZIP packages.

Their text and layout stay exactly as they are; only the pictures inside are
made smaller, each in its own format (a PNG stays a PNG, so every reference
inside the document still points at a valid picture), and the package is
re-zipped at the highest deflate level. Pictures are shown at the size the
document sets, not their pixel size, so a smaller copy keeps its place.
"""

from __future__ import annotations

import zipfile
from collections.abc import Callable
from pathlib import Path

from wemute.engines.compress.image import compress_picture_bytes
from wemute.engines.compress.result import Result, lossy_worth_it

PACKAGE_SUFFIXES = frozenset(
    {".docx", ".docm", ".dotx", ".pptx", ".pptm", ".ppsx", ".potx", ".xlsx", ".xlsm",
     ".odt", ".odp", ".ods", ".odg", ".epub"}
)
PICTURES = frozenset({".jpg", ".jpeg", ".png", ".gif", ".tif", ".tiff", ".webp"})
# Longest picture edge, then JPEG quality, in order of preference.
EDGES = (None, 2560, 1920, 1600, 1280, 1024, 800, 640)
QUALITIES = (85, 75, 65, 55, 45)
GOOD_QUALITY = 55


def _rewrite(source: Path, output: Path, recipe: Callable[[str, bytes], bytes | None],
             progress: Callable[[float], None]) -> int:
    with zipfile.ZipFile(source) as original:
        entries = original.infolist()
        with zipfile.ZipFile(output, "w", allowZip64=True) as packed:
            for index, info in enumerate(entries):
                progress(index / max(1, len(entries)))
                data = original.read(info)
                suffix = Path(info.filename).suffix.lower()
                if suffix in PICTURES and not info.is_dir():
                    smaller = recipe(suffix, data)
                    if smaller is not None and len(smaller) < len(data):
                        data = smaller
                clone = zipfile.ZipInfo(info.filename, info.date_time)
                clone.external_attr = info.external_attr
                if info.filename == "mimetype":
                    # OpenDocument and EPUB readers need it first and uncompressed.
                    clone.compress_type = zipfile.ZIP_STORED
                    packed.writestr(clone, data)
                else:
                    clone.compress_type = zipfile.ZIP_DEFLATED
                    packed.writestr(clone, data, compresslevel=9)
    return output.stat().st_size


def _picture_sizes(source: Path) -> tuple[int, list[tuple[str, bytes]]]:
    pictures = []
    with zipfile.ZipFile(source) as archive:
        for info in archive.infolist():
            if Path(info.filename).suffix.lower() in PICTURES and not info.is_dir():
                pictures.append((info.filename, archive.read(info)))
    return sum(len(data) for _name, data in pictures), pictures


def compress_package(
    source: Path, target: int, work: Path, progress: Callable[[float], None] = lambda _v: None
) -> Result:
    original = source.stat().st_size
    try:
        zipfile.ZipFile(source).close()
    except zipfile.BadZipFile:
        from wemute.engines.compress.generic import compress_generic

        return compress_generic(source, target, work, progress)

    suffix = source.suffix.lower()
    lossless = work / f"lossless{suffix}"
    _rewrite(source, lossless, lambda ext, data: compress_picture_bytes(data, ext, work), lambda v: progress(0.2 * v))
    lossless_size = lossless.stat().st_size
    best = lossless if lossless_size < original else None

    if target <= 0:
        looks_same = work / f"looks-same{suffix}"
        size = _rewrite(
            source, looks_same,
            lambda ext, data: compress_picture_bytes(data, ext, work, mode="invisible"),
            lambda v: progress(0.2 + 0.75 * v),
        )
        if lossy_worth_it(size, lossless_size if lossless_size < original else None, original):
            return Result(looks_same, suffix, lossless=False)
        return Result(best, suffix, lossless=True)

    if lossless_size <= target:
        return Result(lossless, suffix, lossless=True)
    total, pictures = _picture_sizes(lossless)
    if not pictures:
        return Result(best, suffix, lossless=True, missed=True)

    recipes = [(edge, quality) for edge in EDGES for quality in QUALITIES if quality >= GOOD_QUALITY]
    recipes += [(edge, quality) for edge in EDGES[-2:] for quality in QUALITIES if quality < GOOD_QUALITY]
    base = lossless_size - total
    sample = sorted(pictures, key=lambda item: -len(item[1]))[:6]
    sample_total = sum(len(data) for _name, data in sample) or 1
    predicted = []
    for edge, quality in recipes:
        new = 0
        for name, data in sample:
            smaller = compress_picture_bytes(data, Path(name).suffix, work, mode="recipe", max_edge=edge, quality=quality)
            new += len(smaller) if smaller else len(data)
        predicted.append(base + total * new / sample_total)
    progress(0.4)

    smallest: tuple[int, Path] | None = None
    tried = 0
    for index, (edge, quality) in enumerate(recipes):
        if predicted[index] > target * 0.97 and index < len(recipes) - 1:
            continue
        tried += 1
        candidate = work / f"try-{edge}-{quality}{suffix}"
        size = _rewrite(
            lossless, candidate,
            lambda ext, data, e=edge, q=quality: compress_picture_bytes(data, ext, work, mode="recipe", max_edge=e, quality=q),
            lambda v, t=tried: progress(min(0.95, 0.4 + 0.12 * (t - 1) + 0.12 * v)),
        )
        if smallest is None or size < smallest[0]:
            smallest = (size, candidate)
        if size <= target:
            return Result(candidate, suffix, lossless=False)
        if tried >= 4:
            break
        correction = size / max(1, predicted[index])
        predicted = [value * correction for value in predicted]
    if smallest and smallest[0] < min(original, lossless_size):
        return Result(smallest[1], suffix, lossless=False, missed=True)
    return Result(best, suffix, lossless=True, missed=True)
