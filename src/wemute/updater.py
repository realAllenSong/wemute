from __future__ import annotations

import ctypes
import os
import platform
import plistlib
import sys
import threading
from collections.abc import Callable
from pathlib import Path

from PySide6.QtCore import Property, QObject, Qt, QTimer, Signal, Slot

from wemute import __version__, rollback
from wemute.update_feeds import FeedChooser

# Delegate instances (by pointer) -> their SparkleUpdater, for the Objective-C callbacks.
_OWNERS: dict[int, SparkleUpdater] = {}
_DELEGATE_CLASS_NAME = b"WemuteSparkleFeedDelegate"

_FEED_IMP_TYPE = ctypes.CFUNCTYPE(ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p)
_ABORT_IMP_TYPE = ctypes.CFUNCTYPE(None, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p)
_INSTALL_IMP_TYPE = ctypes.CFUNCTYPE(
    ctypes.c_bool, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p
)
_PROCEED_IMP_TYPE = ctypes.CFUNCTYPE(
    ctypes.c_bool, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_long, ctypes.c_void_p
)

# A quiet check this long after launch, then every few hours while Wemute stays open (as ASMO does).
FIRST_CHECK_MS = 8_000
CHECK_EVERY_MS = 4 * 60 * 60 * 1000
# Sparkle checks by itself at launch when its own interval has passed; a second check
# right after would download the same update twice.
RECENT_CHECK_S = 10 * 60

_blocks: ctypes.CDLL | None = None


def _block_runtime() -> ctypes.CDLL:
    global _blocks
    if _blocks is None:
        _blocks = ctypes.CDLL("/usr/lib/libSystem.B.dylib")
        _blocks._Block_copy.argtypes = [ctypes.c_void_p]
        _blocks._Block_copy.restype = ctypes.c_void_p
        _blocks._Block_release.argtypes = [ctypes.c_void_p]
        _blocks._Block_release.restype = None
    return _blocks


def _call_block(block: int) -> None:
    """Runs a ``void (^)(void)`` block: its function pointer sits after isa, flags and reserved."""
    invoke = ctypes.c_void_p.from_address(block + 16).value
    ctypes.CFUNCTYPE(None, ctypes.c_void_p)(invoke)(block)


def _feed_url_string(delegate: int, _selector: int, _updater: int) -> int | None:
    """-[SPUUpdaterDelegate feedURLStringForUpdater:]; nil keeps the Info.plist feed."""
    owner = _OWNERS.get(int(delegate or 0))
    try:
        return owner._feed_url_string() if owner else None
    except Exception as error:  # noqa: BLE001 - never raise into Objective-C
        print(f"[Updater] feed URL callback failed: {error}")
        return None


def _did_abort(delegate: int, _selector: int, _updater: int, error: int) -> None:
    """-[SPUUpdaterDelegate updater:didAbortWithError:]"""
    owner = _OWNERS.get(int(delegate or 0))
    try:
        if owner:
            owner._did_abort(int(error or 0))
    except Exception as failure:  # noqa: BLE001 - never raise into Objective-C
        print(f"[Updater] abort callback failed: {failure}")


def _will_install_on_quit(delegate: int, _selector: int, _updater: int, item: int, block: int) -> bool:
    """-[SPUUpdaterDelegate updater:willInstallUpdateOnQuit:immediateInstallationBlock:]

    The update is downloaded and checked; YES: Wemute shows 「重启以更新」 instead of Sparkle's
    alert (it still installs when Wemute quits)."""
    owner = _OWNERS.get(int(delegate or 0))
    try:
        return owner._will_install_on_quit(int(item or 0), int(block or 0)) if owner else False
    except Exception as error:  # noqa: BLE001 - never raise into Objective-C
        print(f"[Updater] install-on-quit callback failed: {error}")
        return False


