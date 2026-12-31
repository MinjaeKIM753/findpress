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

    p = Palette("ctrl+alt+shift+f6")
    p.root.update()
    p.root.destroy()


def tap(*keys):
    import ctypes

    u = ctypes.WinDLL("user32")
    for k in keys:
        u.keybd_event(k, 0, 0, 0)
        time.sleep(0.02)
    for k in reversed(keys):
        u.keybd_event(k, 0, 2, 0)
        time.sleep(0.02)


def pump(root, until, seconds=8):
    end = time.time() + seconds
    while time.time() < end:
        root.update()
        if until():
            return True
        time.sleep(0.02)
    return False


def test_hotkey_type_enter(form):
    """The whole thing: hotkey, palette on screen, type, Enter, button pressed."""
    from findpress import win
    from findpress.app import Palette

    hwnd, log = form
    before = log.read_text(encoding="utf-8-sig").count("button") if log.exists() else 0
    p = Palette("ctrl+alt+shift+f8")
    try:
        pump(p.root, lambda: False, 0.5)
        win.focus(hwnd)
        assert pump(p.root, lambda: win.foreground() == hwnd, 3), "form is not in front"
        tap(0x11, 0x12, 0x10, 0x77)
        assert pump(p.root, p.root.winfo_viewable, 3), "palette did not open"
        pump(p.root, lambda: False, 1)
        assert p.root.winfo_viewable(), "palette opened and closed by itself"
        assert pump(p.root, lambda: p.commands, 5), f"window was not read: {p.error}"
        for c in "SEND":
            tap(ord(c))
        assert pump(p.root, lambda: p.text.get() == "send", 3), f"typed text did not arrive: {p.text.get()!r}"
        tap(0x0D)
        assert pump(p.root, lambda: log.exists() and
                    log.read_text(encoding="utf-8-sig").count("button") > before, 5), "button was not pressed"
        assert not p.root.winfo_viewable()
    finally:
        p.root.destroy()


def test_hotkey_held_by_another_app(capsys):
    """Claude, ChatGPT and other launchers hold popular hotkeys. Take the next one and say so."""
    import ctypes

    from findpress.app import Palette

    u = ctypes.WinDLL("user32")
    assert u.RegisterHotKey(None, 7, 7, 0x78)
    p = Palette("ctrl+alt+shift+f9", "ctrl+alt+shift+f7")
    try:
        assert pump(p.root, lambda: p.hotkey, 3) and p.hotkey == "ctrl+alt+shift+f7"
        assert "f9 is already used" in capsys.readouterr().out
    finally:
        u.UnregisterHotKey(None, 7)
        p.root.destroy()


CHROME = r"C:\Program Files\Google\Chrome\Application\chrome.exe"
sys.path.insert(0, str(Path(__file__).parent / "hard"))


@pytest.fixture(scope="module")
def chrome(tmp_path_factory):
    from findpress import win

    if not Path(CHROME).exists():
        pytest.skip("no Chrome")
    started = []

    def start(path, title):
        proc = subprocess.Popen([CHROME, "--no-first-run", "--no-default-browser-check", "--window-size=1100,800",
                                 "--window-position=0,0", f"--user-data-dir={tmp_path_factory.mktemp('chrome')}",
                                 (Path(__file__).parent / path).as_uri()])
        started.append(proc)
        for _ in range(100):
            try:
                hwnd = win.find_window(title)
                time.sleep(1)
                win.focus(hwnd)
                return hwnd
            except LookupError:
                time.sleep(0.2)
        pytest.fail("Chrome did not open")

    yield start
    for proc in started:
        subprocess.run(["taskkill", "/T", "/F", "/PID", str(proc.pid)], capture_output=True)


def test_web_page_is_read_and_pressed(chrome):
    from findpress import search, win

    page = chrome("web/page.html", "findpress web test")
    commands = win.read(page)
    names = {c.name for c in commands}
    want = {"API 및 서비스 사용 설정", "기본 메뉴", "Cloud Shell 활성화", "notifications", "7일", "나중에 알림",
            "프로젝트 선택", "프로필 사진", "리소스 검색", "기간", "개요", "그림자 버튼", "안쪽 프레임 버튼",
            "Service 3 API", "Service 59 API"}
    assert want - names == set()
    assert {c.process for c in commands if not c.is_text} == {"chrome.exe"}
    win.press(search("7일", commands)[0], page)
    for _ in range(25):
        if win.title(page).startswith("hit div"):
            return
        time.sleep(0.2)
    pytest.fail(f"the page did not see the press: {win.title(page)!r}")


@pytest.fixture(scope="module")
def hard(chrome):
    return chrome("hard/index.html", "findpress hard test")


def test_mcp_points_at_a_button(hard):
    """An AI asks by what is drawn on the button, looks at the nameless icons, and frames one."""
    pytest.importorskip("mcp")
    import asyncio

    from mcp import Client

    from findpress import see, win
    from findpress.mcp_server import build

    async def talk():
        async with Client(build()) as client:
            tools = {t.name for t in (await client.list_tools()).tools}
            assert tools == {"windows", "buttons", "icons", "show"}  # it cannot press unless allowed

            async def call(name, **args):
                return (await client.call_tool(name, args)).content

            pictures = await call("icons", window="hard test")
            assert len([p for p in pictures if p.type == "image"]) >= 2
            if see.available():
                found = (await call("buttons", window="hard test", find="Start free trial"))[0].text
                assert "cta-primary-7f3" in found
            found = (await call("buttons", window="hard test", find="Archive"))[0].text
            key = found.splitlines()[1].split()[0]
            assert (await call("show", id=key, note="Click here"))[0].text == "Framed Archive."
            assert (await client.call_tool("show", {"id": "b9999"})).is_error

    asyncio.run(talk())
    assert win.foreground() == hard


