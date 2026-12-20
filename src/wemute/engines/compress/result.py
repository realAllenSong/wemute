from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path


@dataclass
class Result:
    """What a compressor made. ``path`` None means "keep the original as it is"."""

    path: Path | None
    extension: str
    lossless: bool
    missed: bool = False
    # A message key from engines.common.MESSAGES and its values, for the result line.
    note: str = ""
    values: dict[str, object] = field(default_factory=dict)
    # The original was in a format some devices cannot open (HEIC, HEVC, Opus …)
    # and this copy is in one every device can. Such a copy is used even when it
    # is not smaller than the original, as long as it meets the target.
    converted: bool = False


# Lossless first: a look-alike (lossy) copy is chosen over the lossless one
# only when it is at most this fraction of it, i.e. saves a third more.
LOSSY_WORTH = 0.67


def lossy_worth_it(lossy_size: int, lossless_size: int | None, original_size: int) -> bool:
    """Whether a look-alike copy earns its loss over lossless (or the original)."""
    reference = min(original_size, lossless_size) if lossless_size else original_size
    return lossy_size <= LOSSY_WORTH * reference if lossless_size else lossy_size <= 0.95 * original_size
