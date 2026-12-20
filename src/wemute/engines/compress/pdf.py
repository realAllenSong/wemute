"""Make a PDF smaller without touching its text, fonts or drawings.

1. Lossless: streams recompressed, objects packed, unused resources dropped.
2. Pictures only: each is downsampled to a resolution cap measured against the
   largest page (an image can never be shown larger than the page, so the cap
   is a floor on its real DPI) and rewritten as JPEG — or kept losslessly when
   that is smaller, as it is for diagrams and screenshots.

Without a target the cap is 300 DPI (print quality) and the JPEG quality the
lowest that still looks the same on a sample of the largest pictures. With a
target, resolution and quality step down together until the file fits,
preferring resolution: a sharp 150 DPI page reads better than a blocky 300.
"""

from __future__ import annotations

import io
import zlib
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from wemute.engines.compress.result import Result, lossy_worth_it

AUTO_DPI = 300
DPIS = (300, 220, 150, 120, 96, 72, 50)
QUALITIES = (85, 75, 65, 55, 45, 35)
GOOD_QUALITY = 55
SAMPLE = 6


@dataclass
class _Picture:
    objgen: tuple[int, int]
    raw_size: int
    pixels: int


def _eligible(stream) -> bool:  # noqa: ANN001 - pikepdf.Stream
    from pikepdf import Name

    try:
        if stream.get("/Subtype") != Name.Image or stream.get("/ImageMask"):
            return False
        if int(stream.get("/BitsPerComponent", 8)) != 8:
            return False
        if "/SMask" in stream and stream.get("/Filter") != Name.DCTDecode:
            return False
        if int(stream.get("/Width", 0)) * int(stream.get("/Height", 0)) < 64 * 64:
            return False
        colorspace = stream.get("/ColorSpace")
        if colorspace in (Name.DeviceRGB, Name.DeviceGray):
            return True
        if isinstance(colorspace, list) or hasattr(colorspace, "__len__"):
            try:
                if colorspace[0] == Name.ICCBased and int(colorspace[1].get("/N", 0)) in (1, 3):
                    return True
            except Exception:  # noqa: BLE001
                return False
        return False
    except Exception:  # noqa: BLE001 - odd dictionaries are left alone
        return False


def _page_long_edge_inches(pdf) -> float:  # noqa: ANN001
    longest = 0.0
    for page in pdf.pages:
        try:
            box = [float(value) for value in page.mediabox]
            width, height = abs(box[2] - box[0]), abs(box[3] - box[1])
            longest = max(longest, width, height)
        except Exception:  # noqa: BLE001
            continue
    return (longest or 842.0) / 72.0


def _pictures(pdf) -> list[_Picture]:  # noqa: ANN001
    import pikepdf

    found = []
    for obj in pdf.objects:
        if isinstance(obj, pikepdf.Stream) and _eligible(obj):
            try:
                raw = len(obj.read_raw_bytes())
            except Exception:  # noqa: BLE001
                continue
            found.append(_Picture(obj.objgen, raw, int(obj.Width) * int(obj.Height)))
    return found


def _decode(stream):  # noqa: ANN001, ANN202
    from pikepdf import PdfImage

    image = PdfImage(stream).as_pil_image()
    if image.mode not in {"RGB", "L"}:
        return None
    return image


