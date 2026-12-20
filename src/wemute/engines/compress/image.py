"""Make a picture smaller, in a format every device opens.

JPEG, PNG, WebP and GIF keep their format. HEIC, AVIF and TIFF, which some
phones, computers or apps cannot open, become JPEG (PNG when the picture has
transparency; a TIFF may also become PNG when that keeps every pixel).

Order of preference, always:
1. lossless — the same pixels in fewer bytes (optimized PNG, exact palette,
   lossless WebP);
2. the best-looking copy that fits — every combination of encoder quality and
   size is judged with SSIM at full resolution, so the result is whichever
   looks closest to the original, not merely the first that fits.

Without a target ("as small as it looks"), lossy formats take the lowest
quality whose result still looks the same (:data:`quality.INVISIBLE`).
"""

from __future__ import annotations

import io
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

import numpy as np
from PIL import Image, ImageSequence, JpegImagePlugin

from wemute.engines.compress.result import lossy_worth_it
from wemute.engines.compress.quality import INVISIBLE, Reference
from wemute.native_images import HEIC_SUFFIXES, decode_heic

FORMATS = {
    ".jpg": "JPEG",
    ".jpeg": "JPEG",
    ".jpe": "JPEG",
    ".png": "PNG",
    ".webp": "WEBP",
    ".heic": "HEIC",
    ".heif": "HEIC",
    ".avif": "AVIF",
    ".tif": "TIFF",
    ".tiff": "TIFF",
    ".bmp": "PNG",  # BMP has no compression worth the name; PNG keeps every pixel.
    ".gif": "GIF",
}
# Formats every phone, computer and browser opens; the others are rewritten.
UNIVERSAL = {"JPEG", "PNG", "WEBP", "GIF"}
UNIVERSAL_SUFFIXES = {".jpg", ".jpeg", ".jpe", ".png", ".webp", ".gif", ".bmp"}
EXTENSIONS = {"JPEG": None, "PNG": ".png", "WEBP": None, "GIF": ".gif"}
LOSSY = {"JPEG", "WEBP"}
QUALITY_CAP = 95
QUALITY_FLOOR = {"JPEG": 30, "WEBP": 30, "TIFF": 30}
PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"
PALETTES = (256, 128, 64, 32, 16)
SCALES = (1.0, 0.9, 0.8, 0.7, 0.6, 0.5, 0.42, 0.35, 0.3, 0.25, 0.2, 0.16, 0.13, 0.1, 0.08, 0.06)
MIN_EDGE = 48


@dataclass
class Candidate:
    data: bytes
    lossless: bool
    scale: float = 1.0
    level: str = ""
    score: float = 1.0

    @property
    def size(self) -> int:
        return len(self.data)


@dataclass
class Outcome:
    data: bytes
    lossless: bool
    extension: str
    kept: bool = False
    missed: bool = False
    # Rewritten from a format some devices cannot open.
    converted: bool = False


def image_format(suffix: str) -> str | None:
    return FORMATS.get(suffix.lower())


def plays_anywhere(suffix: str) -> bool:
    return suffix.lower() in UNIVERSAL_SUFFIXES


def _png_bit_depth(source: Path) -> int:
    try:
        with source.open("rb") as handle:
            header = handle.read(26)
        if header[:8] == b"\x89PNG\r\n\x1a\n":
            return header[24]
    except OSError:
        pass
    return 8


