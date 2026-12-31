"""The palette window. Press the hotkey in any app, type, press Enter."""

from __future__ import annotations

import ctypes
import queue
import threading
from concurrent.futures import ThreadPoolExecutor

from . import win
from .search import search

BG, ROW, FG, DIM, HIT = "#0e0f12", "#1b1d22", "#ecece8", "#9a9a94", "#6ea0dc"
MODS = {"alt": 1, "ctrl": 2, "shift": 4, "win": 8}
DEFAULT_HOTKEYS = ("ctrl+alt+/", "ctrl+alt+k", "ctrl+alt+f9")  # the first one no other app holds
KEYS = {"/": 0xBF, "space": 0x20, "enter": 0x0D, "tab": 0x09, **{f"f{i}": 0x6F + i for i in range(1, 13)}}
WM_HOTKEY, NOREPEAT = 0x312, 0x4000


def parse_hotkey(text: str) -> tuple[int, int]:
    """'ctrl+alt+space' -> (modifier bits, virtual key)"""
    *mods, key = [p.strip().lower() for p in text.split("+")]
    if not mods or any(m not in MODS for m in mods):
        raise ValueError(f"{text!r}: use ctrl, alt, shift or win, then one key")
    if key not in KEYS and not (len(key) == 1 and key.isascii() and key.isalnum()):
        raise ValueError(f"{text!r}: unknown key {key!r}")
    return sum(MODS[m] for m in set(mods)), KEYS.get(key) or ord(key.upper())


def _listen(hotkeys: tuple[str, ...], out: queue.Queue) -> None:
    from ctypes import wintypes

    u = ctypes.WinDLL("user32", use_last_error=True)
    for hotkey in hotkeys:
        mods, key = parse_hotkey(hotkey)
        if u.RegisterHotKey(None, 1, mods | NOREPEAT, key):
            out.put(("ready", hotkey))
            break
        out.put(("taken", hotkey))
    else:
        out.put(("fail", "no free hotkey. Pick another one with --hotkey."))
        return
    msg = wintypes.MSG()
    while u.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
        if msg.message == WM_HOTKEY:
            out.put(("open", win.foreground()))


