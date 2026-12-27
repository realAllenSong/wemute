"""Ctrl-C and kill must end a conversion started from the command line, at any moment."""

import json
import os
import signal
import subprocess
import sys
import time

import pytest
from PIL import Image

RUN = "import sys; from wemute.cli import main; print('ready', flush=True); sys.exit(main(sys.argv[1:]))"


@pytest.mark.parametrize("number", [signal.SIGINT, signal.SIGTERM])
@pytest.mark.parametrize("delay", [0.6, 1.0])
def test_a_signal_ends_the_run(tmp_path, number, delay):
    source = tmp_path / "big.png"
    Image.effect_noise((5000, 4000), 90).convert("RGB").save(source, compress_level=0)
    out = tmp_path / "out"
    job = subprocess.Popen([sys.executable, "-c", RUN, "convert", "--action", "format:image:WebP", "--out", str(out), str(source)],
                           env={**os.environ, "HOME": str(tmp_path), "QT_QPA_PLATFORM": "offscreen"}, stdout=subprocess.PIPE,
                           stderr=subprocess.DEVNULL, text=True, start_new_session=True)
    job.stdout.readline()
    time.sleep(delay)
    job.send_signal(number)
    try:
        said, _ = job.communicate(timeout=10)
    except subprocess.TimeoutExpired:
        os.killpg(job.pid, signal.SIGKILL)
        pytest.fail("still running 10 s after the signal")
    assert job.returncode == 128 + number
    assert json.loads(said.splitlines()[-1])["code"] == "stopped"
    assert not list(out.glob("*"))
    assert not subprocess.run(["pgrep", "-g", str(job.pid)], capture_output=True, text=True).stdout.split()
