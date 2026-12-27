from __future__ import annotations

import importlib.util
import re
from pathlib import Path

from wemute.update_feeds import CHINA_FEEDS, MS_RELEASES, R2_RELEASES, appcast_is_usable

ROOT = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location("mirror_modelscope", ROOT / "tools" / "mirror_modelscope.py")
mirror = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(mirror)

# The appcast attached to the v0.9.1 release, as package-macos.sh made it.
APPCAST = (ROOT / "tests" / "fixtures" / "appcast-0.9.1.xml").read_text(encoding="utf-8")
REPO = "realAllenSong/wemute"
SIGNATURE = re.compile(r'sparkle:edSignature="([^"]+)"')


def everything(tag: str, name: str, length: int | None) -> bool:
    return True


def test_modelscope_appcast_moves_only_the_download_urls() -> None:
    out = mirror.rewrite_appcast(APPCAST, REPO, MS_RELEASES, everything, "v0.9.1")
    assert out is not None
    assert "github.com/realAllenSong/wemute/releases/download" not in out
    assert f'url="{MS_RELEASES}/v0.9.1/Wemute-0.9.1-macos-arm64.zip"' in out
    # Signatures, lengths, versions and the namespaced tags Sparkle reads are untouched.
    assert SIGNATURE.findall(out) == SIGNATURE.findall(APPCAST)
    assert re.sub(r'url="[^"]+"', "", out) == re.sub(r'url="[^"]+"', "", APPCAST)
    assert appcast_is_usable(out.encode(), CHINA_FEEDS[0].downloads)


def test_r2_appcast() -> None:
    out = mirror.rewrite_appcast(APPCAST, REPO, R2_RELEASES + "/", everything, "v0.9.1")
    assert f'url="{R2_RELEASES}/v0.9.1/Wemute-0.9.1-macos-arm64.zip"' in out
    assert appcast_is_usable(out.encode(), CHINA_FEEDS[1].downloads)


def test_items_missing_on_the_mirror_are_dropped() -> None:
    seen: list[tuple[str, str, int | None]] = []

    def only_latest(tag: str, name: str, length: int | None) -> bool:
        seen.append((tag, name, length))
        return tag == "v0.9.1"

    out = mirror.rewrite_appcast(APPCAST, REPO, MS_RELEASES, only_latest, "v0.9.1")
    assert seen[0] == ("v0.9.1", "Wemute-0.9.1-macos-arm64.zip", 230204564)
    assert out.count("<item>") == 1 and "<sparkle:version>0.9.1<" in out
    assert "0.9.0" not in out and "0.8.0" not in out
    assert out.rstrip().endswith("</rss>")
    assert appcast_is_usable(out.encode(), CHINA_FEEDS[0].downloads)


def test_no_appcast_without_the_newest_release() -> None:
    assert mirror.rewrite_appcast(APPCAST, REPO, MS_RELEASES, lambda t, n, l: t != "v0.9.1", "v0.9.1") is None
    assert mirror.rewrite_appcast(APPCAST, REPO, MS_RELEASES, lambda t, n, l: False, "v0.9.1") is None


def test_wrong_length_or_foreign_urls_are_not_trusted() -> None:
    foreign = APPCAST.replace(
        "https://github.com/realAllenSong/wemute/releases/download/v0.9.1/",
        "https://example.com/v0.9.1/",
    )
    assert mirror.rewrite_appcast(foreign, REPO, MS_RELEASES, everything, "v0.9.1") is None