def test_hard_buttons(hard):
    """Press each by what a person sees. The page puts what was really hit in its title."""
    from cases import CASES, NEED_EYES

    from findpress import search, see, win

    if not see.available():
        pytest.skip("no OCR language on this machine")
    # The browser has buttons of its own, such as "Tab search". This is about the page.
    commands, missed = [c for c in win.read(hard) if c.in_page or c.role == "Seen"], []
    for target, query in CASES.items():
        hits, before, got = search(query, commands), win.title(hard), None
        if hits:
            try:
                win.press(hits[0], hard)
            except RuntimeError as e:
                got = str(e)
        for _ in range(8):
            time.sleep(0.1)
            now = win.title(hard)
            if now != before and now.startswith("hit "):
                got = now.split()[1]
                break
        if got != target:
            missed.append((target, hits[0].label if hits else None, got))
    print(missed)
    assert {m[0] for m in missed} <= NEED_EYES, missed


@pytest.mark.parametrize("again", range(20))
def test_frame_is_drawn_around_the_button(form, again):
    from findpress import win
    from findpress.app import Palette

    p = Palette("ctrl+alt+shift+" + "abcdeghijklmnopqrstu"[again])
    try:
        p.open(form[0])
        assert pump(p.root, lambda: p.commands, 5)
        p.text.set("send")
        assert pump(p.root, lambda: p.frame.sides[0].winfo_viewable(), 3)
        x0, y0, x1, y1 = p.hits[0].rect
        assert p.frame.sides[2].winfo_rootx() < x0 and p.frame.sides[3].winfo_rootx() == x1
        p.show()
        assert not p.root.winfo_viewable()
        assert pump(p.root, lambda: p.frame.sides[0].winfo_viewable())
        pump(p.root, lambda: False, 0.5)
        assert p.frame.sides[0].winfo_viewable()  # and it stays up after the palette has lost the focus
    finally:
        p.root.destroy()


def test_mcp_over_stdio(hard):
    """The way an AI app really starts it: as a separate program."""
    pytest.importorskip("mcp")
    import asyncio

    from mcp import Client, StdioServerParameters, stdio_client

    exe = sys.executable

    async def talk():
        async with Client(stdio_client(StdioServerParameters(command=exe, args=["-m", "findpress", "mcp"]))) as client:
            found = (await client.call_tool("buttons", {"window": "hard test", "find": "Archive"})).content[0].text
            assert "Archive" in found
            shown = await client.call_tool("show", {"id": found.splitlines()[1].split()[0], "note": "여기"})
            assert shown.content[0].text == "Framed Archive."

    asyncio.run(talk())


@pytest.mark.parametrize("dx, answer", [(0, "They clicked Archive"), (-400, "They clicked somewhere else")])
def test_show_waits_for_the_click(hard, dx, answer):
    """The person's click ends the wait, and the answer says if it was the right button."""
    pytest.importorskip("mcp")
    import asyncio
    import ctypes
    import threading

    from mcp import Client

    from findpress import search, win
    from findpress.mcp_server import build

    x0, y0, x1, y1 = search("Archive", win.read(hard))[0].rect

    def person():
        time.sleep(4)
        u = ctypes.WinDLL("user32")
        u.SetCursorPos((x0 + x1) // 2 + dx, (y0 + y1) // 2)
        u.mouse_event(2, 0, 0, 0, 0)
        u.mouse_event(4, 0, 0, 0, 0)

    async def talk():
        async with Client(build()) as client:
            found = (await client.call_tool("buttons", {"window": "hard test", "find": "Archive"})).content[0].text
            threading.Thread(target=person, daemon=True).start()
            shown = await client.call_tool("show", {"id": found.splitlines()[1].split()[0], "wait": True})
            assert shown.content[0].text.startswith(answer)

    asyncio.run(talk())


def test_connect_command(tmp_path):
    """Run the real program; what it writes must be a command that starts."""
    pytest.importorskip("mcp")
    import json
    import os
    import subprocess
    import sys
    from pathlib import Path

    folder = tmp_path / "local/Packages/Claude_abc/LocalCache/Roaming/Claude"
    folder.mkdir(parents=True)
    env = {**os.environ, "LOCALAPPDATA": str(tmp_path / "local"), "APPDATA": str(tmp_path / "none")}
    done = subprocess.run([sys.executable, "-m", "findpress", "connect"], env=env, capture_output=True, text=True, timeout=60)
    assert done.returncode == 0, done.stdout + done.stderr
    entry = json.loads((folder / "claude_desktop_config.json").read_text(encoding="utf-8"))["mcpServers"]["findpress"]
    assert Path(entry["command"]).is_file() and entry["args"] == ["-m", "findpress", "mcp"]


def test_taskbar():
    from findpress import search, win

    bar = win.find_window("taskbar")
    assert bar == win.find_window("작업 표시줄")
    hit = search("start", win.read(bar))[0]
    left, top, right, bottom = win.where_is(hit)
    assert right > left and bottom > top
