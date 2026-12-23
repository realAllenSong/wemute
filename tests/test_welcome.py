from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

from wemute.i18n import TRANSLATIONS
from wemute.preferences import Preferences, PreferenceStore
from wemute.settings_qt import AppSettings
from wemute.welcome_qt import SAMPLE_ROOT, WelcomeController, copy_samples, first_state

ROOT = Path(__file__).resolve().parents[1]

# Drives the real window offscreen: what it prints is what a person would get.
DRIVER = """
import json, sys
from PySide6.QtCore import QMetaObject, QObject, QTimer, Q_ARG
from wemute import app as wemute_app
steps = sys.argv[1].split(",")
out = {}
def run(self=None):
    from PySide6.QtWidgets import QApplication
    app = QApplication.instance()
    root = next(w for w in app.topLevelWindows() if w.objectName() != "settingsWindow" and w.findChild(QObject, "welcomeGuide"))
    guide = root.findChild(QObject, "welcomeGuide")
    from PySide6.QtQml import QQmlEngine
    context = QQmlEngine.contextForObject(root)
    prop = context.contextProperty
    out["shown_at_launch"] = guide.property("shown")
    out["language_before"] = prop("i18n").language
    def finish():
        out["shown_at_end"] = guide.property("shown")
        out["phase"] = prop("jobController").phase
        out["files"] = prop("jobController").fileCount
        out["language"] = prop("i18n").language
        print("RESULT" + json.dumps(out), flush=True)
        print("QUITTING", file=sys.stderr, flush=True)
        app.quit()
    def wait_done(left=100):
        if prop("jobController").phase == "done" or not left:
            out["succeeded"] = prop("jobController").succeededCount
            finish()
        else:
            QTimer.singleShot(150, lambda: wait_done(left - 1))
    def wait_ready(left=60):
        if prop("jobController").phase == "ready" or not left:
            prop("jobController").startAll()
            wait_done()
        else:
            QTimer.singleShot(100, lambda: wait_ready(left - 1))
    if "zh" in steps:
        prop("i18n").setMode("zh")
    if "jpg" in steps:
        prop("jobController").setDefaultFormat("image", "JPEG")
    if "walk" in steps:
        for _ in range(4):
            QMetaObject.invokeMethod(guide, "go", Q_ARG("QVariant", 1))
    if "back" in steps:
        # Return on a focused Back goes back; it must not continue.
        from PySide6.QtCore import Qt
        from PySide6.QtTest import QTest
        QMetaObject.invokeMethod(guide, "open", Q_ARG("QVariant", 3))
        for _ in range(12):
            QTest.keyClick(root, Qt.Key.Key_Tab)
            item = root.activeFocusItem()
            if item and item.property("text") == "Back":
                break
        QTest.keyClick(root, Qt.Key.Key_Return)
        out["page_after_back"] = guide.property("page")
        QTest.keyClick(root, Qt.Key.Key_Return)
        out["page_after_return"] = guide.property("page")
    if "samples" in steps:
        prop("welcomeGuide").trySamples()
        QMetaObject.invokeMethod(guide, "finish")
        wait_ready()
    else:
        QTimer.singleShot(400, finish)
original = wemute_app.WemuteApplication.exec
def patched(*args):
    QTimer.singleShot(1200, run)
    return original()
wemute_app.WemuteApplication.exec = staticmethod(patched)
raise SystemExit(wemute_app.main(sys.argv[2:]))
"""


def launch(tmp_path: Path, steps: str, *arguments: str) -> dict:
    env = dict(
        os.environ,
        QT_QPA_PLATFORM="offscreen",
        WEMUTE_DATA_DIR=str(tmp_path / "data"),
        WEMUTE_CACHE_DIR=str(tmp_path / "cache"),
    )
    result = subprocess.run(
        [sys.executable, "-c", DRIVER, steps, *arguments], env=env, capture_output=True, text=True, timeout=90
    )
    line = next((line for line in result.stdout.splitlines() if line.startswith("RESULT")), None)
    assert line, result.stdout + result.stderr
    # Only what happened while the window was up; teardown clears the context objects.
    running, marker, _ = result.stderr.partition("QUITTING")
    assert marker and "ReferenceError" not in running and "TypeError" not in running, running
    return json.loads(line[6:])


