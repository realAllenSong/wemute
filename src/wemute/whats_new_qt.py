"""「已更新到 X」 for QML: what to show after an update, and Settings ▸ 新功能 any time.

The rules are in wemute.whats_new; the window decides the quiet moment to show it
(Main.qml: not while files are converting or another sheet is open)."""
from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

from PySide6.QtCore import Property, QObject, Signal, Slot

from wemute import __version__
from wemute import whats_new
from wemute.whats_new import Entry

# Files Wemute writes in its data folder once it has been used on this Mac.
USED_MARKERS = ("settings.json", "queue.json", "preferences.json")


def used_before(data_root: Path) -> bool:
    """Whether this Mac ran Wemute before (read at launch, before anything is written)."""
    return any((data_root / name).exists() for name in USED_MARKERS)


class WhatsNewController(QObject):
    changed = Signal()

    def __init__(
        self,
        last_seen: str,
        record: Callable[[str], None],
        language: Callable[[], str],
        *,
        used_before: bool,
        current: str = __version__,
        entries: list[Entry] | None = None,
        remember: bool = True,
    ) -> None:
        """- record: stores the version seen (AppSettings.set_whats_new_seen).
        - remember: False for screenshots and smoke tests, which never mark anything seen."""
        super().__init__()
        self._record = record if remember else (lambda _version: None)
        self._language = language
        self._current = current
        self._entries = whats_new.load() if entries is None else list(entries)
        decision = whats_new.decide(last_seen, current, used_before, self._entries)
        self._pending = decision.entries
        self._to_record = decision.record
        if not self._pending and decision.record != last_seen:
            self._record(decision.record)

    def language_changed(self) -> None:
        self.changed.emit()

    def _chinese(self) -> bool:
        return self._language() == "zh"

    @Property(bool, notify=changed)
    def pending(self) -> bool:
        """There is something to tell at the next quiet moment."""
        return bool(self._pending)

    @Property(str, constant=True)
    def version(self) -> str:
        return self._current

    @Property("QVariantList", notify=changed)
    def lines(self) -> list[str]:
        return whats_new.lines(self._pending, self._chinese())

    @Property(bool, notify=changed)
    def hasHighlights(self) -> bool:
        """Settings shows 新功能 only when some release up to this one has highlights."""
        return whats_new.latest_up_to(self._current, self._entries) is not None

    @Property(str, notify=changed)
    def highlightsVersion(self) -> str:
        entry = whats_new.latest_up_to(self._current, self._entries)
        return entry.version if entry else ""

    @Property("QVariantList", notify=changed)
    def highlightLines(self) -> list[str]:
        entry = whats_new.latest_up_to(self._current, self._entries)
        return whats_new.lines([entry], self._chinese()) if entry else []

    @Property(str, notify=changed)
    def changelogUrl(self) -> str:
        return whats_new.CHANGELOG_URLS["zh" if self._chinese() else "en"]

    @Slot()
    def seen(self) -> None:
        """Shown and closed: never again for these versions."""
        if not self._pending:
            return
        self._pending = ()
        self._record(self._to_record)
        self.changed.emit()

    def force(self) -> None:
        """QA (--show-whats-new): show this version's highlights as after an update."""
        entry = whats_new.latest_up_to(self._current, self._entries)
        if entry is not None:
            self._pending = (entry,)
            self.changed.emit()
