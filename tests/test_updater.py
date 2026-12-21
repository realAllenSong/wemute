from __future__ import annotations

import ctypes
import os
import platform
import threading
import time
from pathlib import Path

import pytest
from PySide6.QtCore import QCoreApplication

from wemute.update_feeds import CHINA_FEEDS, MS_RELEASES, FeedChooser
from wemute.updater import SparkleUpdater


def test_sparkle_updater_stays_disabled_in_development_process() -> None:
    updater = SparkleUpdater()
    assert updater.available is False
    updater.checkForUpdates()  # a no-op, never an error
    updater.shutdown()


def _sparkle_binary() -> Path | None:
    candidates = [
        os.environ.get("WEMUTE_SPARKLE_FRAMEWORK", ""),
        str(Path(__file__).resolve().parents[1] / "build" / "runtime" / "sparkle" / "Sparkle.framework"),
    ]
    for candidate in candidates:
        binary = Path(candidate) / "Versions" / "B" / "Sparkle" if candidate else None
        if binary and binary.is_file():
            return binary
    return None


@pytest.mark.skipif(platform.system() != "Darwin" or _sparkle_binary() is None, reason="needs Sparkle.framework")
def test_china_feed_delegate_drives_real_sparkle() -> None:
    """The runtime-made delegate answers Sparkle's own calls (Sparkle 2.9 framework)."""
    app = QCoreApplication.instance() or QCoreApplication([])
    ctypes.CDLL(str(_sparkle_binary()), mode=ctypes.RTLD_GLOBAL)
    fetched: list[str] = []
    release_probe = threading.Event()

    def fetch(url: str) -> bytes:  # every feed unusable, once the test lets the probe run
        release_probe.wait(10)
        fetched.append(url)
        return b""

    feeds = FeedChooser(CHINA_FEEDS, fetch)

    updater = SparkleUpdater.__new__(SparkleUpdater)
    SparkleUpdater.__init__(updater, feeds)  # not a bundled app: stays unavailable
    updater._load_objc()
    assert updater._create_controller() is True
    assert updater._started is False  # waits for the probe

    sparkle = updater._send(updater._controller, b"updater")
    feed_url = updater._send(sparkle, b"feedURL")
    text = updater._send(updater._send(feed_url, b"absoluteString"), b"UTF8String", restype=ctypes.c_char_p)
    assert text.decode() == f"{MS_RELEASES}/appcast.xml"

    # Sparkle reports a failed appcast fetch: the delegate moves on to the next feed.
    error_class = updater._objc.objc_getClass(b"NSError")
    domain = updater._ns_string("SUSparkleErrorDomain")
    error = updater._send(
        error_class,
        b"errorWithDomain:code:userInfo:",
        domain,
        1002,
        None,
        argtypes=(ctypes.c_void_p, ctypes.c_long, ctypes.c_void_p),
    )
    updater._send(
        updater._delegate,
        b"updater:didAbortWithError:",
        sparkle,
        error,
        argtypes=(ctypes.c_void_p, ctypes.c_void_p),
        restype=None,
    )
    assert feeds.current() == f"{MS_RELEASES}/appcast-r2.xml"

    # "No update" is not the mirror's fault.
    no_update = updater._send(
        error_class,
        b"errorWithDomain:code:userInfo:",
        domain,
        1001,
        None,
        argtypes=(ctypes.c_void_p, ctypes.c_long, ctypes.c_void_p),
    )
    updater._send(
        updater._delegate,
        b"updater:didAbortWithError:",
        sparkle,
        no_update,
        argtypes=(ctypes.c_void_p, ctypes.c_void_p),
        restype=None,
    )
    assert feeds.current() == f"{MS_RELEASES}/appcast-r2.xml"

    # A check asked for before the probe finishes waits for it.
    updater.checkForUpdates()
    assert updater._check_pending is True

    release_probe.set()
    # The probe thread finishes (both mirrors unusable here) and hands over to the main thread.
    for _ in range(200):
        app.processEvents()
        if updater._started:
            break
        time.sleep(0.01)
    # The probe had started on ModelScope; it carries on from where the failed check left it.
    assert fetched == [f"{MS_RELEASES}/appcast.xml", f"{MS_RELEASES}/appcast-r2.xml"]
    assert feeds.current() is None
    # Delegate returns nil now: Sparkle falls back to Info.plist (none in this test process).
    assert updater._send(sparkle, b"feedURL") == 0
    updater.shutdown()
