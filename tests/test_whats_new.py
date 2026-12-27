from __future__ import annotations

import subprocess
import sys
from pathlib import Path

from wemute import __version__
from wemute import whats_new
from wemute.preferences import PreferenceStore, Preferences
from wemute.settings_qt import AppSettings
from wemute.whats_new import Entry, decide, entries_from_changelogs, highlights, is_newer, lines
from wemute.whats_new_qt import WhatsNewController, used_before

ROOT = Path(__file__).resolve().parents[1]

ENTRIES = [
    Entry("0.9.5", ("Five a", "Five b", "Five c"), ("五 a", "五 b", "五 c")),
    Entry("0.9.4", ("Four a", "Four b"), ()),
    Entry("0.9.3", ("Three a", "Three b"), ("三 a", "三 b")),
]


def test_versions_compare_by_number_not_text() -> None:
    assert is_newer("0.10", "0.9.3")
    assert is_newer("0.9.10", "0.9.9")
    assert is_newer("1.0", "0.99.99")
    assert not is_newer("0.9", "0.9.0") and not is_newer("0.9.0", "0.9")
    assert not is_newer("0.9.2", "0.9.3")
    assert is_newer("v0.9.3", "0.9.2")


def test_fresh_install_records_quietly() -> None:
    decision = decide(None, "0.9.3", used_before=False, entries=ENTRIES)
    assert decision.entries == () and decision.record == "0.9.3"


def test_update_from_before_the_popup_tells_this_version_only() -> None:
    decision = decide("", "0.9.5", used_before=True, entries=ENTRIES)
    assert [entry.version for entry in decision.entries] == ["0.9.5"]
    assert decision.record == "0.9.5"


def test_same_or_older_version_shows_nothing_and_keeps_the_newer_record() -> None:
    assert decide("0.9.5", "0.9.5", True, ENTRIES).entries == ()
    older = decide("0.9.5", "0.9.3", True, ENTRIES)
    assert older.entries == () and older.record == "0.9.5"


def test_skipped_versions_combine_newest_first_up_to_six_lines() -> None:
    decision = decide("0.9.2", "0.9.5", True, ENTRIES)
    assert [entry.version for entry in decision.entries] == ["0.9.5", "0.9.4", "0.9.3"]
    shown = lines(decision.entries, chinese=False)
    assert shown == ["Five a", "Five b", "Five c", "Four a", "Four b", "Three a"]
    assert len(shown) == whats_new.MAX_LINES


def test_versions_newer_than_this_app_are_left_out() -> None:
    decision = decide("0.9.2", "0.9.4", True, ENTRIES)
    assert [entry.version for entry in decision.entries] == ["0.9.4", "0.9.3"]


def test_release_without_highlights_in_one_language_uses_the_other() -> None:
    assert lines([ENTRIES[1]], chinese=True) == ["Four a", "Four b"]
    assert lines([ENTRIES[2]], chinese=True) == ["三 a", "三 b"]


def test_changelog_highlights_are_read_with_wrapped_bullets() -> None:
    changelog = """# Changelog

## v0.9.4

### Highlights

- One line that wraps
  onto the next.
- Two.

### Details

- Not a highlight.

## v0.9.3

- No highlights part.
"""
    assert highlights(changelog) == [("0.9.4", ["One line that wraps onto the next.", "Two."])]
    zh = "## v0.9.4\n\n### 亮点\n\n- 一。\n"
    assert entries_from_changelogs(changelog, zh) == [Entry("0.9.4", ("One line that wraps onto the next.", "Two."), ("一。",))]


def test_bundled_json_matches_the_changelogs() -> None:
    result = subprocess.run(
        [sys.executable, str(ROOT / "scripts" / "whats-new.py"), "--check"], capture_output=True, text=True
    )
    assert result.returncode == 0, result.stderr


def test_this_release_has_highlights_in_both_languages() -> None:
    entry = whats_new.latest_up_to(__version__, whats_new.load())
    assert entry is not None and whats_new.same(entry.version, __version__)
    assert entry.en and entry.zh
    for line in entry.en + entry.zh:
        assert 0 < len(line) <= 160


def _controller(last_seen: str, used: bool, language: str = "en", remember: bool = True, current: str = "0.9.5"):
    recorded: list[str] = []
    controller = WhatsNewController(
        last_seen, recorded.append, lambda: language, used_before=used, current=current, entries=ENTRIES, remember=remember
    )
    return controller, recorded


def test_controller_fresh_install_records_at_once_and_never_shows() -> None:
    controller, recorded = _controller("", used=False)
    assert controller.pending is False and recorded == ["0.9.5"]


def test_controller_shows_after_update_and_records_when_closed() -> None:
    controller, recorded = _controller("0.9.3", used=True, language="zh")
    assert controller.pending is True and recorded == []
    assert controller.lines == ["五 a", "五 b", "五 c", "Four a", "Four b"]
    assert controller.changelogUrl.endswith("CHANGELOG.zh.md")
    controller.seen()
    assert controller.pending is False and recorded == ["0.9.5"]
    controller.seen()  # closing twice records once
    assert recorded == ["0.9.5"]


def test_controller_follows_the_language() -> None:
    language = ["en"]
    controller = WhatsNewController(
        "0.9.4", lambda _v: None, lambda: language[0], used_before=True, current="0.9.5", entries=ENTRIES
    )
    assert controller.lines[0] == "Five a"
    language[0] = "zh"
    assert controller.lines[0] == "五 a"


def test_screenshots_never_mark_anything_seen() -> None:
    controller, recorded = _controller("", used=False, remember=False)
    assert recorded == []
    controller, recorded = _controller("0.9.3", used=True, remember=False)
    controller.seen()
    assert recorded == []


def test_settings_shows_the_latest_highlights_up_to_this_version() -> None:
    controller, _ = _controller("0.9.5", used=True, current="0.9.4")
    assert controller.hasHighlights and controller.highlightsVersion == "0.9.4"
    assert controller.highlightLines == ["Four a", "Four b"]
    empty, _ = _controller("0.9.2", used=True, current="0.9.2")
    assert empty.hasHighlights is False


def test_used_before_looks_for_wemute_data(tmp_path: Path) -> None:
    assert used_before(tmp_path) is False
    (tmp_path / "queue.json").write_text("[]")
    assert used_before(tmp_path) is True


def test_seen_version_is_stored_and_survives_reset(tmp_path: Path) -> None:
    store = PreferenceStore(tmp_path / "settings.json")
    settings = AppSettings(store, apply_scheme=lambda _scheme: None)
    settings.set_whats_new_seen("0.9.3")
    assert store.load().whats_new_seen == "0.9.3"
    settings.reset()
    assert store.load().whats_new_seen == "0.9.3"
    assert Preferences.from_dict({"whats_new_seen": 3}).whats_new_seen == ""
