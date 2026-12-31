from __future__ import annotations

import argparse
import json
import sys
import time

from . import win
from .commands import from_tree
from .search import search


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="findpress", description="Press any button in any Windows app by typing its name.")
    p.add_argument("--hotkey", help="default: ctrl+alt+/, or the next free one")
    sub = p.add_subparsers(dest="cmd")
    f = sub.add_parser("find", help="show what a search would list")
    f.add_argument("query")
    f.add_argument("--title", help="part of a window title")
    f.add_argument("--file", help="a saved window tree (JSON), works on any OS")
    r = sub.add_parser("press", help="press the best match in a window")
    r.add_argument("query")
    r.add_argument("--title", required=True)
    sub.add_parser("check", help="how well each open app can be read (app names and counts only)")
    m = sub.add_parser("mcp", help="let an AI app point at buttons on your screen")
    m.add_argument("--allow-press", action="store_true", help="also let it press them")
    sub.add_parser("connect", help="add findpress to the Claude desktop app")
    d = sub.add_parser("frame", help="draw a frame on the screen (used by mcp)")
    d.add_argument("rect", type=int, nargs=4)
    d.add_argument("--note", default="")
    d.add_argument("--seconds", type=float, default=30)
    a = p.parse_args(argv)
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")

    if sys.platform == "win32":
        win.dpi_aware()
    if a.cmd == "find" and a.file:
        with open(a.file, encoding="utf-8") as fh:
            commands = from_tree(json.load(fh))
    elif sys.platform != "win32":
        print("findpress reads live windows on Windows only. On other systems use: find QUERY --file tree.json")
        return 2
    elif a.cmd == "mcp":
        try:
            from .mcp_server import build
        except ImportError:
            print("The MCP server needs Python 3.11 or newer and: pip install \"findpress[mcp]\"", file=sys.stderr)
            return 2
        build(a.allow_press).run()
        return 0
    elif a.cmd == "connect":
        from .connect import main as connect
        return connect()
    elif a.cmd == "frame":
        from .frame import main as frame
        frame(tuple(a.rect), a.note, a.seconds)
        return 0
    elif a.cmd is None:
        from .app import main as run
        run(a.hotkey)
        return 0
    else:
        if a.cmd == "check":
            from . import see
            print(f"text on screen (OCR): {see.language() or 'not available'}")
            print(f"{'app':<28}{'to press':>9}{'named':>8}{'ms':>7}")
            for hwnd, _ in win.windows():
                start = time.perf_counter()
                try:
                    commands = win.read(hwnd)
                    commands = [c for c in commands if not c.is_text]
                    n = len(commands)
                    named = f"{100 * sum(not c.unnamed for c in commands) // n}%" if n else "none"
                except Exception as e:
                    print(f"{win.app_name(hwnd):<28}{type(e).__name__:>9}")
                    continue
                ms = (time.perf_counter() - start) * 1000
                print(f"{win.app_name(hwnd):<28}{n:>9}{named:>8}{ms:>7.0f}")
            return 0
        hwnd = win.find_window(a.title) if a.title else win.foreground()
        commands = win.read(hwnd)

    hits = search(a.query, commands)
    if not hits:
        print("nothing by that name")
        return 1
    if a.cmd == "press":
        if not hits[0].enabled:
            print(f"{hits[0].label} is switched off right now")
            return 1
        win.focus(hwnd)
        print(f"{hits[0].label}: {win.press(hits[0], hwnd)}")
        return 0
    for c in hits:
        print("  ".join(x for x in (c.label, c.keys, "" if c.enabled else "(off)") if x))
    return 0


if __name__ == "__main__":
    sys.exit(main())