def test_new_people_see_it_until_done_and_others_never() -> None:
    assert first_state("", used_before=False) == "pending"
    assert first_state("", used_before=True) == "done"
    assert first_state("pending", used_before=True) == "pending"
    assert first_state("done", used_before=False) == "done"


def test_postponed_guide_comes_back_and_a_finished_one_does_not() -> None:
    saved: list[str] = []
    guide = WelcomeController("", saved.append, lambda _paths: None, Path("/nonexistent"), used_before=False)
    assert guide.pending and saved == ["pending"]
    guide.postpone()
    assert not guide.pending and saved == ["pending"]
    guide.finish()
    assert saved == ["pending", "done"]


def test_start_checks_and_screenshots_never_show_or_record_it() -> None:
    saved: list[str] = []
    guide = WelcomeController(
        "", saved.append, lambda _paths: None, Path("/nonexistent"), used_before=False, remember=False
    )
    guide.finish()
    assert not guide.pending and saved == []


def test_state_survives_a_settings_reset_and_ignores_junk(tmp_path: Path) -> None:
    settings = AppSettings(PreferenceStore(tmp_path / "settings.json"), lambda _mode: None)
    settings.set_welcome("done")
    settings.reset()
    assert PreferenceStore(tmp_path / "settings.json").load().welcome == "done"
    assert Preferences.from_dict({"welcome": 3}).welcome == ""


def test_samples_are_fresh_copies(tmp_path: Path) -> None:
    target = tmp_path / "samples"
    first = copy_samples(target)
    (target / "Cat.jpg").write_bytes(b"old result")
    assert copy_samples(target) == first and len(first) == 3
    assert sorted(path.name for path in target.iterdir()) == ["Cat.heic", "Fjord.heic", "Oranges.heic"]
    assert SAMPLE_ROOT.is_dir()


def test_every_welcome_text_exists_in_both_languages() -> None:
    keys = {key for key in TRANSLATIONS["en"] if key.startswith("welcome_")}
    assert keys == {key for key in TRANSLATIONS["zh"] if key.startswith("welcome_")}


@pytest.mark.skipif(sys.platform != "darwin", reason="the app runs on macOS")
def test_first_launch_to_first_conversion(tmp_path: Path) -> None:
    first = launch(tmp_path, "zh,jpg,samples", "--language", "en")
    assert first["shown_at_launch"] and not first["shown_at_end"]
    assert first["language"] == "zh"
    assert first["phase"] == "done" and first["succeeded"] == 3
    results = sorted(path.name for path in (tmp_path / "cache" / "samples").glob("*.jpg"))
    assert results == ["Cat.jpg", "Fjord.jpg", "Oranges.jpg"]
    # The choice made in the guide is kept, and the guide does not come back.
    second = launch(tmp_path, "")
    assert not second["shown_at_launch"] and second["language_before"] == "zh" and second["files"] == 0


@pytest.mark.skipif(sys.platform != "darwin", reason="the app runs on macOS")
def test_walking_through_ends_it_and_opening_a_file_postpones_it(tmp_path: Path) -> None:
    sample = copy_samples(tmp_path / "photos")[0]
    opened = launch(tmp_path, "", sample)
    assert not opened["shown_at_launch"] and opened["files"] == 1
    walked = launch(tmp_path, "walk")
    assert walked["shown_at_launch"] and not walked["shown_at_end"]
    assert not launch(tmp_path, "")["shown_at_launch"]


@pytest.mark.skipif(sys.platform != "darwin", reason="the app runs on macOS")
def test_return_presses_the_focused_button_else_continues(tmp_path: Path) -> None:
    result = launch(tmp_path, "back", "--language", "en")
    assert result["page_after_back"] == 2 and result["page_after_return"] == 3