def _should_proceed(delegate: int, _selector: int, _updater: int, item: int, _check: int, error: int) -> bool:
    """-[SPUUpdaterDelegate updater:shouldProceedWithUpdate:updateCheck:error:]

    NO for a version that did not open on this Mac and was put back (wemute.rollback)."""
    owner = _OWNERS.get(int(delegate or 0))
    try:
        return owner._should_proceed(int(item or 0), int(error or 0)) if owner else True
    except Exception as failure:  # noqa: BLE001 - never raise into Objective-C
        print(f"[Updater] proceed callback failed: {failure}")
        return True


_FEED_IMP = _FEED_IMP_TYPE(_feed_url_string)
_PROCEED_IMP = _PROCEED_IMP_TYPE(_should_proceed)
_ABORT_IMP = _ABORT_IMP_TYPE(_did_abort)
_INSTALL_IMP = _INSTALL_IMP_TYPE(_will_install_on_quit)


class SparkleUpdater(QObject):
    """Small Objective-C bridge to Sparkle without a PyObjC runtime dependency.

    Updates the way ASMO does: a quiet check 8 s after launch and every 4 hours, the new
    version downloaded and checked (EdDSA) in the background, then a small 「重启以更新」
    in the title bar. Clicked, it installs and reopens at once; not clicked, it installs
    when Wemute quits. No "update now?" alert. Never while files are converting.

    Outside mainland China Sparkle reads the feed in Info.plist. In mainland China
    (wemute.update_feeds) the delegate hands Sparkle the ModelScope copy of the appcast
    first; the updater starts once a quick probe has picked a feed that answers.
    """

    _probed = Signal()
    stateChanged = Signal()

    def __init__(self, feeds: FeedChooser | None = None, *, enabled: bool = True) -> None:
        super().__init__()
        self._controller: int | None = None
        self._delegate: int | None = None
        self._framework: ctypes.CDLL | None = None
        self._objc: ctypes.CDLL | None = None
        self._messages: dict[tuple, object] = {}
        self._strings: dict[str, int] = {}
        self._feeds = feeds if feeds is not None else FeedChooser.for_this_mac()
        self._started = False
        self._check_pending = False
        self._ready_version = ""
        self._install_block: int | None = None
        self._restarting = False
        self._busy: Callable[[], bool] = lambda: False
        self._keeping: threading.Thread | None = None
        self._watching = False
        self._probed.connect(self._start_after_probe, Qt.ConnectionType.QueuedConnection)
        self._timer = QTimer(self)
        self._timer.setInterval(CHECK_EVERY_MS)
        self._timer.timeout.connect(self._check_in_background)
        self._available = self._start() if enabled else False

    @staticmethod
    def _contents_root() -> Path | None:
        if not getattr(sys, "frozen", False):
            return None
        executable = Path(sys.executable).resolve()
        if executable.parent.name != "MacOS":
            return None
        return executable.parent.parent

    def _start(self) -> bool:
        if platform.system() != "Darwin":
            return False
        contents = self._contents_root()
        if contents is None:
            return False
        info_path = contents / "Info.plist"
        framework_binary = contents / "Frameworks" / "Sparkle.framework" / "Versions" / "B" / "Sparkle"
        try:
            with info_path.open("rb") as stream:
                info = plistlib.load(stream)
            if not info.get("SUFeedURL") or not info.get("SUPublicEDKey"):
                return False
            self._framework = ctypes.CDLL(str(framework_binary), mode=ctypes.RTLD_GLOBAL)
            self._load_objc()
            return self._create_controller()
        except (OSError, ValueError, plistlib.InvalidFileException):
            self._controller = None
            return False

    def _load_objc(self) -> None:
        self._objc = ctypes.CDLL("/usr/lib/libobjc.A.dylib")
        self._objc.objc_getClass.argtypes = [ctypes.c_char_p]
        self._objc.objc_getClass.restype = ctypes.c_void_p
        self._objc.sel_registerName.argtypes = [ctypes.c_char_p]
        self._objc.sel_registerName.restype = ctypes.c_void_p

    def _create_controller(self) -> bool:
        assert self._objc is not None
        controller_class = self._objc.objc_getClass(b"SPUStandardUpdaterController")
        if not controller_class:
            return False
        delegate = self._create_delegate()
        allocated = self._send(controller_class, b"alloc")
        # Outside mainland China it starts at once; in mainland China after the feed probe.
        self._controller = self._send(
            allocated,
            b"initWithStartingUpdater:updaterDelegate:userDriverDelegate:",
            not self._feeds.active,
            delegate,
            None,
            argtypes=(ctypes.c_bool, ctypes.c_void_p, ctypes.c_void_p),
        )
        if not self._controller:
            self._drop_delegate()
            return False
        if self._feeds.active:
            threading.Thread(target=self._probe, name="wemute-update-feed", daemon=True).start()
        else:
            self._on_started()
        return True

    def _on_started(self) -> None:
        """Updates download and install by themselves; checks are quiet and regular."""
        self._started = True
        updater = self._send(self._controller, b"updater") if self._controller else 0
        if updater:
            self._send(updater, b"setAutomaticallyChecksForUpdates:", True, argtypes=(ctypes.c_bool,), restype=None)
            self._send(updater, b"setAutomaticallyDownloadsUpdates:", True, argtypes=(ctypes.c_bool,), restype=None)
        QTimer.singleShot(FIRST_CHECK_MS, self._check_in_background)
        self._timer.start()

    # Objective-C plumbing -------------------------------------------------------------

    def _selector(self, name: bytes) -> int:
        assert self._objc is not None
        return int(self._objc.sel_registerName(name))

    def _send(self, receiver: int, selector: bytes, *args, argtypes: tuple = (), restype=ctypes.c_void_p):
        """objc_msgSend through a prototype per signature (safe if Sparkle calls back meanwhile)."""
        assert self._objc is not None
        key = (restype, argtypes)
        function = self._messages.get(key)
        if function is None:
            prototype = ctypes.CFUNCTYPE(restype, ctypes.c_void_p, ctypes.c_void_p, *argtypes)
            function = prototype(ctypes.cast(self._objc.objc_msgSend, ctypes.c_void_p).value)
            self._messages[key] = function
        result = function(receiver, self._selector(selector), *args)
        return int(result or 0) if restype is ctypes.c_void_p else result

    def _delegate_class(self) -> int:
        assert self._objc is not None
        existing = self._objc.objc_getClass(_DELEGATE_CLASS_NAME)
        if existing:
            return int(existing)
        objc = self._objc
        objc.objc_allocateClassPair.argtypes = [ctypes.c_void_p, ctypes.c_char_p, ctypes.c_size_t]
        objc.objc_allocateClassPair.restype = ctypes.c_void_p
        objc.class_addMethod.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_char_p]
        objc.class_addMethod.restype = ctypes.c_bool
        objc.objc_registerClassPair.argtypes = [ctypes.c_void_p]
        objc.objc_registerClassPair.restype = None
        new_class = objc.objc_allocateClassPair(objc.objc_getClass(b"NSObject"), _DELEGATE_CLASS_NAME, 0)
        if not new_class:
            return 0
        objc.class_addMethod(
            new_class, self._selector(b"feedURLStringForUpdater:"), ctypes.cast(_FEED_IMP, ctypes.c_void_p), b"@@:@"
        )
        objc.class_addMethod(
            new_class, self._selector(b"updater:didAbortWithError:"), ctypes.cast(_ABORT_IMP, ctypes.c_void_p), b"v@:@@"
        )
        objc.class_addMethod(
            new_class,
            self._selector(b"updater:willInstallUpdateOnQuit:immediateInstallationBlock:"),
            ctypes.cast(_INSTALL_IMP, ctypes.c_void_p),
            b"B@:@@@?",
        )
        objc.class_addMethod(
            new_class,
            self._selector(b"updater:shouldProceedWithUpdate:updateCheck:error:"),
            ctypes.cast(_PROCEED_IMP, ctypes.c_void_p),
            b"B@:@@q^@",
        )
        objc.objc_registerClassPair(new_class)
        return int(new_class)

    def _create_delegate(self) -> int | None:
        delegate_class = self._delegate_class()
        if not delegate_class:
            return None
        delegate = self._send(self._send(delegate_class, b"alloc"), b"init")
        if not delegate:
            return None
        # Sparkle holds its delegate weakly; this reference keeps it alive.
        self._delegate = delegate
        _OWNERS[delegate] = self
        return delegate

    def _drop_delegate(self) -> None:
        if self._delegate:
            _OWNERS.pop(self._delegate, None)
            self._send(self._delegate, b"release", restype=None)
            self._delegate = None

    def _ns_string(self, text: str) -> int:
        """A retained NSString kept for the life of this object (Sparkle copies it)."""
        cached = self._strings.get(text)
        if cached:
            return cached
        assert self._objc is not None
        allocated = self._send(self._objc.objc_getClass(b"NSString"), b"alloc")
        string = self._send(allocated, b"initWithUTF8String:", text.encode(), argtypes=(ctypes.c_char_p,))
        self._strings[text] = string
        return string

    def _error_details(self, error: int) -> tuple[str, int]:
        if not error:
            return "", 0
        domain = self._send(error, b"domain")
        name = self._send(domain, b"UTF8String", restype=ctypes.c_char_p) if domain else b""
        code = self._send(error, b"code", restype=ctypes.c_long)
        return (name or b"").decode("utf-8", "replace"), int(code)

    # Feed choice (mainland China only) -------------------------------------------------

    def _feed_url_string(self) -> int | None:
        url = self._feeds.current()
        return self._ns_string(url) if url else None

    def _probe(self) -> None:
        try:
            chosen = self._feeds.probe()
            print(f"[Updater] update feed: {chosen or 'Info.plist (GitHub)'}")
        finally:
            self._probed.emit()

    @Slot()
    def _start_after_probe(self) -> None:
        if not self._controller or self._started:
            return
        self._send(self._controller, b"startUpdater", restype=None)
        self._on_started()
        if self._check_pending:
            self._check_pending = False
            self.checkForUpdates()

    def _did_abort(self, error: int) -> None:
        domain, code = self._error_details(error)
        if not self._feeds.fail_over(domain, code):
            return
        print(f"[Updater] {domain} {code}; next feed: {self._feeds.current() or 'Info.plist (GitHub)'}")
        # Try the next source once the failed session has wound down.
        QTimer.singleShot(2000, lambda: self._check_in_background(force=True))

    def _check_in_background(self, force: bool = False) -> None:
        if not self._controller or not self._started or self._ready_version:
            return
        updater = self._send(self._controller, b"updater")
        if not updater or self._send(updater, b"sessionInProgress", restype=ctypes.c_bool):
            return
        if not force and self._checked_recently(updater):
            return
        self._send(updater, b"checkForUpdatesInBackground", restype=None)

    def _checked_recently(self, updater: int) -> bool:
        last = self._send(updater, b"lastUpdateCheckDate")
        if not last:
            return False
        age = -self._send(last, b"timeIntervalSinceNow", restype=ctypes.c_double)
        return 0 <= age < RECENT_CHECK_S

    # Restart to Update -----------------------------------------------------------------

    def _item_version(self, item: int) -> str:
        if not item:
            return ""
        text = self._send(item, b"displayVersionString")
        raw = self._send(text, b"UTF8String", restype=ctypes.c_char_p) if text else b""
        return (raw or b"").decode("utf-8", "replace")

    def _should_proceed(self, item: int, error: int) -> bool:
        version = self._item_version(item)
        if not version or version not in rollback.skipped_versions():
            return True
        print(f"[Updater] {version} did not open on this Mac before; waiting for a newer version")
        if error and self._objc:
            info = self._send(
                self._objc.objc_getClass(b"NSDictionary"),
                b"dictionaryWithObject:forKey:",
                self._ns_string(f"Wemute {version} did not open on this Mac; a newer version will be installed."),
                self._ns_string("NSLocalizedDescription"),
                argtypes=(ctypes.c_void_p, ctypes.c_void_p),
            )
            failure = self._send(
                self._objc.objc_getClass(b"NSError"),
                b"errorWithDomain:code:userInfo:",
                self._ns_string("Wemute"),
                1,
                info,
                argtypes=(ctypes.c_void_p, ctypes.c_long, ctypes.c_void_p),
            )
            ctypes.c_void_p.from_address(error).value = failure
        return False

    def _will_install_on_quit(self, item: int, block: int) -> bool:
        version = self._item_version(item)
        if self._install_block:
            _block_runtime()._Block_release(self._install_block)
            self._install_block = None
        if block:
            self._install_block = int(_block_runtime()._Block_copy(block) or 0) or None
        self._ready_version = version or "?"
        print(f"[Updater] {self._ready_version} downloaded; installs on restart or quit")
        self._keep_previous()
        self.stateChanged.emit()
        return True

    # Rollback (wemute.rollback) -------------------------------------------------------

    def _keep_previous(self) -> None:
        """Copies this version aside in the background, for the watcher to put back."""
        bundle = rollback.running_bundle()
        if bundle is None or (self._keeping and self._keeping.is_alive()):
            return
        self._keeping = threading.Thread(target=self._keep_and_watch, args=(bundle,), name="wemute-rollback", daemon=True)
        self._keeping.start()

    def _keep_and_watch(self, bundle: Path) -> None:
        if self._watching:
            return  # a newer update replaced the waiting one: the watcher already runs
        if rollback.keep_previous(bundle, __version__) and rollback.watch(bundle, __version__, os.getpid()):
            self._watching = True
        else:
            print("[Updater] no copy of this version to go back to; the update installs anyway")

    def set_busy_check(self, busy: Callable[[], bool]) -> None:
        """Whether files are converting (or models installing): no restart then."""
        self._busy = busy

    def simulate_ready(self, version: str) -> None:
        """QA screenshots: show 「重启以更新」 as if ``version`` were downloaded (never installs)."""
        self._ready_version = version
        self.stateChanged.emit()

    @Property(str, notify=stateChanged)
    def readyVersion(self) -> str:
        """The downloaded version waiting for a restart ("" when none)."""
        return self._ready_version

    @Property(bool, notify=stateChanged)
    def restarting(self) -> bool:
        return self._restarting

    @Slot(result=bool)
    def restartToUpdate(self) -> bool:
        """Installs the downloaded version and reopens Wemute, unless work is running."""
        if not self._ready_version or self._restarting or self._busy():
            return False
        if not self._install_block:
            return False  # a QA preview, or Sparkle took the update back
        self._restarting = True
        self.stateChanged.emit()
        if self._keeping:
            self._keeping.join(timeout=120)  # the copy to go back to is ready first
        rollback.mark_restarting()
        block, self._install_block = self._install_block, None
        _call_block(block)
        _block_runtime()._Block_release(block)
        return True

    # QML API ---------------------------------------------------------------------------

    @Property(bool, constant=True)
    def available(self) -> bool:
        return self._available

    @Slot()
    def checkForUpdates(self) -> None:
        if not self._controller or not self._objc:
            return
        if not self._started:
            self._check_pending = True  # runs as soon as the feed probe is done
            return
        self._send(self._controller, b"checkForUpdates:", None, argtypes=(ctypes.c_void_p,), restype=None)

    def shutdown(self) -> None:
        if not self._objc:
            return
        self._timer.stop()
        if self._install_block:
            _block_runtime()._Block_release(self._install_block)
            self._install_block = None
        if self._controller:
            self._send(self._controller, b"release", restype=None)
            self._controller = None
        self._drop_delegate()
        for string in self._strings.values():
            self._send(string, b"release", restype=None)
        self._strings.clear()
