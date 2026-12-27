"""How close a compressed picture looks to the original.

SSIM (structural similarity) on brightness and both colour channels
(YCbCr, weighted 0.8 / 0.1 / 0.1), measured at full resolution on a grid of
tiles so a smaller copy cannot hide its lost detail and fewer colours cannot
hide a hue shift. Half the tiles are the most detailed parts of the picture,
where damage shows first, and the score is the 20th percentile over tiles, so
one ruined corner (a photo inside a screenshot) is not averaged away.
1.0 means identical; :data:`INVISIBLE` is where people stop seeing a
difference (checked by eye on portraits, landscapes and screenshots).
"""

from __future__ import annotations

import numpy as np
from PIL import Image

# A score at or above this looks the same as the original side by side.
INVISIBLE = 0.99
TILE = 256
_C1 = (0.01 * 255) ** 2
_C2 = (0.03 * 255) ** 2
_WINDOW = 8


_WEIGHTS = (0.8, 0.1, 0.1)


def _planes(image: Image.Image) -> list[np.ndarray]:
    """Y, Cb and Cr of the picture, with transparency laid over mid grey."""
    if image.mode in {"RGBA", "LA", "PA"} or (image.mode == "P" and "transparency" in image.info):
        rgba = image.convert("RGBA")
        base = Image.new("RGBA", rgba.size, (128, 128, 128, 255))
        base.alpha_composite(rgba)
        image = base
    if image.mode in {"L", "I;16", "I", "F"}:
        return [np.asarray(image.convert("L"), dtype=np.float64)]
    ycbcr = np.asarray(image.convert("RGB").convert("YCbCr"), dtype=np.float64)
    return [ycbcr[..., index] for index in range(3)]


def _similarity(first: list[np.ndarray], second: list[np.ndarray]) -> float:
    if len(first) != len(second):
        first, second = first[:1], second[:1]
    if len(first) == 1:
        return ssim(first[0], second[0])
    return sum(weight * ssim(a, b) for weight, a, b in zip(_WEIGHTS, first, second))


def _box(values: np.ndarray) -> np.ndarray:
    """Means over every 8×8 window, from an integral image."""
    integral = np.pad(values, ((1, 0), (1, 0))).cumsum(0).cumsum(1)
    w = _WINDOW
    total = integral[w:, w:] - integral[:-w, w:] - integral[w:, :-w] + integral[:-w, :-w]
    return total / (w * w)


def ssim(first: np.ndarray, second: np.ndarray) -> float:
    if first.shape != second.shape or min(first.shape) < _WINDOW:
        return 1.0 if np.array_equal(first, second) else 0.0
    mu1, mu2 = _box(first), _box(second)
    var1 = _box(first * first) - mu1 * mu1
    var2 = _box(second * second) - mu2 * mu2
    covariance = _box(first * second) - mu1 * mu2
    numerator = (2 * mu1 * mu2 + _C1) * (2 * covariance + _C2)
    denominator = (mu1 * mu1 + mu2 * mu2 + _C1) * (var1 + var2 + _C2)
    return float(np.mean(numerator / denominator))


def detailed_tiles(image: Image.Image, count: int = 8) -> list[tuple[int, int, int, int]]:
    """The ``count`` busiest full-resolution boxes, where compression shows first."""
    width, height = image.size
    tile_w, tile_h = min(TILE, width), min(TILE, height)
    small = np.asarray(image.convert("L").reduce(4), dtype=np.float64)
    ranked = []
    for top in range(0, height - tile_h + 1, tile_h):
        for left in range(0, width - tile_w + 1, tile_w):
            block = small[top // 4 : (top + tile_h) // 4, left // 4 : (left + tile_w) // 4]
            ranked.append((float(block.std()) if block.size else 0.0, (left, top, left + tile_w, top + tile_h)))
    ranked.sort(key=lambda item: -item[0])
    return [box for _detail, box in ranked[:count]]


def tiles(size: tuple[int, int], count: int = 12) -> list[tuple[int, int, int, int]]:
    """Up to ``count`` full-resolution boxes spread over the picture."""
    width, height = size
    tile_w, tile_h = min(TILE, width), min(TILE, height)
    columns = max(1, min(4, width // tile_w))
    rows = max(1, min(count // columns, height // tile_h))
    boxes = []
    for row in range(rows):
        for column in range(columns):
            left = round((width - tile_w) * (column + 0.5) / columns) if columns > 1 else (width - tile_w) // 2
            top = round((height - tile_h) * (row + 0.5) / rows) if rows > 1 else (height - tile_h) // 2
            left = max(0, min(width - tile_w, left))
            top = max(0, min(height - tile_h, top))
            boxes.append((left, top, left + tile_w, top + tile_h))
    return boxes


class Reference:
    """The original, cut into tiles once and compared with many candidates."""

    def __init__(self, image: Image.Image) -> None:
        self.size = image.size
        self.boxes = detailed_tiles(image)
        self.boxes += [box for box in tiles(image.size, 8) if box not in self.boxes]
        self._tiles = [_planes(image.crop(box)) for box in self.boxes]

    def score(self, candidate: Image.Image) -> float:
        """Low-percentile tile SSIM; a smaller candidate is scaled back up the way a viewer would."""
        if candidate.mode == "P":
            candidate = candidate.convert("RGBA")
        elif candidate.mode not in {"RGB", "RGBA", "L", "LA"}:
            candidate = candidate.convert("RGB")
        scale_x = candidate.width / self.size[0]
        scale_y = candidate.height / self.size[1]
        values = []
        for box, original in zip(self.boxes, self._tiles):
            if candidate.size == self.size:
                tile = candidate.crop(box)
            else:
                source_box = (box[0] * scale_x, box[1] * scale_y, box[2] * scale_x, box[3] * scale_y)
                tile = candidate.resize(
                    (box[2] - box[0], box[3] - box[1]), Image.Resampling.BICUBIC, box=source_box
                )
            values.append(_similarity(original, _planes(tile)))
        return float(np.percentile(values, 20)) if values else 1.0
