"""Opened from the disk image, Wemute hands over to its installer; anywhere else it just starts."""

from pathlib import Path

import pytest

from wemute import relocate

IMAGE = Path("/Volumes/Wemute/Wemute.app")


@pytest.mark.parametrize(
    ("app", "read_only", "expected"),
    [
        (IMAGE, True, True),
        (Path("/Volumes/Wemute 1/Wemute.app"), True, True),
        (Path("/Volumes/Work SSD/Apps/Wemute.app"), False, False),  # an external drive is the user's choice
        (Path("/private/var/folders/x/T/AppTranslocation/ABC/d/Wemute.app"), False, True),
        (Path("/Applications/Wemute.app"), True, False),
        (Path("/Users/someone/Applications/Wemute.app"), False, False),
        (None, True, False),
    ],
)
def test_only_places_an_app_cannot_live_need_the_move(app: Path | None, read_only: bool, expected: bool) -> None:
    assert relocate.needs_move(app, lambda _: read_only) is expected


def test_an_ejected_volume_does_not_break_the_start() -> None:
    def gone(_: Path) -> bool:
        raise OSError("no such volume")

    assert relocate.needs_move(IMAGE, gone) is False


def _app(folder: Path, mover: bool = True) -> Path:
    app = folder / "AppTranslocation" / "Wemute.app"
    (app / "Contents" / "MacOS").mkdir(parents=True)
    if mover:
        (app / "Contents" / "MacOS" / "Mover").write_text("")
    return app


def test_hand_over_becomes_the_installer(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("WEMUTE_STAY", raising=False)
    started: list[str] = []
    app = _app(tmp_path)

    def become(program: str, _: list[str]) -> None:
        started.append(program)

    relocate.hand_over(app, ["Wemute"], become)
    assert started == [str(app / "Contents" / "MacOS" / "Mover")]
    # Finder actions, workers and checks pass arguments: they never see the installer.
    relocate.hand_over(app, ["Wemute", "--startup-check"], become)
    monkeypatch.setenv("WEMUTE_STAY", "1")
    relocate.hand_over(app, ["Wemute"], become)
    assert len(started) == 1


def test_hand_over_starts_wemute_when_the_installer_cannot_run(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("WEMUTE_STAY", raising=False)

    def broken(*_: object) -> None:
        raise OSError("not executable")

    relocate.hand_over(_app(tmp_path), ["Wemute"], broken)
    relocate.hand_over(_app(tmp_path / "old", mover=False), ["Wemute"], broken)
