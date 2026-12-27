"""wemute.rollback and assets/rollback-watch.sh on stand-in app bundles.

Each fake Wemute.app has an Info.plist with its version and a Contents/MacOS/Wemute script
that opens (exit 0) or not (exit 1) under --startup-check. Bundles are signed ad hoc so the
watcher's signature check on the kept copy runs for real.
"""

from __future__ import annotations

import os
import plistlib
import shutil
import subprocess
import time
from pathlib import Path

import pytest

from wemute import rollback
from wemute.app import build_parser

pytestmark = pytest.mark.skipif(shutil.which("codesign") is None, reason="macOS only")


def _bundle(path: Path, version: str, opens: bool = True) -> Path:
    macos = path / "Contents" / "MacOS"
    macos.mkdir(parents=True)
    with (path / "Contents" / "Info.plist").open("wb") as stream:
        plistlib.dump(
            {
                "CFBundleIdentifier": "com.wemute.app.test",
                "CFBundleExecutable": "Wemute",
                "CFBundleShortVersionString": version,
                "CFBundleVersion": version,
            },
            stream,
        )
    executable = macos / "Wemute"
    executable.write_text(
        "#!/bin/sh\n"
        '[ "$1" = --startup-check ] || exit 9\n'
        '[ -n "$WEMUTE_DATA_DIR" ] && [ -n "$WEMUTE_CACHE_DIR" ] || exit 8\n'
        + ('echo ok > "$WEMUTE_STARTUP_CHECK_RESULT"\nexit 0\n' if opens else "exit 1\n")
    )
    executable.chmod(0o755)
    subprocess.run(["codesign", "--force", "--sign", "-", str(path)], check=True, capture_output=True)
    return path


def _version(bundle: Path) -> str:
    with (bundle / "Contents" / "Info.plist").open("rb") as stream:
        return plistlib.load(stream)["CFBundleShortVersionString"]


def _gone_pid() -> int:
    """A Wemute that has already quit."""
    done = subprocess.run(["/bin/sh", "-c", "echo $$"], capture_output=True, text=True)
    return int(done.stdout)


_TEST_ENV = {
    "WEMUTE_ROLLBACK_CHECK_WAIT": "20",
    "WEMUTE_ROLLBACK_POLL": "1",
    "WEMUTE_ROLLBACK_LAUNCHSERVICES": "0",  # never launch stand-in apps through the Dock
}


def _run_watch(bundle: Path, state: Path, old: str, *, install_wait: int = 6, pid: int | None = None) -> subprocess.CompletedProcess:
    env = dict(os.environ, WEMUTE_ROLLBACK_INSTALL_WAIT=str(install_wait), **_TEST_ENV)
    return subprocess.run(
        [
            "/bin/sh",
            str(rollback.WATCH_SCRIPT),
            str(bundle),
            str(state / "Wemute.app"),
            old,
            str(pid or _gone_pid()),
            str(state),
        ],
        env=env,
        capture_output=True,
        text=True,
        timeout=120,
    )


def _install(bundle: Path, version: str, opens: bool) -> None:
    """What Sparkle does: the new version takes the old one's place."""
    staged = bundle.with_name("staged.app")
    _bundle(staged, version, opens)
    shutil.rmtree(bundle)
    staged.rename(bundle)


def test_keep_previous_copies_once_per_version(tmp_path: Path) -> None:
    app = _bundle(tmp_path / "Applications" / "Wemute.app", "0.9.3")
    state = tmp_path / "rollback"
    copy = rollback.keep_previous(app, "0.9.3", state)
    assert copy == state / "Wemute.app" and _version(copy) == "0.9.3"
    assert subprocess.run(["codesign", "--verify", "--deep", "--strict", str(copy)]).returncode == 0
    marker = copy / "kept"
    marker.write_text("same copy")
    assert rollback.keep_previous(app, "0.9.3", state) == copy and marker.exists()  # not copied again
    assert rollback.keep_previous(app, "0.9.4", state) == copy and not marker.exists()  # a new version: fresh copy
    assert not (state / "Wemute.app.partial").exists()


def test_watch_needs_a_copy_of_this_version(tmp_path: Path) -> None:
    app = _bundle(tmp_path / "Wemute.app", "0.9.3")
    state = tmp_path / "rollback"
    assert rollback.watch(app, "0.9.3", _gone_pid(), state) is False
    rollback.keep_previous(app, "0.9.2", state)
    assert rollback.watch(app, "0.9.3", _gone_pid(), state) is False  # the copy is another version


def test_update_that_opens_keeps_new_version_and_drops_copy(tmp_path: Path) -> None:
    app = _bundle(tmp_path / "Wemute.app", "0.9.3")
    state = tmp_path / "rollback"
    rollback.keep_previous(app, "0.9.3", state)
    _install(app, "0.9.4", opens=True)
    result = _run_watch(app, state, "0.9.3")
    assert result.returncode == 0, result.stdout + result.stderr
    assert _version(app) == "0.9.4"
    assert not (state / "Wemute.app").exists()
    assert rollback.skipped_versions(state) == set()