class Encoder:
    """Writes one picture in one format, keeping its EXIF, colour profile and DPI."""

    def __init__(self, fmt: str, image: Image.Image, source: Path | None, work: Path) -> None:
        self.fmt = fmt
        self.source = source
        self.work = work
        self.exif = image.info.get("exif")
        self.icc = image.info.get("icc_profile")
        self.dpi = image.info.get("dpi")
        # A lossless source going to JPEG (TIFF): its lossless copy is a PNG.
        self.png_lossless = False
        self.subsampling = -1
        if fmt == "JPEG" and getattr(image, "format", "") == "JPEG":
            self.subsampling = JpegImagePlugin.get_sampling(image)
        self._counter = 0

    def _meta(self, exif: bool = True) -> dict[str, object]:
        kwargs: dict[str, object] = {}
        if self.icc:
            kwargs["icc_profile"] = self.icc
        if exif and self.exif:
            kwargs["exif"] = self.exif
        if self.dpi:
            kwargs["dpi"] = self.dpi
        return kwargs

    def _save(self, image: Image.Image, fmt: str, **kwargs: object) -> bytes:
        buffer = io.BytesIO()
        try:
            image.save(buffer, format=fmt, **kwargs)
        except (OSError, ValueError, TypeError):
            # Some encoders refuse odd EXIF; the picture matters more.
            kwargs.pop("exif", None)
            buffer = io.BytesIO()
            image.save(buffer, format=fmt, **kwargs)
        return buffer.getvalue()

    def lossy(self, image: Image.Image, quality: int) -> bytes:
        fmt = self.fmt
        if fmt == "JPEG":
            if image.mode not in {"RGB", "L", "CMYK"}:
                image = _flatten(image)
            # Never thin the colour detail below what the original had.
            subsampling = self.subsampling if self.subsampling >= 0 else (0 if quality >= 90 else 2)
            return self._save(
                image, "JPEG", quality=quality, optimize=True, progressive=True,
                subsampling=subsampling, **self._meta(),
            )
        if fmt == "WEBP":
            return self._save(image, "WEBP", quality=quality, method=6, **self._meta())
        if fmt == "TIFF":
            return self._save(_flatten(image), "TIFF", compression="jpeg", quality=quality, **self._meta())
        raise ValueError(fmt)

    def lossless(self, image: Image.Image) -> bytes | None:
        fmt = self.fmt
        if fmt == "PNG" or (self.png_lossless and image.mode != "CMYK"):
            return self._save(image, "PNG", optimize=True, **self._meta())
        if fmt == "WEBP":
            return self._save(image, "WEBP", lossless=True, quality=100, method=6, exact=True, **self._meta())
        if fmt == "TIFF":
            return self._save(image, "TIFF", compression="tiff_adobe_deflate", **self._meta())
        if fmt == "GIF":
            return self._save(image, "GIF", optimize=True)
        return None

    def palette(self, image: Image.Image, colors: int) -> bytes:
        """Fewer colours, dithered: screenshots and graphics barely change."""
        if image.mode in {"RGBA", "LA", "PA"} or "transparency" in image.info:
            quantized = image.convert("RGBA").quantize(colors, method=Image.Quantize.FASTOCTREE)
        else:
            quantized = image.convert("RGB").quantize(colors, method=Image.Quantize.MEDIANCUT)
        fmt = "GIF" if self.fmt == "GIF" else "PNG"
        if fmt == "GIF":
            return self._save(quantized, "GIF", optimize=True)
        return self._save(quantized, "PNG", optimize=True, **self._meta())

    def exact_palette(self, image: Image.Image) -> bytes | None:
        """The same pixels as an indexed PNG, when there are 256 colours or fewer."""
        if (self.fmt != "PNG" and not self.png_lossless) or image.mode in {"P", "CMYK"}:
            return None
        rgba = np.asarray(image.convert("RGBA"))
        flat = rgba.reshape(-1, 4).view(np.uint32).ravel()
        colors, inverse = np.unique(flat, return_inverse=True)
        if len(colors) > 256:
            return None
        table = colors.view(np.uint8).reshape(-1, 4)
        indexed = Image.fromarray(inverse.reshape(rgba.shape[:2]).astype(np.uint8), "P")
        indexed.putpalette(table[:, :3].ravel().tolist())
        kwargs: dict[str, object] = dict(optimize=False, **self._meta())
        if (table[:, 3] < 255).any():
            kwargs["transparency"] = bytes(table[:, 3].tolist())
        bits = next(b for b in (1, 2, 4, 8) if len(colors) <= 2 ** b)
        return self._save(indexed, "PNG", bits=bits, **kwargs)

    def decode(self, data: bytes) -> Image.Image:
        image = Image.open(io.BytesIO(data))
        image.load()
        return image


def _flatten(image: Image.Image) -> Image.Image:
    if image.mode in {"RGBA", "LA", "PA"} or (image.mode == "P" and "transparency" in image.info):
        rgba = image.convert("RGBA")
        flat = Image.new("RGB", rgba.size, "white")
        flat.paste(rgba, mask=rgba.getchannel("A"))
        return flat
    if image.mode in {"RGB", "L", "CMYK"}:
        return image
    return image.convert("RGB")


