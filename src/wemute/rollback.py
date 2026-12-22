"""Keeps the version that is running when an update is ready, and puts it back if the
update does not open.

Sparkle restores the old app only when the install itself fails. When an update is ready
Wemute clones itself (APFS clone: instant, no extra space) into ``DATA_ROOT/rollback``.
Just before Sparkle installs (Restart to Update, or quitting with the update waiting),
``assets/rollback-watch.sh`` is started in its own session: once the new version is in
place it starts it offscreen with empty data folders (``--startup-check``), and if that
fails twice it swaps the copy back, writes the version to ``skipped-versions`` (the
updater then passes it over until a newer one comes) and reopens Wemute if it was
restarting. When the new version opens, the copy is deleted.
"""

from __future__ import annotations

import shutil
import subprocess
import sys
from pathlib import Path

from wemute.paths import DATA_ROOT

STATE_DIR = DATA_ROOT / "rollback"
WATCH_SCRIPT = Path(__file__).resolve().parent / "assets" / "rollback-watch.sh"
COPY_NAME = "Wemute.app"


def running_bundle() -> Path | None:
    """The .app this process runs from, or None outside a packaged app."""
    if not getattr(sys, "frozen", False):
        return None
    executable = Path(sys.executable).resolve()
    if executable.parent.name != "MacOS" or executable.parent.parent.name != "Contents":
        return None
    bundle = executable.parent.parent.parent
    return bundle if bundle.suffix == ".app" else None


def _copy_version(state_dir: Path) -> str:
    try:
        return (state_dir / "version").read_text(encoding="utf-8").strip()
    except OSError:
        return ""


def keep_previous(bundle: Path, version: str, state_dir: Path | None = None) -> Path | None:
    """Copies the running app aside (once per version). Returns the copy, or None."""
    state_dir = state_dir or STATE_DIR
    copy = state_dir / COPY_NAME
    if copy.is_dir() and _copy_version(state_dir) == version:
        return copy
    partial = state_dir / (COPY_NAME + ".partial")
    try:
        state_dir.mkdir(parents=True, exist_ok=True)
        for stale in (copy, partial):
            if stale.exists():
                shutil.rmtree(stale)
        # A clone on APFS; a plain copy on other disks.
        cloned = subprocess.run(["/bin/cp", "-c", "-R", str(bundle), str(partial)], capture_output=True)
        if cloned.returncode != 0:
            if partial.exists():
                shutil.rmtree(partial)
            subprocess.run(["/usr/bin/ditto", str(bundle), str(partial)], check=True, capture_output=True)
        partial.rename(copy)
        (state_dir / "version").write_text(version + "\n", encoding="utf-8")
        return copy
    except (OSError, subprocess.CalledProcessError) as error:
        print(f"[Updater] could not keep a copy of {version}: {error}")
        shutil.rmtree(partial, ignore_errors=True)
        return None


def watch(bundle: Path, version: str, pid: int, state_dir: Path | None = None) -> bool:
    """Starts the watcher, which waits for this Wemute (``pid``) to quit and then checks the
    installed update. False if there is no copy to go back to."""
    state_dir = state_dir or STATE_DIR
    copy = state_dir / COPY_NAME
    if not copy.is_dir() or _copy_version(state_dir) != version or not WATCH_SCRIPT.is_file():
        return False
    try:
        # Run from a copy: Sparkle replaces the bundle the script came in.
        script = state_dir / WATCH_SCRIPT.name
        shutil.copyfile(WATCH_SCRIPT, script)
        (state_dir / "relaunch").unlink(missing_ok=True)
        with (state_dir / "watch.log").open("ab") as log:
            subprocess.Popen(
                ["/bin/sh", str(script), str(bundle), str(copy), version, str(pid), str(state_dir)],
                stdin=subprocess.DEVNULL,
                stdout=log,
                stderr=log,
                start_new_session=True,  # outlives Wemute
                close_fds=True,
            )
        return True
    except OSError as error:
        print(f"[Updater] could not start the update check: {error}")
        return False


def mark_restarting(state_dir: Path | None = None) -> None:
    """Restart to Update: if the update has to be put back, reopen Wemute afterwards."""
    state_dir = state_dir or STATE_DIR
    try:
        (state_dir / "relaunch").write_text("1\n", encoding="utf-8")
    except OSError:
        pass


def skipped_versions(state_dir: Path | None = None) -> set[str]:
    """Versions that did not open on this Mac and were put back."""
    state_dir = state_dir or STATE_DIR
    try:
        text = (state_dir / "skipped-versions").read_text(encoding="utf-8")
    except OSError:
        return set()
    return {line.strip() for line in text.splitlines() if line.strip()}
