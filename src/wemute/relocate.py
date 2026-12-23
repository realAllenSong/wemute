"""Opened from the disk image, or from the hidden copy macOS makes of a download?

Updates would belong to a copy that disappears. The native window in
packaging/mover/Mover.swift moves the app into Applications and opens it there.
Standard library only: ``hand_over`` runs before anything else is loaded, because
starting all of Wemute from a disk image takes many seconds with nothing on screen.
"""

from __future__ import annotations

import os
import sys
from collections.abc import Callable
from pathlib import Path


def running_bundle() -> Path | None:
    if sys.platform != "darwin" or not getattr(sys, "frozen", False):
        return None
    app = Path(sys.executable).resolve().parents[2]
    return app if app.suffix == ".app" else None


def _read_only(volume: Path) -> bool:
    return bool(os.statvfs(volume).f_flag & os.ST_RDONLY)


def needs_move(app: Path | None, read_only: Callable[[Path], bool] = _read_only) -> bool:
    """Only the two places an app cannot live. A copy kept elsewhere, an external
    drive included, is the user's choice."""
    if app is None:
        return False
    if "/AppTranslocation/" in str(app):
        return True
    if len(app.parts) < 4 or app.parts[1] != "Volumes":
        return False
    try:
        return read_only(Path(*app.parts[:3]))
    except OSError:
        return False


def hand_over(
    app: Path | None = None,
    argv: list[str] | None = None,
    become: Callable[[str, list[str]], object] = os.execv,
    read_only: Callable[[Path], bool] = _read_only,
) -> None:
    """Become the installer window. The command line (any argument) and "Not now" start as usual."""
    app = app or running_bundle()
    argv = sys.argv if argv is None else argv
    if len(argv) > 1 or os.environ.get("WEMUTE_STAY") or not needs_move(app, read_only):
        return
    mover = app / "Contents" / "MacOS" / "Mover"
    if mover.is_file():
        try:
            become(str(mover), [str(mover)])
        except OSError as error:
            print(f"[Install] {error}")
