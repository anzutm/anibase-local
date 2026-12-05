"""Test package initialization: isolate runtime/user data directories from real user data."""

import atexit
import os
import shutil
import tempfile

_TEST_ISOLATION_ROOT = None

if not os.environ.get("ANIBASE_TEST_KEEP_USER_DATA"):
    _TEST_ISOLATION_ROOT = tempfile.mkdtemp(prefix="anibase-test-xdg-")
    os.environ.setdefault("XDG_DATA_HOME", os.path.join(_TEST_ISOLATION_ROOT, "data"))
    os.environ.setdefault("XDG_CONFIG_HOME", os.path.join(_TEST_ISOLATION_ROOT, "config"))
    os.environ.setdefault("XDG_CACHE_HOME", os.path.join(_TEST_ISOLATION_ROOT, "cache"))
    if os.name == "nt":
        os.environ.setdefault("LOCALAPPDATA", os.path.join(_TEST_ISOLATION_ROOT, "localappdata"))
    for _d in (
        os.environ["XDG_DATA_HOME"],
        os.environ["XDG_CONFIG_HOME"],
        os.environ["XDG_CACHE_HOME"],
    ):
        os.makedirs(_d, exist_ok=True)

    @atexit.register
    def _cleanup_test_isolation_root():
        if _TEST_ISOLATION_ROOT and os.path.isdir(_TEST_ISOLATION_ROOT):
            shutil.rmtree(_TEST_ISOLATION_ROOT, ignore_errors=True)