class Palette:
    def __init__(self, *hotkeys: str, rows: int = 8):
        import tkinter as tk

        self.events: queue.Queue = queue.Queue()
        self.pool = ThreadPoolExecutor(max_workers=8)  # a press that opens a dialog can hold its thread
        self.commands, self.hits, self.at, self.hwnd, self.turn = [], [], 0, 0, 0
        self.error = self.hotkey = ""
        self.root = root = tk.Tk()
        root.withdraw()
        root.overrideredirect(True)
        root.attributes("-topmost", True)
        root.configure(bg=BG, padx=14, pady=14)
        scale = root.winfo_fpixels("1i") / 96
        self.width = int(640 * scale)
        self.text = tk.StringVar()
        self.entry = tk.Entry(root, textvariable=self.text, bg=ROW, fg=FG, insertbackground=FG, relief="flat",
                              font=("Segoe UI", 16))
        self.entry.pack(fill="x", ipady=int(8 * scale))
        self.rows = []
        for i in range(rows):
            frame = tk.Frame(root, bg=BG)
            name = tk.Label(frame, bg=BG, fg=FG, anchor="w", font=("Segoe UI", 12))
            where = tk.Label(frame, bg=BG, fg=DIM, anchor="e", font=("Segoe UI", 10))
            where.pack(side="right", padx=10)
            name.pack(side="left", padx=10, pady=int(4 * scale))
            for w in (frame, name, where):
                w.bind("<Button-1>", lambda _e, n=i: self.run(n))
            self.rows.append((frame, name, where))
        self.note = tk.Label(root, bg=BG, fg=DIM, anchor="w", font=("Segoe UI", 10))
        self.note.pack(side="bottom", fill="x", pady=(8, 0))
        self.text.trace_add("write", lambda *_: self.refresh())
        root.bind("<Escape>", lambda _e: self.close())
        root.bind("<Down>", lambda _e: self.move(1))
        root.bind("<Up>", lambda _e: self.move(-1))
        root.bind("<Return>", lambda _e: self.run(self.at))
        root.bind("<FocusOut>", lambda _e: root.after(100, self.left))
        threading.Thread(target=_listen, args=(hotkeys or DEFAULT_HOTKEYS, self.events), daemon=True).start()
        root.after(20, self.poll)

    def poll(self) -> None:
        while True:
            try:
                kind, *data = self.events.get_nowait()
            except queue.Empty:
                break
            if kind == "open" and data[0]:
                self.open(data[0])
            elif kind == "read" and data[0] == self.turn:
                self.commands, self.error = data[1], data[2]
                self.refresh()
            elif kind == "ready":
                self.hotkey = data[0]
                print(f"findpress is running. Press {data[0]} in any app. Ctrl+C here to quit.", flush=True)
            elif kind == "taken":
                print(f"findpress: {data[0]} is already used by another app.", flush=True)
            elif kind == "fail":
                self.error = data[0]
                print(f"findpress: {self.error}")
                self.root.destroy()
                raise SystemExit(1)
        self.root.after(20, self.poll)

    def open(self, hwnd: int) -> None:
        self.turn += 1
        turn, self.hwnd, self.commands, self.error = self.turn, hwnd, None, ""

        def job() -> None:
            try:
                self.events.put(("read", turn, win.read(hwnd), ""))
            except Exception as e:  # an app can close or refuse while it is being read
                self.events.put(("read", turn, [], f"Could not read this window ({type(e).__name__})"))

        self.pool.submit(job)
        self.text.set("")
        self.refresh()
        x = (self.root.winfo_screenwidth() - self.width) // 2
        self.root.geometry(f"+{x}+{self.root.winfo_screenheight() // 5}")
        self.root.minsize(self.width, 1)
        self.root.deiconify()
        self.root.lift()
        self.root.focus_force()
        self.entry.focus_set()

    def left(self) -> None:
        """Close when another window took the focus. Moving into the text box also fires FocusOut."""
        if self.root.focus_get() is None:
            self.close()

    def close(self) -> None:
        self.turn += 1
        self.root.withdraw()

    def move(self, step: int) -> None:
        if self.hits:
            self.at = (self.at + step) % len(self.hits)
            self.draw()

    def refresh(self) -> None:
        self.hits = search(self.text.get(), self.commands or [], len(self.rows))
        self.at = 0
        self.draw()

    def draw(self) -> None:
        for i, (frame, name, where) in enumerate(self.rows):
            if i >= len(self.hits):
                frame.pack_forget()
                continue
            cmd, bg = self.hits[i], ROW if i == self.at else BG
            for w in (frame, name, where):
                w.configure(bg=bg)
            name.configure(text=cmd.name[:60], fg=(HIT if i == self.at else FG) if cmd.enabled else DIM)
            side = cmd.keys or " > ".join(cmd.where)
            where.configure(text=side[-40:] if cmd.enabled else "off")
            frame.pack(fill="x", pady=(6 if i == 0 else 0, 0))
        if self.commands is None:
            self.note.configure(text="Reading the window")
        elif self.error:
            self.note.configure(text=self.error)
        elif self.text.get() and not self.hits:
            self.note.configure(text="Nothing by that name here")
        else:
            self.note.configure(text=f"{len(self.commands)} things to press here")

    def run(self, i: int) -> None:
        if i >= len(self.hits) or not self.hits[i].enabled:
            return
        cmd, hwnd = self.hits[i], self.hwnd
        self.close()

        def job() -> None:
            try:
                win.focus(hwnd)
                win.press(cmd)
            except Exception as e:
                print(f"findpress: could not press {cmd.name!r}: {e}")

        self.pool.submit(job)


def main(hotkey: str | None = None) -> None:
    hotkeys = (hotkey,) if hotkey else DEFAULT_HOTKEYS
    parse_hotkey(hotkeys[0])
    try:
        ctypes.WinDLL("user32").SetProcessDpiAwarenessContext(ctypes.c_void_p(-4))
    except (AttributeError, OSError):
        pass
    Palette(*hotkeys).root.mainloop()
