from __future__ import annotations

import argparse
import json
import sys
import time

from .commands import from_tree
from .search import search


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="findpress", description="Press any button in any Windows app by typing its name.")
    p.add_argument("--hotkey", default="ctrl+alt+space", help="default: ctrl+alt+space")
    sub = p.add_subparsers(dest="cmd")
    f = sub.add_parser("find", help="show what a search would list")
    f.add_argument("query")
    f.add_argument("--title", help="part of a window title")
    f.add_argument("--file", help="a saved window tree (JSON), works on any OS")
    r = sub.add_parser("press", help="press the best match in a window")
    r.add_argument("query")
    r.add_argument("--title", required=True)
    sub.add_parser("check", help="how well each open app can be read (app names and counts only)")
    a = p.parse_args(argv)
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")

    if a.cmd == "find" and a.file:
        with open(a.file, encoding="utf-8") as fh:
            commands = from_tree(json.load(fh))
    elif sys.platform != "win32":
        print("findpress reads live windows on Windows only. On other systems use: find QUERY --file tree.json")
        return 2
    elif a.cmd is None:
        from .app import main as run
        run(a.hotkey)
        return 0
    else:
        from . import win
        if a.cmd == "check":
            print(f"{'app':<28}{'to press':>9}{'named':>8}{'ms':>7}")
            for hwnd, _ in win.windows():
                start = time.perf_counter()
                try:
                    root = win.tree(hwnd)
                    n = len(from_tree(root)) + len(win.menu_commands(hwnd))
                    named = _named(root)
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
        print(f"{hits[0].label}: {win.press(hits[0])}")
        return 0
    for c in hits:
        print("  ".join(x for x in (c.label, c.keys, "" if c.enabled else "(off)") if x))
    return 0


def _named(root: dict) -> str:
    """Share of buttons that have a name. Unnamed ones cannot be found by typing."""
    total = named = 0
    todo = [root]
    while todo:
        n = todo.pop()
        todo += n["children"]
        if n["role"] in ("Button", "SplitButton", "MenuItem", "TabItem", "CheckBox"):
            total += 1
            named += bool(from_tree({**n, "children": [c for c in n["children"] if c["role"] == "Text"]}))
    return f"{100 * named // total}%" if total else "none"


if __name__ == "__main__":
    sys.exit(main())
