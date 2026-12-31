"""Records the README animation: two guided steps on a real page. The clicks are simulated, the rest is the tool."""
import asyncio
import ctypes
import subprocess
import sys
import tempfile
import threading
import time

from PIL import ImageDraw, ImageGrab

from findpress import win

URL, WINDOW = sys.argv[1], sys.argv[2]
STEPS = [("Code", "Step 1. Click Code"), ("Download ZIP", "Step 2. Click Download ZIP")]
shots, live = [], True


def film(start):
    while live:
        picture = ImageGrab.grab(include_layered_windows=True).convert("RGB")
        at = (ctypes.c_long * 2)()
        ctypes.WinDLL("user32").GetCursorPos(at)
        arrow = [(0, 0), (0, 21), (5, 16), (9, 24), (12, 22), (9, 15), (15, 15)]
        ImageDraw.Draw(picture).polygon([(at[0] + x, at[1] + y) for x, y in arrow], fill="white", outline="black")
        shots.append((time.monotonic() - start, picture))
        time.sleep(0.12)


def person(rect):
    """Moves the mouse to the button and clicks, after a moment to read."""
    u, at = ctypes.WinDLL("user32"), (ctypes.c_long * 2)()
    time.sleep(2.2)
    u.GetCursorPos(at)
    x, y = (rect[0] + rect[2]) // 2, (rect[1] + rect[3]) // 2
    for i in range(1, 21):
        u.SetCursorPos(at[0] + (x - at[0]) * i // 20, at[1] + (y - at[1]) * i // 20)
        time.sleep(0.03)
    time.sleep(0.3)
    u.mouse_event(2, 0, 0, 0, 0)
    u.mouse_event(4, 0, 0, 0, 0)


async def guide():
    from mcp import Client

    from findpress import mcp_server

    seen = {}
    real = win.where_is
    win.where_is = lambda c: seen.setdefault(c.label, real(c))
    async with Client(mcp_server.build()) as c:
        for name, note in STEPS:
            found = (await c.call_tool("buttons", {"window": WINDOW, "find": name})).content[0].text
            print(found, flush=True)
            line = next(x for x in found.splitlines()[1:] if f" {name} [" in x or x.split(" ", 1)[1].split(" [")[0].endswith(name))
            seen.clear()

            def later():
                while not seen:
                    time.sleep(0.05)
                person(next(iter(seen.values())))

            threading.Thread(target=later, daemon=True).start()
            print((await c.call_tool("show", {"id": line.split()[0], "note": note, "wait": True})).content[0].text, flush=True)
            time.sleep(0.8)


win.dpi_aware()
subprocess.Popen([r"C:\Program Files\Google\Chrome\Application\chrome.exe", "--no-first-run", "--no-default-browser-check",
                  "--start-maximized", f"--user-data-dir={tempfile.mkdtemp()}", URL])
time.sleep(9)
hwnd = win.find_window(WINDOW)
win.focus(hwnd)
win.read(hwnd)  # the first read of a page is slower
threading.Thread(target=film, args=(time.monotonic(),), daemon=True).start()
time.sleep(0.6)
try:
    asyncio.run(guide())
finally:
    live = False
    time.sleep(0.3)
    small = [s.resize((800, round(s.height * 800 / s.width))) for _, s in shots]
    times = [t for t, _ in shots]
    small[0].save("demo.gif", save_all=True, append_images=small[1:], loop=0, optimize=True,
                  duration=[max(20, round(1000 * (b - a))) for a, b in zip(times, times[1:])] + [1500])
    shots[len(shots) // 3][1].save("demo.png")
