import subprocess
import sys
from types import SimpleNamespace

import pytest

from pixel_bot.magi.models import DecisionStatus
from pixel_bot.magi.trial import bind_lifetime, history


def test_private_stats(tmp_path):
    item = SimpleNamespace(status=DecisionStatus.REVISE, metadata={"valid":6}, goal="private")
    assert history(tmp_path, "off", item) == []
    assert not list(tmp_path.iterdir())
    for _ in range(25):
        history(tmp_path, "save", item)
    assert history(tmp_path, "show") == [["revise",6]] * 20
    history(tmp_path, "clear")
    assert not list(tmp_path.iterdir())


@pytest.mark.skipif(sys.platform != "win32", reason="Windows job")
def test_close_job():
    proc = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(20)"])
    try:
        close = bind_lifetime(proc)
        assert proc.poll() is None
        close()
        proc.wait(timeout=3)  # Windows can report zero on job termination
        assert proc.poll() is not None
    finally:
        if proc.poll() is None:
            proc.kill()
            proc.wait()
