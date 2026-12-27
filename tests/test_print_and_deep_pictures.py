"""Pictures from printing and scanning: CMYK, 16-bit grey, float. Found by tools/stability.py on 0.9.8."""

import numpy as np
import pytest
from PIL import Image

from wemute.image_worker import convert_image

TARGETS = [("JPEG", "jpg"), ("WebP", "webp"), ("PNG", "png"), ("BMP", "bmp"), ("GIF", "gif"), ("TIFF", "tiff"), ("AVIF", "avif")]


@pytest.mark.parametrize(("target", "suffix"), TARGETS)
def test_cmyk_photo_converts_to_every_format(tmp_path, target, suffix):
    source = tmp_path / "print.jpg"
    Image.new("RGB", (64, 48), (200, 40, 40)).convert("CMYK").save(source, quality=95)
    convert_image(source, tmp_path / f"out.{suffix}", target)
    with Image.open(tmp_path / f"out.{suffix}") as made:
        red, green, blue = np.asarray(made.convert("RGB")).reshape(-1, 3).mean(axis=0)
    assert red > 170 and green < 80 and blue < 80


@pytest.mark.parametrize(("target", "suffix"), TARGETS)
def test_sixteen_bit_grey_keeps_its_tones(tmp_path, target, suffix):
    source = tmp_path / "scan.png"
    Image.fromarray(np.tile(np.linspace(0, 65535, 256, dtype=np.uint16), (32, 1))).save(source)
    convert_image(source, tmp_path / f"out.{suffix}", target)
    with Image.open(tmp_path / f"out.{suffix}") as made:
        seen = np.asarray(made if made.mode.startswith("I") else made.convert("L")).astype(float)
    top = 65535 if seen.max() > 255 else 255
    assert 0.45 < seen.mean() / top < 0.55  # it came out plain white: 0.99
