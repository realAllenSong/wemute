from __future__ import annotations

import ctypes
import platform
import plistlib
import sys
import threading
from pathlib import Path

from PySide6.QtCore import Property, QObject, Qt, QTimer, Signal, Slot

from wemute.update_feeds import FeedChooser

# Delegate instances (by pointer) -> their SparkleUpdater, for the Objective-C callbacks.
_OWNERS: dict[int, SparkleUpdater] = {}
_DELEGATE_CLASS_NAME = b"WemuteSparkleFeedDelegate"

_FEED_IMP_TYPE = ctypes.CFUNCTYPE(ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p)
_ABORT_IMP_TYPE = ctypes.CFUNCTYPE(None, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p)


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


_FEED_IMP = _FEED_IMP_TYPE(_feed_url_string)
_ABORT_IMP = _ABORT_IMP_TYPE(_did_abort)


class SparkleUpdater(QObject):
    """Small Objective-C bridge to Sparkle without a PyObjC runtime dependency.

    Outside mainland China Sparkle runs exactly as configured in Info.plist. In mainland
    China (wemute.update_feeds) a delegate hands Sparkle the ModelScope copy of the
    appcast first; the updater starts once a quick probe has picked a feed that answers.
    """

    _probed = Signal()

    def __init__(self, feeds: FeedChooser | None = None) -> None:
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
        self._probed.connect(self._start_after_probe, Qt.ConnectionType.QueuedConnection)
        self._available = self._start()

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
        delegate = self._create_delegate() if self._feeds.active else None
        allocated = self._send(controller_class, b"alloc")
        # Outside mainland China: started at once with no delegate, as before.
        self._controller = self._send(
            allocated,
            b"initWithStartingUpdater:updaterDelegate:userDriverDelegate:",
            delegate is None,
            delegate,
            None,
            argtypes=(ctypes.c_bool, ctypes.c_void_p, ctypes.c_void_p),
        )
        if not self._controller:
            self._drop_delegate()
            return False
        if delegate is None:
            self._started = True
        else:
            threading.Thread(target=self._probe, name="wemute-update-feed", daemon=True).start()
        return True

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
        self._started = True
        if self._check_pending:
            self._check_pending = False
            self.checkForUpdates()

    def _did_abort(self, error: int) -> None:
        domain, code = self._error_details(error)
        if not self._feeds.fail_over(domain, code):
            return
        print(f"[Updater] {domain} {code}; next feed: {self._feeds.current() or 'Info.plist (GitHub)'}")
        # Try the next source once the failed session has wound down.
        QTimer.singleShot(2000, self._check_in_background)

    def _check_in_background(self) -> None:
        if not self._controller or not self._started:
            return
        updater = self._send(self._controller, b"updater")
        if updater and not self._send(updater, b"sessionInProgress", restype=ctypes.c_bool):
            self._send(updater, b"checkForUpdatesInBackground", restype=None)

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
        if self._controller:
            self._send(self._controller, b"release", restype=None)
            self._controller = None
        self._drop_delegate()
        for string in self._strings.values():
            self._send(string, b"release", restype=None)
        self._strings.clear()
