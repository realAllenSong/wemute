"""The welcome guide: language, how Wemute works, what it converts, first settings.

Shown once on a Mac that never ran Wemute; Help ▸ Welcome Guide opens it again.
"""
from __future__ import annotations

import shutil
from collections.abc import Callable
from pathlib import Path

from PySide6.QtCore import Property, QObject, Signal, Slot

from wemute.paths import ASSET_ROOT

PENDING = "pending"
DONE = "done"
SAMPLE_ROOT = ASSET_ROOT / "samples"


def first_state(saved: str, used_before: bool) -> str:
    """Quitting halfway shows the guide again; people who already use Wemute never get it unasked."""
    if saved in (PENDING, DONE):
        return saved
    return DONE if used_before else PENDING


def copy_samples(target: Path, source: Path = SAMPLE_ROOT) -> list[str]:
    """Fresh copies of the sample photos, without the results of an earlier try."""
    shutil.rmtree(target, ignore_errors=True)
    target.mkdir(parents=True, exist_ok=True)
    return [str(shutil.copy(path, target / path.name)) for path in sorted(source.glob("*.heic"))]


class WelcomeController(QObject):
    changed = Signal()

    def __init__(
        self,
        saved: str,
        record: Callable[[str], None],
        add_paths: Callable[[list[str]], None],
        sample_target: Path,
        *,
        used_before: bool,
        remember: bool = True,
    ) -> None:
        """- remember: False for screenshots and start checks, which never show or record it."""
        super().__init__()
        self._record = record if remember else (lambda _state: None)
        self._add_paths = add_paths
        self._sample_target = sample_target
        state = first_state(saved, used_before)
        self._pending = remember and state == PENDING
        if state != saved:
            self._record(state)

    @Property(bool, notify=changed)
    def pending(self) -> bool:
        """Show the guide at this launch."""
        return self._pending

    @Slot()
    def postpone(self) -> None:
        """Wemute was opened with files: convert those now, show the guide next time."""
        if self._pending:
            self._pending = False
            self.changed.emit()

    @Slot()
    def finish(self) -> None:
        self._pending = False
        self._record(DONE)
        self.changed.emit()

    @Slot()
    def trySamples(self) -> None:
        try:
            paths = copy_samples(self._sample_target)
        except OSError:
            return
        self._add_paths(paths)
