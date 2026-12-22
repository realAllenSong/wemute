from __future__ import annotations

import ctypes
import os
import platform
import threading
import time
from pathlib import Path

import pytest
from PySide6.QtCore import QCoreApplication

from wemute import rollback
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


class _Descriptor(ctypes.Structure):
    _fields_ = [("reserved", ctypes.c_ulong), ("size", ctypes.c_ulong)]


class _Block(ctypes.Structure):
    _fields_ = [
        ("isa", ctypes.c_void_p),
        ("flags", ctypes.c_int),
        ("reserved", ctypes.c_int),
        ("invoke", ctypes.c_void_p),
        ("descriptor", ctypes.c_void_p),
    ]


_DISPLAY_IMP_TYPE = ctypes.CFUNCTYPE(ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p)


@pytest.mark.skipif(platform.system() != "Darwin" or _sparkle_binary() is None, reason="needs Sparkle.framework")
def test_downloaded_update_waits_for_restart_and_never_restarts_while_busy(tmp_path: Path, monkeypatch) -> None:
    """Sparkle hands over an update ready to install: Wemute shows 「重启以更新」, refuses while
    files are converting, and on click runs Sparkle's own immediate-install block."""
    QCoreApplication.instance() or QCoreApplication([])
    monkeypatch.setattr(rollback, "STATE_DIR", tmp_path)
    ctypes.CDLL(str(_sparkle_binary()), mode=ctypes.RTLD_GLOBAL)
    updater = SparkleUpdater.__new__(SparkleUpdater)
    SparkleUpdater.__init__(updater, FeedChooser(()))  # outside China
    updater._load_objc()
    assert updater._create_controller() is True
    assert updater._started is True and updater._delegate  # the delegate is always there now
    sparkle = updater._send(updater._controller, b"updater")
    assert updater._send(sparkle, b"automaticallyDownloadsUpdates", restype=ctypes.c_bool) is True
    assert updater._send(sparkle, b"automaticallyChecksForUpdates", restype=ctypes.c_bool) is True
    assert updater._send(sparkle, b"feedURL") == 0  # nil from the delegate: Info.plist's feed

    # A stand-in for SUAppcastItem: only displayVersionString is asked.
    version = updater._ns_string("0.9.9")
    display = _DISPLAY_IMP_TYPE(lambda _self, _sel: version)
    objc = updater._objc
    objc.objc_allocateClassPair.argtypes = [ctypes.c_void_p, ctypes.c_char_p, ctypes.c_size_t]
    objc.objc_allocateClassPair.restype = ctypes.c_void_p
    objc.class_addMethod.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_char_p]
    objc.class_addMethod.restype = ctypes.c_bool
    objc.objc_registerClassPair.argtypes = [ctypes.c_void_p]
    objc.objc_registerClassPair.restype = None
    item_class = objc.objc_getClass(b"WemuteTestAppcastItem") or objc.objc_allocateClassPair(
        objc.objc_getClass(b"NSObject"), b"WemuteTestAppcastItem", 0
    )
    objc.class_addMethod(item_class, updater._selector(b"displayVersionString"), ctypes.cast(display, ctypes.c_void_p), b"@@:")
    objc.objc_registerClassPair(item_class)
    item = updater._send(updater._send(item_class, b"alloc"), b"init")

    # A global block (no captures), as Sparkle's would be after _Block_copy.
    installs: list[int] = []
    invoke = ctypes.CFUNCTYPE(None, ctypes.c_void_p)(lambda _block: installs.append(1))
    descriptor = _Descriptor(0, ctypes.sizeof(_Block))
    libsystem = ctypes.CDLL("/usr/lib/libSystem.B.dylib")
    block = _Block(
        ctypes.addressof(ctypes.c_void_p.in_dll(libsystem, "_NSConcreteGlobalBlock")),
        1 << 28,  # BLOCK_IS_GLOBAL
        0,
        ctypes.cast(invoke, ctypes.c_void_p),
        ctypes.addressof(descriptor),
    )

    handled = updater._send(
        updater._delegate,
        b"updater:willInstallUpdateOnQuit:immediateInstallationBlock:",
        sparkle,
        item,
        ctypes.addressof(block),
        argtypes=(ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p),
        restype=ctypes.c_bool,
    )
    assert handled is True  # Wemute shows its own button, no Sparkle alert
    assert updater.readyVersion == "0.9.9"

    busy = [True]
    updater.set_busy_check(lambda: busy[0])
    assert updater.restartToUpdate() is False and installs == []
    busy[0] = False
    assert updater.restartToUpdate() is True and installs == [1]
    assert updater.restarting is True
    assert updater.restartToUpdate() is False and installs == [1]  # once

    # No background check runs once an update is waiting.
    updater._check_in_background()
    assert updater._send(sparkle, b"sessionInProgress", restype=ctypes.c_bool) is False

    # A version that was put back because it did not open is passed over (wemute.rollback).
    error = ctypes.c_void_p(0)

    def proceed() -> bool:
        return updater._send(
            updater._delegate,
            b"updater:shouldProceedWithUpdate:updateCheck:error:",
            sparkle,
            item,
            2,  # SPUUpdateCheckUpdatesInBackground
            ctypes.addressof(error),
            argtypes=(ctypes.c_void_p, ctypes.c_void_p, ctypes.c_long, ctypes.c_void_p),
            restype=ctypes.c_bool,
        )

    assert proceed() is True and not error.value
    (tmp_path / "skipped-versions").write_text("0.9.8\n0.9.9\n")
    assert proceed() is False and error.value
    assert updater._error_details(error.value) == ("Wemute", 1)
    updater.shutdown()


def test_qa_ready_state_never_installs() -> None:
    updater = SparkleUpdater()
    updater.simulate_ready("0.9.9")
    assert updater.readyVersion == "0.9.9"
    assert updater.restartToUpdate() is False
    updater.shutdown()