def _scaled(image: Image.Image, scale: float) -> Image.Image:
    if scale >= 0.999:
        return image
    size = (max(1, round(image.width * scale)), max(1, round(image.height * scale)))
    working = image
    if working.mode == "P":
        working = working.convert("RGBA" if "transparency" in working.info else "RGB")
    resized = working.resize(size, Image.Resampling.LANCZOS)
    resized.info = dict(image.info)
    return resized


def _has_alpha(image: Image.Image) -> bool:
    return image.mode in {"RGBA", "LA", "PA"} or (image.mode == "P" and "transparency" in image.info)


def _levels(encoder: Encoder, image: Image.Image, lossless: bool = True) -> list[tuple[str, Callable[[], bytes | None], bool]]:
    """Ways to write ``image``, best-looking first and (roughly) smallest last.

    The first is every pixel of ``image`` kept; it counts as lossless only at
    full size and when the format holds the original's bit depth.
    """
    fmt = encoder.fmt
    levels: list[tuple[str, Callable[[], bytes | None], bool]] = [
        ("lossless", lambda: _smallest(encoder.lossless(image), encoder.exact_palette(image)), lossless)
    ]
    if fmt in LOSSY or (fmt == "TIFF" and not _has_alpha(image)):
        floor = QUALITY_FLOOR[fmt]
        for quality in range(QUALITY_CAP, floor - 1, -1):
            levels.append((f"q{quality}", lambda q=quality: encoder.lossy(image, q), False))
    elif fmt in {"PNG", "GIF"}:
        for colors in PALETTES:
            levels.append((f"p{colors}", lambda c=colors: encoder.palette(image, c), False))
    return levels


def _smallest(*values: bytes | None) -> bytes | None:
    present = [value for value in values if value]
    return min(present, key=len) if present else None


class _Search:
    def __init__(self, encoder: Encoder, reference: Reference | None, progress: Callable[[], None]) -> None:
        self.encoder = encoder
        self.reference = reference
        self.progress = progress
        self.smallest: Candidate | None = None

    def make(self, level: tuple[str, Callable[[], bytes | None], bool], scale: float) -> Candidate | None:
        name, build, lossless = level
        data = build()
        self.progress()
        if not data:
            return None
        candidate = Candidate(data, lossless and scale >= 0.999, scale, name)
        if self.smallest is None or candidate.size < self.smallest.size:
            self.smallest = candidate
        return candidate

    def score(self, candidate: Candidate) -> float:
        if candidate.lossless or self.reference is None:
            candidate.score = 1.0
        else:
            candidate.score = self.reference.score(self.encoder.decode(candidate.data))
        return candidate.score

    def fit(self, levels: list, scale: float, budget: int) -> Candidate | None:
        """The best-looking level at this scale that fits ``budget`` (binary search)."""
        if not levels:
            return None
        if len(levels) <= 8:
            # Palettes are few and their sizes are not strictly ordered: try each.
            for level in levels:
                candidate = self.make(level, scale)
                if candidate is not None and candidate.size <= budget:
                    return candidate
            return None
        last = self.make(levels[-1], scale)
        if last is None or last.size > budget:
            return None
        low, high, best = 0, len(levels) - 2, last
        while low <= high:
            middle = (low + high) // 2
            candidate = self.make(levels[middle], scale)
            if candidate is not None and candidate.size <= budget:
                best = candidate
                high = middle - 1
            else:
                low = middle + 1
        return best

    def invisible(self, levels: list, scale: float) -> Candidate | None:
        """The smallest level that still looks the same as the original."""
        lossy = [level for level in levels if not level[2]]
        best = None
        low, high = 0, len(lossy) - 1
        while low <= high:
            middle = (low + high) // 2
            candidate = self.make(lossy[middle], scale)
            if candidate is not None and self.score(candidate) >= INVISIBLE:
                best = candidate
                low = middle + 1
            else:
                high = middle - 1
        return best


def _extension_of(data: bytes, fallback: str) -> str:
    return ".png" if data[:8] == PNG_SIGNATURE else fallback