def _greyish(image) -> bool:  # noqa: ANN001
    """An RGB picture whose colour is only scanner tint (a scanned page in RGB)."""
    import numpy as np

    small = np.asarray(image.reduce(max(1, max(image.size) // 400)), dtype=np.int16)
    spread = np.abs(small[..., 0] - small[..., 1]) + np.abs(small[..., 1] - small[..., 2])
    return float(np.percentile(spread, 99.5)) <= 12


def _encode(image, max_edge: int, quality: int | None):  # noqa: ANN001, ANN202
    """(bytes, filter, size, mode) for the smaller of JPEG and lossless Flate.

    Flate is only tried on pictures with few colours (charts, logos, line
    art): on photos and scans it never wins and costs seconds per page."""
    from PIL import Image

    if quality is not None and image.mode == "RGB" and _greyish(image):
        image = image.convert("L")
    if max(image.size) > max_edge:
        factor = max_edge / max(image.size)
        image = image.resize(
            (max(1, round(image.width * factor)), max(1, round(image.height * factor))),
            Image.Resampling.LANCZOS,
        )
    options = []
    if quality is None or image.getcolors(4096) is not None:
        options.append(("/FlateDecode", zlib.compress(image.tobytes(), 9)))
    if quality is not None:
        buffer = io.BytesIO()
        image.save(buffer, "JPEG", quality=quality, optimize=True, progressive=False, subsampling=0 if quality >= 90 else 2)
        options.append(("/DCTDecode", buffer.getvalue()))
    name, data = min(options, key=lambda item: len(item[1]))
    return data, name, image.size, image.mode


def _apply(source: Path, output: Path, max_edge_for: Callable[[object], int], quality: int | None,
           progress: Callable[[float], None]) -> int:
    """Rewrite every eligible picture with one recipe; the new file's size."""
    import pikepdf
    from pikepdf import Name

    with pikepdf.open(source) as pdf:
        max_edge = max_edge_for(pdf)
        pictures = _pictures(pdf)
        for index, picture in enumerate(pictures):
            progress(index / max(1, len(pictures)))
            stream = pdf.get_object(picture.objgen)
            try:
                image = _decode(stream)
                if image is None:
                    continue
                data, filter_name, size, mode = _encode(image, max_edge, quality)
                if len(data) >= picture.raw_size:
                    continue
                stream.write(data, filter=Name(filter_name))
                stream.Width, stream.Height = size
                stream.BitsPerComponent = 8
                if mode != image.mode or stream.get("/ColorSpace") not in (Name.DeviceRGB, Name.DeviceGray) and not (
                    hasattr(stream.get("/ColorSpace"), "__len__")
                ):
                    stream.ColorSpace = Name.DeviceRGB if mode == "RGB" else Name.DeviceGray
                for key in ("/DecodeParms", "/Decode"):
                    if key in stream:
                        del stream[key]
            except Exception:  # noqa: BLE001 - a picture we cannot rewrite stays as it is
                continue
        _save(pdf, output)
    return output.stat().st_size


def _save(pdf, output: Path) -> None:  # noqa: ANN001
    import pikepdf

    pdf.remove_unreferenced_resources()
    pdf.save(
        output,
        compress_streams=True,
        recompress_flate=True,
        object_stream_mode=pikepdf.ObjectStreamMode.generate,
    )


def _invisible_quality(pdf, pictures: list[_Picture]) -> int:  # noqa: ANN001
    """The lowest JPEG quality that looks the same on the largest pictures."""
    from PIL import Image

    from wemute.engines.compress.quality import INVISIBLE, Reference

    needed = 0
    for picture in sorted(pictures, key=lambda item: -item.pixels)[:SAMPLE]:
        image = _decode(pdf.get_object(picture.objgen))
        if image is None:
            continue
        reference = Reference(image)
        found = 95
        ladder = list(range(95, 39, -5))
        low, high = 0, len(ladder) - 1
        while low <= high:
            middle = (low + high) // 2
            buffer = io.BytesIO()
            image.save(buffer, "JPEG", quality=ladder[middle], optimize=True, subsampling=0 if ladder[middle] >= 90 else 2)
            if reference.score(Image.open(io.BytesIO(buffer.getvalue()))) >= INVISIBLE:
                found = ladder[middle]
                low = middle + 1
            else:
                high = middle - 1
        needed = max(needed, found)
    return needed or 90


def compress_pdf(
    source: Path, target: int, work: Path, progress: Callable[[float], None] = lambda _v: None
) -> Result:
    import pikepdf

    original = source.stat().st_size
    lossless = work / "lossless.pdf"
    with pikepdf.open(source) as pdf:
        long_edge = _page_long_edge_inches(pdf)
        pictures = _pictures(pdf)
        _save(pdf, lossless)
        auto_quality = _invisible_quality(pdf, pictures) if pictures and target <= 0 else 0
    progress(0.15)
    lossless_size = lossless.stat().st_size
    best = lossless if lossless_size < original else None

    if target <= 0:
        if pictures:
            looks_same = work / "looks-same.pdf"
            size = _apply(lossless, looks_same, lambda _pdf: round(AUTO_DPI * long_edge), auto_quality,
                          lambda value: progress(0.15 + 0.8 * value))
            # Only worth it when the pictures give real space back.
            if lossy_worth_it(size, lossless_size if lossless_size < original else None, original):
                return Result(looks_same, ".pdf", lossless=False)
        return Result(best, ".pdf", lossless=True)

    if lossless_size <= target:
        return Result(lossless, ".pdf", lossless=True)
    if not pictures:
        return Result(best, ".pdf", lossless=True, missed=True)

    # Recipes in order of preference: resolution steps down at good quality
    # first, and quality drops below good only at the lowest resolutions.
    recipes = [(dpi, quality) for dpi in DPIS for quality in QUALITIES if quality >= GOOD_QUALITY]
    recipes += [(dpi, quality) for dpi in DPIS[-2:] for quality in QUALITIES if quality < GOOD_QUALITY]
    predicted = _predict(lossless, recipes, long_edge)
    progress(0.3)
    smallest: tuple[int, Path] | None = None
    tried = 0
    for index, (dpi, quality) in enumerate(recipes):
        if predicted[index] > target * 0.97 and index < len(recipes) - 1:
            continue
        tried += 1
        candidate = work / f"try-{dpi}-{quality}.pdf"
        size = _apply(lossless, candidate, lambda _pdf, d=dpi: round(d * long_edge), quality,
                      lambda value, t=tried: progress(min(0.95, 0.3 + 0.15 * (t - 1) + 0.15 * value)))
        if smallest is None or size < smallest[0]:
            smallest = (size, candidate)
        if size <= target:
            return Result(candidate, ".pdf", lossless=False, note="compress_dpi", values={"dpi": dpi})
        if tried >= 4:
            break
        # The estimate was low: scale the rest by what this pass showed.
        correction = size / max(1, predicted[index])
        predicted = [value * correction for value in predicted]
    if smallest is None:
        dpi, quality = recipes[-1]
        candidate = work / "smallest.pdf"
        size = _apply(lossless, candidate, lambda _pdf: round(dpi * long_edge), quality, lambda _v: None)
        smallest = (size, candidate)
    if smallest[0] < min(original, lossless_size):
        return Result(smallest[1], ".pdf", lossless=False, missed=True)
    return Result(best, ".pdf", lossless=True, missed=True)


def _predict(lossless: Path, recipes: list[tuple[int, int]], long_edge: float) -> list[float]:
    """Estimated file size for each recipe, from the largest pictures."""
    import pikepdf

    with pikepdf.open(lossless) as pdf:
        pictures = _pictures(pdf)
        total = sum(picture.raw_size for picture in pictures)
        base = lossless.stat().st_size - total
        sample = sorted(pictures, key=lambda item: -item.pixels)[:SAMPLE]
        decoded = [(picture, _decode(pdf.get_object(picture.objgen))) for picture in sample]
    decoded = [(picture, image) for picture, image in decoded if image is not None]
    sample_raw = sum(picture.raw_size for picture, _image in decoded) or 1
    estimates = []
    for dpi, quality in recipes:
        new = 0
        for picture, image in decoded:
            data, _name, _size, _mode = _encode(image, round(dpi * long_edge), quality)
            new += min(len(data), picture.raw_size)
        estimates.append(base + total * new / sample_raw)
    return estimates
