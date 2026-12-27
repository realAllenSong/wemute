"""Files with no smaller form of their own: pack them, losslessly.

Always ZIP (deflate), the one archive every computer and phone opens without
extra software; 7Z would be smaller on text but many devices need an app for it.
A ZIP that comes in is repacked at the highest deflate level.
"""

from __future__ import annotations

import zipfile
from collections.abc import Callable
from pathlib import Path

from wemute.engines.compress.result import Result


def _zip(source: Path, output: Path) -> None:
    with zipfile.ZipFile(output, "w", zipfile.ZIP_DEFLATED, compresslevel=9, allowZip64=True) as archive:
        info = zipfile.ZipInfo.from_file(source, source.name)
        info.compress_type = zipfile.ZIP_DEFLATED
        with source.open("rb") as handle, archive.open(info, "w") as target:
            while chunk := handle.read(1024 * 1024):
                target.write(chunk)


def repack_zip(source: Path, output: Path) -> bool:
    """Every entry deflated at level 9, order and names kept. False if not a ZIP."""
    try:
        with zipfile.ZipFile(source) as original, zipfile.ZipFile(
            output, "w", zipfile.ZIP_DEFLATED, compresslevel=9, allowZip64=True
        ) as packed:
            for info in original.infolist():
                data = original.read(info)
                clone = zipfile.ZipInfo(info.filename, info.date_time)
                clone.external_attr = info.external_attr
                clone.comment = info.comment
                clone.compress_type = zipfile.ZIP_STORED if info.is_dir() else zipfile.ZIP_DEFLATED
                packed.writestr(clone, data, compresslevel=9)
            packed.comment = original.comment
        return True
    except (zipfile.BadZipFile, RuntimeError, NotImplementedError):
        # Encrypted or unusual archives are left alone.
        return False


def compress_generic(
    source: Path, target: int, work: Path, progress: Callable[[float], None] = lambda _v: None
) -> Result:
    original = source.stat().st_size
    if source.suffix.lower() == ".zip":
        repacked = work / "repacked.zip"
        progress(0.1)
        if repack_zip(source, repacked) and repacked.stat().st_size < original:
            return Result(repacked, ".zip", lossless=True)
        return Result(None, ".zip", lossless=True)
    packed = work / f"{source.name}.zip"
    progress(0.1)
    _zip(source, packed)
    progress(0.95)
    if packed.stat().st_size >= original * 0.98:
        return Result(None, source.suffix, lossless=True)
    return Result(packed, ".zip", lossless=True, note="compress_zip")