def compress_image(
    source: Path,
    target: int,
    work: Path,
    progress: Callable[[float], None] = lambda _value: None,
) -> Outcome:
    """Smallest copy of ``source`` that keeps its look, or the best-looking one within ``target`` bytes."""
    suffix = source.suffix.lower()
    fmt = image_format(suffix)
    if fmt is None:
        raise ValueError(f"not a picture Wemute can compress: {source.name}")
    original_size = source.stat().st_size
    convert = fmt not in UNIVERSAL
    if 0 < target and original_size <= target:
        if not convert:
            return Outcome(b"", True, suffix, kept=True)
        # Already small enough, only in the wrong format: as small as it looks.
        target = 0
    opened_path = source
    if suffix in HEIC_SUFFIXES:
        opened_path = work / "original.png"
        decode_heic(source, opened_path)
    opened = Image.open(opened_path)
    if getattr(opened, "n_frames", 1) > 1:
        if fmt == "GIF":
            return _animated_gif(opened, target, original_size, progress)
        # Animated WebP/PNG/AVIF: only a lossless rewrite is safe here.
        return Outcome(b"", True, suffix, kept=True)
    opened.load()
    image = opened
    lossless_ok = not (fmt == "PNG" and _png_bit_depth(source) > 8)
    if convert:
        # HEIC, AVIF, TIFF → JPEG, or PNG to keep transparency. Only a TIFF
        # (lossless to begin with) has a lossless copy worth making: a PNG.
        png_lossless = fmt == "TIFF"
        fmt = "PNG" if _has_alpha(image) else "JPEG"
        if image.mode == "CMYK" and fmt == "JPEG":
            # Some viewers show CMYK JPEGs in negative or wrong colours.
            image = _to_rgb(image)
        extension = ".png" if fmt == "PNG" else ".jpg"
        lossless_ok = fmt == "PNG" or png_lossless
    else:
        png_lossless = False
        extension = EXTENSIONS[fmt] or suffix
    encoder = Encoder(fmt, image, None, work)
    encoder.png_lossless = png_lossless and fmt == "JPEG"
    reference = Reference(image)
    steps = [0]

    def tick() -> None:
        steps[0] += 1
        progress(min(0.95, 1 - 0.9 ** steps[0]))

    def outcome(candidate: Candidate, missed: bool = False) -> Outcome:
        return Outcome(candidate.data, candidate.lossless, _extension_of(candidate.data, extension),
                       missed=missed, converted=convert)

    search = _Search(encoder, reference, tick)
    levels = _levels(encoder, image, lossless=lossless_ok)

    if target <= 0:
        lossless: Candidate | None = None
        if lossless_ok:
            made = search.make(levels[0], 1.0)
            if made and made.lossless and made.size < original_size:
                lossless = made
        best = lossless
        looks_same = search.invisible(levels, 1.0)
        if looks_same and lossy_worth_it(looks_same.size, lossless.size if lossless else None, original_size):
            best = looks_same
        if best is not None and best.size < original_size:
            return outcome(best)
        if not convert:
            return Outcome(b"", True, suffix, kept=True)
        # The look-alike in a format every device opens is bigger than the
        # original (HEIC packs tighter than JPEG): the best that fits in the
        # original's size instead.
        target = int(original_size * 0.97)

    # A target: lossless if it fits, else the best-looking copy within it.
    best: Candidate | None = None
    falling = 0
    for scale in SCALES:
        if scale < 1 and min(image.size) * scale < MIN_EDGE:
            break
        scaled = _scaled(image, scale)
        scaled_levels = _levels(encoder, scaled, lossless=lossless_ok)
        fitted = search.fit(scaled_levels, scale, target)
        if fitted is None:
            continue
        search.score(fitted)
        if fitted.lossless:
            best = fitted
            break
        if best is None or fitted.score > best.score:
            best, falling = fitted, 0
        else:
            falling += 1
        # At full quality a smaller copy can only look worse.
        if fitted.level in {"lossless", f"q{QUALITY_CAP}", f"p{PALETTES[0]}"} or falling >= 2:
            break
    if best is None:
        smallest = search.smallest
        if smallest is None or (smallest.size >= original_size and not convert):
            return Outcome(b"", True, suffix, kept=True, missed=True)
        return outcome(smallest, missed=True)
    return outcome(best)


