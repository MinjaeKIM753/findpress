"""Presses real controls in a real window. Runs on Windows only."""
import subprocess
import sys
import time
from pathlib import Path

import pytest

pytestmark = pytest.mark.skipif(sys.platform != "win32", reason="needs Windows")
TITLE = "findpress test form"


@pytest.fixture(scope="module")
def form(tmp_path_factory):
    from findpress import win

    log = tmp_path_factory.mktemp("form") / "log.txt"
    proc = subprocess.Popen(["powershell", "-NoProfile", "-STA", "-ExecutionPolicy", "Bypass", "-File",
                             str(Path(__file__).with_name("form.ps1")), str(log)])
    for _ in range(100):
        try:
            hwnd = win.find_window(TITLE)
            break
        except LookupError:
            time.sleep(0.2)
    else:
        proc.kill()
        pytest.fail("the test form did not open")
    time.sleep(1)
    yield hwnd, log
    proc.kill()


@pytest.mark.parametrize("query, wrote", [("send rep", "button"), ("keep", "check"), ("export", "menu")])
def test_press(form, query, wrote):
    from findpress import search, win

    hwnd, log = form
    hit = search(query, win.read(hwnd))[0]
    win.press(hit)
    for _ in range(25):
        if log.exists() and wrote in log.read_text(encoding="utf-8-sig"):
            return
        time.sleep(0.2)
    pytest.fail(f"pressed {hit.label!r} but the form did not see it")


def test_read_is_fast(form):
    from findpress import win

    win.read(form[0])
    start = time.perf_counter()
    win.read(form[0])
    assert time.perf_counter() - start < 1


def test_palette_window_builds():
    from findpress.app import Palette

    p = Palette("ctrl+alt+shift+f9")
    p.root.update()
    p.root.destroy()
