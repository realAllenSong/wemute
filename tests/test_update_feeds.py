from __future__ import annotations

import pytest

from wemute.update_feeds import (
    CHINA_FEEDS,
    MS_RELEASES,
    R2_RELEASES,
    FeedChooser,
    appcast_is_usable,
    in_mainland_china,
    should_fail_over,
)

SIG = 'sparkle:edSignature="B1i67Ui6lDTJHIyeEkgRUloAtsXQP0CBltbZzOOPN+00OLZ15WF+hzLUL8zMisiofP+rhTqIXFVhreMiAKvzAQ=="'


def appcast(*urls: str, signed: bool = True) -> bytes:
    items = "".join(
        f"<item><title>x</title><enclosure url=\"{url}\" length=\"1\" type=\"application/octet-stream\" "
        f"{SIG if signed else ''}/></item>"
        for url in urls
    )
    return (
        '<?xml version="1.0" standalone="yes"?>\n'
        '<rss xmlns:sparkle="http://www.andymatuschak.org/xml-namespaces/sparkle" version="2.0">'
        f"<channel><title>Wemute</title>{items}</channel></rss>"
    ).encode()


MS_ZIP = f"{MS_RELEASES}/v0.9.1/Wemute-0.9.1-macos-arm64.zip"
R2_ZIP = f"{R2_RELEASES}/v0.9.1/Wemute-0.9.1-macos-arm64.zip"
GH_ZIP = "https://github.com/realAllenSong/wemute/releases/download/v0.9.1/Wemute-0.9.1-macos-arm64.zip"


@pytest.mark.parametrize(
    ("env", "timezone", "expected"),
    [
        ({}, "Asia/Shanghai", True),
        ({}, "Asia/Urumqi", True),
        ({}, "PRC", True),
        ({}, "America/New_York", False),
        ({}, "Asia/Hong_Kong", False),
        ({}, "Asia/Taipei", False),
        ({}, "", False),
        ({"WEMUTE_REGION": "cn"}, "America/New_York", True),
        ({"WEMUTE_REGION": "China"}, "", True),
        ({"WEMUTE_REGION": "global"}, "Asia/Shanghai", False),
        ({"WEMUTE_REGION": "intl"}, "Asia/Shanghai", False),
        ({"WEMUTE_REGION": "bogus"}, "Asia/Shanghai", True),
    ],
)
def test_region(env: dict[str, str], timezone: str, expected: bool) -> None:
    assert in_mainland_china(env, timezone) is expected


def test_outside_china_sparkle_is_left_alone() -> None:
    chooser = FeedChooser.for_this_mac({}, "Europe/Berlin")
    assert chooser.active is False
    assert chooser.current() is None
    assert chooser.probe() is None
    assert chooser.fail_over("SUSparkleErrorDomain", 1002) is False


def test_china_order_is_modelscope_then_r2_then_info_plist() -> None:
    chooser = FeedChooser.for_this_mac({}, "Asia/Shanghai")
    assert chooser.active is True
    assert [feed.url for feed in CHINA_FEEDS] == [f"{MS_RELEASES}/appcast.xml", f"{MS_RELEASES}/appcast-r2.xml"]
    assert chooser.current() == f"{MS_RELEASES}/appcast.xml"
    assert chooser.fail_over("SUSparkleErrorDomain", 2001) is True
    assert chooser.current() == f"{MS_RELEASES}/appcast-r2.xml"
    assert chooser.fail_over("SUSparkleErrorDomain", 3001) is True
    assert chooser.current() is None  # Info.plist (GitHub)
    assert chooser.fail_over("SUSparkleErrorDomain", 2001) is False


def test_usable_appcast_needs_signed_downloads_on_its_own_mirror() -> None:
    assert appcast_is_usable(appcast(MS_ZIP), f"{MS_RELEASES}/")
    assert appcast_is_usable(appcast(R2_ZIP, R2_ZIP), f"{R2_RELEASES}/")
    assert not appcast_is_usable(appcast(MS_ZIP, GH_ZIP), f"{MS_RELEASES}/")  # mixed hosts
    assert not appcast_is_usable(appcast(MS_ZIP, signed=False), f"{MS_RELEASES}/")
    assert not appcast_is_usable(appcast(), f"{MS_RELEASES}/")  # no items
    assert not appcast_is_usable(b'{"Code":10990101007,"Success":false}', f"{MS_RELEASES}/")
    assert not appcast_is_usable(appcast(MS_ZIP)[:-40], f"{MS_RELEASES}/")  # truncated
    # A look-alike host is not the mirror.
    assert not appcast_is_usable(appcast("https://modelscope.cn.evil.example/x.zip"), f"{MS_RELEASES}/")


def test_probe_skips_feeds_that_fail_or_are_unusable() -> None:
    served = {
        f"{MS_RELEASES}/appcast.xml": OSError("timed out"),
        f"{MS_RELEASES}/appcast-r2.xml": appcast(R2_ZIP),
    }

    def fetch(url: str) -> bytes:
        value = served[url]
        if isinstance(value, Exception):
            raise value
        return value

    chooser = FeedChooser(CHINA_FEEDS, fetch)
    assert chooser.probe() == f"{MS_RELEASES}/appcast-r2.xml"
    assert chooser.current() == f"{MS_RELEASES}/appcast-r2.xml"

    served[f"{MS_RELEASES}/appcast-r2.xml"] = appcast(GH_ZIP)  # wrong host
    chooser = FeedChooser(CHINA_FEEDS, fetch)
    assert chooser.probe() is None
    assert chooser.current() is None


def test_probe_keeps_modelscope_when_it_answers() -> None:
    chooser = FeedChooser(CHINA_FEEDS, lambda url: appcast(MS_ZIP) if url.endswith("/appcast.xml") else b"")
    assert chooser.probe() == f"{MS_RELEASES}/appcast.xml"


@pytest.mark.parametrize(
    ("domain", "code", "expected"),
    [
        ("SUSparkleErrorDomain", 1000, True),
        ("SUSparkleErrorDomain", 1002, True),
        ("SUSparkleErrorDomain", 2001, True),
        ("SUSparkleErrorDomain", 3001, True),
        ("SUSparkleErrorDomain", 1001, False),  # no update: nothing to fix
        ("SUSparkleErrorDomain", 4007, False),  # user cancelled
        ("SUSparkleErrorDomain", 4005, False),  # installation error, not the download
        ("NSURLErrorDomain", -1001, True),
        ("NSURLErrorDomain", -999, False),
        ("SomethingElse", 2001, False),
    ],
)
def test_fail_over_only_for_errors_a_mirror_could_cause(domain: str, code: int, expected: bool) -> None:
    assert should_fail_over(domain, code) is expected


def test_update_feed_override_is_the_only_feed() -> None:
    chooser = FeedChooser.for_this_mac({"WEMUTE_UPDATE_FEED": "http://127.0.0.1:8765/appcast.xml"}, "America/New_York")
    assert chooser.active and chooser.current() == "http://127.0.0.1:8765/appcast.xml"
    # Plain http elsewhere is ignored: the normal feeds apply.
    ignored = FeedChooser.for_this_mac({"WEMUTE_UPDATE_FEED": "http://example.com/appcast.xml"}, "America/New_York")
    assert not ignored.active