def _to_rgb(image: Image.Image) -> Image.Image:
    """CMYK to RGB through the picture's own colour profile when it has one."""
    icc = image.info.get("icc_profile")
    if icc:
        try:
            from PIL import ImageCms

            converted = ImageCms.profileToProfile(
                image, ImageCms.ImageCmsProfile(io.BytesIO(icc)), ImageCms.createProfile("sRGB"), outputMode="RGB"
            )
            if converted is not None:
                converted.info = {key: value for key, value in image.info.items() if key != "icc_profile"}
                return converted
        except Exception:  # noqa: BLE001 - fall back to the plain conversion
            pass
    converted = image.convert("RGB")
    converted.info = {key: value for key, value in image.info.items() if key != "icc_profile"}
    return converted


def _animated_gif(opened: Image.Image, target: int, original_size: int, progress: Callable[[float], None]) -> Outcome:
    frames = [frame.convert("RGBA") for frame in ImageSequence.Iterator(opened)]
    durations = []
    for index in range(len(frames)):
        opened.seek(index)
        durations.append(opened.info.get("duration", 100))
    loop = opened.info.get("loop", 0)

    def write(scale: float) -> bytes:
        size = (max(1, round(frames[0].width * scale)), max(1, round(frames[0].height * scale)))
        scaled = [frame.resize(size, Image.Resampling.LANCZOS) if scale < 0.999 else frame for frame in frames]
        buffer = io.BytesIO()
        scaled[0].save(
            buffer, format="GIF", save_all=True, append_images=scaled[1:], duration=durations,
            loop=loop, optimize=True, disposal=2,
        )
        return buffer.getvalue()

    smallest: bytes | None = None
    for index, scale in enumerate(SCALES):
        if min(frames[0].size) * scale < MIN_EDGE:
            break
        data = write(scale)
        progress(min(0.95, (index + 1) / 8))
        if smallest is None or len(data) < len(smallest):
            smallest = data
        if target <= 0:
            break
        if len(data) <= target:
            return Outcome(data, False, ".gif") if len(data) < original_size else Outcome(data, False, ".gif", kept=True)
    if smallest is None or len(smallest) >= original_size:
        return Outcome(b"", True, ".gif", kept=True, missed=target > 0)
    return Outcome(smallest, False, ".gif", missed=target > 0)


def compress_picture_bytes(
    data: bytes,
    suffix: str,
    work: Path,
    *,
    mode: str = "lossless",
    max_edge: int | None = None,
    quality: int | None = None,
) -> bytes | None:
    """A picture inside a document, in the same format. None when nothing smaller was made.

    ``mode``: "lossless" keeps every pixel; "invisible" also tries the lowest
    quality that looks the same; "recipe" scales to ``max_edge`` and writes
    lossy formats at ``quality`` (lossless formats are only scaled — fewer
    colours would band a photo).
    """
    fmt = image_format(suffix)
    if fmt not in {"JPEG", "PNG", "WEBP", "TIFF", "GIF"}:
        return None
    try:
        image = Image.open(io.BytesIO(data))
        if getattr(image, "n_frames", 1) > 1:
            return None
        image.load()
    except Exception:  # noqa: BLE001 - a picture we cannot read stays as it is
        return None
    encoder = Encoder(fmt, image, None, work)
    working = image
    if mode == "recipe" and max_edge and max(image.size) > max_edge:
        working = _scaled(image, max_edge / max(image.size))
    best = _smallest(encoder.lossless(working), encoder.exact_palette(working))
    if fmt in LOSSY or (fmt == "TIFF" and not _has_alpha(working)):
        if mode == "recipe" and quality is not None:
            best = _smallest(best, encoder.lossy(working, quality))
        elif mode == "invisible":
            search = _Search(encoder, Reference(image), lambda: None)
            found = search.invisible(_levels(encoder, working), 1.0)
            kept = len(best) if best is not None and len(best) < len(data) else None
            if found and lossy_worth_it(len(found.data), kept, len(data)):
                best = found.data
    if best is None or len(best) >= len(data):
        return None
    return best
