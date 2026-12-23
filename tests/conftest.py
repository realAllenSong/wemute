"""Tests never read or write this Mac's own Wemute data; set WEMUTE_DATA_DIR to test against a real folder."""
import atexit
import os
import shutil
import tempfile

_scratch = tempfile.mkdtemp(prefix="wemute-tests-")
atexit.register(shutil.rmtree, _scratch, ignore_errors=True)
os.environ.setdefault("WEMUTE_DATA_DIR", os.path.join(_scratch, "data"))
os.environ.setdefault("WEMUTE_CACHE_DIR", os.path.join(_scratch, "cache"))