def test_update_that_does_not_open_is_put_back_and_skipped(tmp_path: Path) -> None:
    app = _bundle(tmp_path / "Wemute.app", "0.9.3")
    state = tmp_path / "rollback"
    rollback.keep_previous(app, "0.9.3", state)
    _install(app, "0.9.4", opens=False)
    result = _run_watch(app, state, "0.9.3")
    assert result.returncode == 0, result.stdout + result.stderr
    assert "putting 0.9.3 back" in result.stdout
    assert _version(app) == "0.9.3"
    assert subprocess.run(["codesign", "--verify", "--deep", "--strict", str(app)]).returncode == 0
    assert rollback.skipped_versions(state) == {"0.9.4"}
    assert not list(tmp_path.glob("Wemute.app.failed-*"))


def test_install_that_never_happens_changes_nothing(tmp_path: Path) -> None:
    app = _bundle(tmp_path / "Wemute.app", "0.9.3")
    state = tmp_path / "rollback"
    rollback.keep_previous(app, "0.9.3", state)
    result = _run_watch(app, state, "0.9.3", install_wait=2)
    assert result.returncode == 0 and "no update was installed" in result.stdout
    assert _version(app) == "0.9.3" and not (state / "Wemute.app").exists()  # nothing to go back from


def test_damaged_copy_is_never_put_back(tmp_path: Path) -> None:
    app = _bundle(tmp_path / "Wemute.app", "0.9.3")
    state = tmp_path / "rollback"
    copy = rollback.keep_previous(app, "0.9.3", state)
    (copy / "Contents" / "MacOS" / "Wemute").write_text("#!/bin/sh\nexit 0\n")  # breaks its signature
    _install(app, "0.9.4", opens=False)
    result = _run_watch(app, state, "0.9.3")
    assert result.returncode == 1 and "missing or damaged" in result.stdout
    assert _version(app) == "0.9.4"
    assert rollback.skipped_versions(state) == set()


def test_watcher_waits_for_wemute_to_quit_then_checks(tmp_path: Path, monkeypatch) -> None:
    """Started as soon as the update is ready, from a copy of the script; it does nothing
    while Wemute runs, then checks the installed version once it has quit."""
    app = _bundle(tmp_path / "Wemute.app", "0.9.3")
    state = tmp_path / "rollback"
    rollback.keep_previous(app, "0.9.3", state)
    for key, value in {**_TEST_ENV, "WEMUTE_ROLLBACK_INSTALL_WAIT": "20"}.items():
        monkeypatch.setenv(key, value)
    wemute = subprocess.Popen(["/bin/sleep", "30"])  # stands in for the running Wemute
    try:
        assert rollback.watch(app, "0.9.3", wemute.pid, state) is True
        assert (state / rollback.WATCH_SCRIPT.name).is_file()
        rollback.mark_restarting(state)
        time.sleep(2)
        _install(app, "0.9.4", opens=True)  # Sparkle may install only once Wemute is gone
        time.sleep(2)
        log = state / "watch.log"
        assert "installed" not in log.read_text()  # still waiting for Wemute to quit
    finally:
        wemute.terminate()
        wemute.wait()
    for _ in range(300):
        if "no longer needed" in log.read_text():
            break
        time.sleep(0.1)
    assert "0.9.4 opens (direct)" in log.read_text()
    assert not (state / "Wemute.app").exists() and not (state / "relaunch").exists()


def test_skipped_versions_reads_one_per_line(tmp_path: Path) -> None:
    assert rollback.skipped_versions(tmp_path) == set()
    (tmp_path / "skipped-versions").write_text("0.9.4\n\n 0.9.5 \n")
    assert rollback.skipped_versions(tmp_path) == {"0.9.4", "0.9.5"}


def test_startup_check_flag_stays() -> None:
    """Every later version must accept the flag the watcher starts it with."""
    assert build_parser().parse_args(["--startup-check"]).startup_check is True


def test_watch_script_is_bundled() -> None:
    assert rollback.WATCH_SCRIPT.is_file()
    assert subprocess.run(["/bin/sh", "-n", str(rollback.WATCH_SCRIPT)]).returncode == 0


def test_real_startup_check_writes_result_offscreen(tmp_path: Path) -> None:
    """What the watcher runs on the installed update, here on this source tree."""
    import sys

    env = dict(
        os.environ,
        WEMUTE_DATA_DIR=str(tmp_path / "data"),
        WEMUTE_CACHE_DIR=str(tmp_path / "cache"),
        WEMUTE_STARTUP_CHECK_RESULT=str(tmp_path / "result"),
    )
    env.pop("QT_QPA_PLATFORM", None)
    done = subprocess.run(
        [sys.executable, "-m", "wemute", "--startup-check"], env=env, capture_output=True, text=True, timeout=180
    )
    assert done.returncode == 0, done.stderr[-2000:]
    from wemute import __version__

    assert (tmp_path / "result").read_text().strip() == __version__
    assert "Keys property" not in done.stderr and "Binding loop" not in done.stderr
