"""Which Sparkle feed (appcast) the app reads, by region.

Outside mainland China nothing changes: Sparkle reads the feed in Info.plist
(``SUFeedURL``, the appcast on GitHub Releases).

In mainland China (by the Mac's time zone, or ``WEMUTE_REGION=cn``) GitHub is often
slow, so the app reads copies of the same appcast that ``tools/mirror_modelscope.py``
publishes to ModelScope, whose CDN is inside China:

1. ``appcast.xml`` on ModelScope, with every download on ModelScope;
2. ``appcast-r2.xml`` on ModelScope, with every download on dl.entropinia.com (R2);
3. the Info.plist feed (GitHub), the behaviour before mirrors existed.

The copies keep every item's ``sparkle:edSignature`` untouched, and Sparkle checks each
download against the EdDSA key in Info.plist (``SUPublicEDKey``) whichever host served
it, so a mirror can make an update fail but cannot make the app install anything else.

A feed is used only if it answers quickly and parses as an appcast whose downloads are
all on that mirror and all signed. When a check through a feed fails (feed or download
unreachable, or a file that fails the signature check), the next feed is used.
"""
from __future__ import annotations

import os
import re
import threading
import urllib.request
from collections.abc import Callable, Mapping
from dataclasses import dataclass

MS_RELEASES = "https://modelscope.cn/models/oulasong/Wemute-Releases/resolve/master"
R2_RELEASES = "https://dl.entropinia.com/wemute"

# Mainland China time zones (IANA names macOS uses, plus old aliases).
CN_TIMEZONES = frozenset(
    {"Asia/Shanghai", "Asia/Chongqing", "Asia/Chungking", "Asia/Harbin", "Asia/Urumqi", "Asia/Kashgar", "PRC"}
)

PROBE_TIMEOUT = 5.0
USER_AGENT = "Wemute-Updater"

# Sparkle errors (SUErrors.h, domain SUSparkleErrorDomain) after which another mirror may help.
SPARKLE_ERROR_DOMAIN = "SUSparkleErrorDomain"
_FAIL_OVER_CODES = frozenset(
    {
        1000,  # SUAppcastParseError
        1002,  # SUAppcastError (the feed could not be fetched)
        2001,  # SUDownloadError
        3000,  # SUUnarchivingError (a truncated or damaged download)
        3001,  # SUSignatureError (bytes that are not the signed release)
        3002,  # SUValidationError
    }
)


@dataclass(frozen=True)
class Feed:
    url: str
    downloads: str  # every enclosure in this feed must start with this


CHINA_FEEDS: tuple[Feed, ...] = (
    Feed(f"{MS_RELEASES}/appcast.xml", f"{MS_RELEASES}/"),
    Feed(f"{MS_RELEASES}/appcast-r2.xml", f"{R2_RELEASES}/"),
)


def system_timezone() -> str:
    """IANA name of the Mac's time zone, e.g. "Asia/Shanghai" ("" if unknown)."""
    try:
        target = os.readlink("/etc/localtime")
    except OSError:
        return os.environ.get("TZ", "")
    return target.split("zoneinfo/", 1)[-1] if "zoneinfo/" in target else ""


def in_mainland_china(env: Mapping[str, str] | None = None, timezone: str | None = None) -> bool:
    """WEMUTE_REGION=cn|global overrides; otherwise the time zone decides."""
    env = os.environ if env is None else env
    forced = env.get("WEMUTE_REGION", "").strip().lower()
    if forced in ("cn", "china"):
        return True
    if forced in ("global", "intl"):
        return False
    return (system_timezone() if timezone is None else timezone) in CN_TIMEZONES


_ITEM = re.compile(rb"<item\b.*?</item>", re.S)
_ENCLOSURE = re.compile(rb"<enclosure\b[^>]*>", re.S)
_URL = re.compile(rb"""\burl\s*=\s*["']([^"']+)["']""")
_SIGNATURE = re.compile(rb"""\bsparkle:edSignature\s*=\s*["'][A-Za-z0-9+/=]{40,}["']""")


def appcast_is_usable(xml: bytes, downloads: str) -> bool:
    """An RSS appcast with at least one item, every download under ``downloads`` and signed."""
    if b"<rss" not in xml[:2048] or b"</rss>" not in xml:
        return False
    items = _ITEM.findall(xml)
    if not items:
        return False
    prefix = downloads.encode()
    for item in items:
        enclosures = _ENCLOSURE.findall(item)
        if len(enclosures) != 1:
            return False
        url = _URL.search(enclosures[0])
        if not url or not url.group(1).startswith(prefix) or not _SIGNATURE.search(enclosures[0]):
            return False
    return True


def fetch(url: str, timeout: float = PROBE_TIMEOUT) -> bytes:
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, "Cache-Control": "no-cache"})
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return response.read(1 << 20)


def should_fail_over(domain: str, code: int) -> bool:
    """Whether an aborted check is the mirror's fault (so the next feed may work)."""
    if domain == "NSURLErrorDomain":
        return code != -999  # NSURLErrorCancelled
    return domain == SPARKLE_ERROR_DOMAIN and code in _FAIL_OVER_CODES


class FeedChooser:
    """The feed Sparkle should read now; ``None`` means the one in Info.plist."""

    def __init__(self, feeds: tuple[Feed, ...] = (), fetcher: Callable[[str], bytes] = fetch) -> None:
        self._feeds = feeds
        self._fetch = fetcher
        self._index = 0
        self._lock = threading.Lock()  # the probe thread and Sparkle's callbacks both move it

    @classmethod
    def for_this_mac(cls, env: Mapping[str, str] | None = None, timezone: str | None = None) -> FeedChooser:
        env = os.environ if env is None else env
        # Testing an update end to end (a local, EdDSA-signed appcast): this feed only.
        # Sparkle still checks every download against SUPublicEDKey.
        override = env.get("WEMUTE_UPDATE_FEED", "").strip()
        if override.startswith(("https://", "http://127.0.0.1", "http://localhost")):
            return cls((Feed(override, override.rsplit("/", 1)[0] + "/"),))
        return cls(CHINA_FEEDS if in_mainland_china(env, timezone) else ())

    @property
    def active(self) -> bool:
        """False outside mainland China: Sparkle is left exactly as configured."""
        return bool(self._feeds)

    def current(self) -> str | None:
        with self._lock:
            return self._feeds[self._index].url if self._index < len(self._feeds) else None

    def probe(self) -> str | None:
        """From the current feed on, keep the first that answers with a usable appcast."""
        while True:
            with self._lock:
                index = self._index
            if index >= len(self._feeds):
                return None
            feed = self._feeds[index]
            try:
                if appcast_is_usable(self._fetch(feed.url), feed.downloads):
                    return feed.url
            except Exception as error:  # noqa: BLE001 - any failure means "try the next one"
                print(f"[Updater] {feed.url.split('/')[2]} feed unavailable: {error}")
            with self._lock:
                if self._index == index:  # unless a failed check already moved on
                    self._index += 1

    def fail_over(self, domain: str, code: int) -> bool:
        """Move to the next feed after a failure it could fix; True if the feed changed."""
        if not should_fail_over(domain, code):
            return False
        with self._lock:
            if self._index >= len(self._feeds):
                return False
            self._index += 1
            return True
