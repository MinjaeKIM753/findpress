"""The palette window. Press the hotkey in any app, type, press Enter."""

from __future__ import annotations

import ctypes
import queue
import re
import threading
from collections import Counter
from concurrent.futures import ThreadPoolExecutor

from . import win
from .commands import Command
from .search import search, suggest

DARK = {"bg": "#1f1f1f", "row": "#333333", "key": "#3d3d3d", "line": "#383838", "fg": "#f3f3f3", "dim": "#a6a6a6",
        "hit": "#76b9ed"}
LIGHT = {"bg": "#fbfbfb", "row": "#ededed", "key": "#e2e2e2", "line": "#e3e3e3", "fg": "#1b1b1b", "dim": "#666666",
         "hit": "#0067c0"}
FRAME = "#ff5c39"  # the frame around a button, meant to stand out on any app
FONT = "Segoe UI"  # Windows fills in Malgun Gothic for Korean
WIDTH, TOP, ROW_H, FOOT_H = 460, 4, 28, 26
SHOW_MS = 4000  # how long "show me where" keeps the frame on screen
ENGLISH = {
    "hint": "Find a button or menu in {app}", "app": "this app", "reading": "Reading the window",
    "none": "Nothing by that name in this app", "empty": "This app does not show its buttons to other programs",
    "unreadable": "Could not read this window", "show": "show where", "press": "press", "close": "close", "off": "off now",
    "count": "{n} found", "Button": "button", "SplitButton": "button", "MenuItem": "menu", "TabItem": "tab",
    "CheckBox": "checkbox", "RadioButton": "option", "ComboBox": "list", "Hyperlink": "link", "ListItem": "item",
    "TreeItem": "item", "Edit": "text box",
}
KOREAN = {
    "hint": "{app}의 버튼과 메뉴 찾기", "app": "이 앱", "reading": "창을 읽는 중", "none": "이 앱에 그런 이름이 없습니다",
    "empty": "이 앱은 버튼 정보를 공개하지 않습니다", "unreadable": "이 창을 읽지 못했습니다", "show": "위치 보기",
    "press": "누르기", "close": "닫기", "off": "지금은 꺼짐", "count": "{n}개", "Button": "버튼",
    "SplitButton": "버튼", "MenuItem": "메뉴", "TabItem": "탭", "CheckBox": "체크박스", "RadioButton": "선택 항목",
    "ComboBox": "목록", "Hyperlink": "링크", "ListItem": "항목", "TreeItem": "항목", "Edit": "입력칸",
}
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


def words() -> dict[str, str]:
    """Korean on a Korean Windows, English everywhere else."""
    return KOREAN if win.language() == 0x12 else ENGLISH


def short_title(title: str) -> str:
    """'Report.docx - Word' -> 'Word'"""
    name = re.split(r"\s[-\u2013\u2014|]\s", title)[-1].strip()
    return name if len(name) <= 28 else name[:27] + "\u2026"


def most_common(names) -> str:
    counts = Counter(n for n in names if n)
    return counts.most_common(1)[0][0] if counts else ""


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
    def __init__(self, *hotkeys: str, rows: int = 6):
        import tkinter as tk
        from tkinter import font

        self.events: queue.Queue = queue.Queue()
        self.pool = ThreadPoolExecutor(max_workers=8)  # a press that opens a dialog can hold its thread
        self.commands, self.hits, self.at, self.hwnd, self.turn = [], [], 0, 0, 0
        self.error = self.hotkey = self.app = self.process = ""
        self.recent: dict[str, list[str]] = {}  # app -> labels pressed since start, newest first
        self.max_rows, self.words = rows, words()
        self.root = root = tk.Tk()
        root.withdraw()
        root.overrideredirect(True)
        root.attributes("-topmost", True)
        self.scale = root.winfo_fpixels("1i") / 96
        self.width = self.px(WIDTH)
        self.big, self.mid, self.small = (
            font.Font(root=root, family=FONT, size=-self.px(n)) for n in (15, 13, 11))
        self.text = tk.StringVar()
        top = self.top = tk.Frame(root)
        self.where = tk.Label(top, font=self.small, bd=0)
        self.entry = tk.Entry(top, textvariable=self.text, relief="flat", bd=0, highlightthickness=0, font=self.big)
        self.hint = tk.Label(self.entry, font=self.big, bd=0, padx=0, pady=0, cursor="xterm")
        self.hint.bind("<Button-1>", lambda _e: self.entry.focus_set())
        self.canvas = tk.Canvas(root, width=self.width, bd=0, highlightthickness=0)
        top.pack(fill="x", padx=self.px(14), pady=self.px(9))
        self.where.pack(side="right", padx=(self.px(8), 0))
        self.entry.pack(side="left", fill="x", expand=True)
        self.frame = [tk.Toplevel(root) for _ in range(4)]  # the four sides of the frame drawn around a button
        for side in self.frame:
            side.withdraw()
            side.overrideredirect(True)
            side.attributes("-topmost", True)
        self.unframe_job = None
        self.canvas.pack()
        self.canvas.bind("<Motion>", self.hover)
        self.canvas.bind("<Button-1>", lambda e: self.run(self.row_at(e.y)))
        self.text.trace_add("write", lambda *_: self.refresh())
        root.bind("<Escape>", lambda _e: self.close())
        root.bind("<Down>", lambda _e: self.move(1))
        root.bind("<Up>", lambda _e: self.move(-1))
        root.bind("<Return>", lambda _e: self.run(self.at))
        root.bind("<Control-Return>", lambda _e: self.show())
        root.bind("<FocusOut>", lambda _e: root.after(100, self.left))
        self.paint()
        threading.Thread(target=_listen, args=(hotkeys or DEFAULT_HOTKEYS, self.events), daemon=True).start()
        root.after(20, self.poll)

    def px(self, n: float) -> int:
        return round(n * self.scale)

    def poll(self) -> None:
        while True:
            try:
                kind, *data = self.events.get_nowait()
            except queue.Empty:
                break
            if kind == "open" and data[0]:
                self.open(data[0])
            elif kind == "read" and data[0] == self.turn:
                chosen = self.hits[self.at].label if self.at and self.at < len(self.hits) else None
                self.commands, self.error = data[1], data[2]
                self.process = most_common(c.process for c in self.commands) or self.process
                self.refresh(chosen)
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

    def paint(self) -> None:
        """Follow the Windows light or dark setting."""
        self.c = c = DARK if win.dark_mode() else LIGHT
        self.root.configure(bg=c["bg"], highlightthickness=1, highlightbackground=c["key"], highlightcolor=c["key"])
        self.canvas.configure(bg=c["bg"])
        self.top.configure(bg=c["bg"])
        self.where.configure(bg=c["bg"], fg=c["dim"])
        for side in self.frame:
            side.configure(bg=FRAME)
        self.entry.configure(bg=c["bg"], fg=c["fg"], insertbackground=c["hit"])
        self.hint.configure(bg=c["bg"], fg=c["dim"])

    def open(self, hwnd: int) -> None:
        self.turn += 1
        turn, self.hwnd, self.commands, self.error = self.turn, hwnd, None, ""
        self.app, self.process = short_title(win.title(hwnd)), win.app_name(hwnd)
        self.unframe()

        def job() -> None:
            try:
                for commands in win.reads(hwnd):
                    if turn != self.turn:
                        return
                    self.events.put(("read", turn, commands, ""))
            except Exception as e:  # an app can close or refuse while it is being read
                self.events.put(("read", turn, [], f"{self.words['unreadable']} ({type(e).__name__})"))

        self.pool.submit(job)
        self.paint()
        self.hint.configure(text=self.words["hint"].format(app=self.app or self.words["app"]))
        self.text.set("")
        x = (self.root.winfo_screenwidth() - self.width) // 2
        self.root.geometry(f"+{x}+{self.root.winfo_screenheight() // 5}")
        self.root.deiconify()
        self.root.update_idletasks()
        win.round_corners(self.root.winfo_id())
        self.root.lift()
        self.root.focus_force()
        self.entry.focus_set()

    def left(self) -> None:
        """Close when another window took the focus. Moving into the text box also fires FocusOut."""
        if self.root.focus_get() is None:
            self.close()

    def close(self) -> None:
        self.turn += 1
        self.unframe()
        self.root.withdraw()

    def move(self, step: int) -> None:
        if self.hits:
            self.at = (self.at + step) % len(self.hits)
            self.draw()

    def row_at(self, y: int) -> int:
        i = (y - self.px(TOP)) // self.px(ROW_H)
        return i if 0 <= i < len(self.hits) else -1

    def hover(self, event) -> None:
        i = self.row_at(event.y)
        if i >= 0 and i != self.at:
            self.at = i
            self.draw()

    def refresh(self, chosen: str | None = None) -> None:
        typed, commands = self.text.get().strip(), self.commands or []
        self.hits = (search(typed, commands, self.max_rows) if typed
                     else suggest(commands, self.recent.get(self.app, []), self.max_rows))
        self.at = next((i for i, c in enumerate(self.hits) if c.label == chosen), 0)
        self.where.configure(text=self.process)
        if self.text.get():
            self.hint.place_forget()
        else:
            self.hint.place(x=self.px(2), y=0, relheight=1)
        self.draw()

    def outline(self, cmd: Command) -> None:
        """Draw a frame around the button on the screen."""
        x0, y0, x1, y1 = cmd.rect
        if cmd.offscreen or x1 - x0 < 2 or y1 - y0 < 2:
            self.unframe()
            return
        t = self.px(3)
        sides = ((x0 - t, y0 - t, x1 - x0 + 2 * t, t), (x0 - t, y1, x1 - x0 + 2 * t, t),
                 (x0 - t, y0, t, y1 - y0), (x1, y0, t, y1 - y0))
        for side, (x, y, w, h) in zip(self.frame, sides):
            side.geometry(f"{w}x{h}+{x}+{y}")
            side.deiconify()

    def unframe(self) -> None:
        if self.unframe_job:
            self.root.after_cancel(self.unframe_job)
            self.unframe_job = None
        for side in self.frame:
            side.withdraw()

    def show(self) -> str:
        """Close the palette and leave the frame up for a moment, without pressing anything."""
        if self.hits:
            cmd = self.hits[self.at]
            self.close()
            self.outline(cmd)
            self.unframe_job = self.root.after(SHOW_MS, self.unframe)
        return "break"

    def fit(self, text: str, font, room: int) -> str:
        if font.measure(text) <= room:
            return text
        while text and font.measure(text + "\u2026") > room:
            text = text[:-1]
        return text + "\u2026"

    def pill(self, x0: int, y0: int, x1: int, y1: int, r: int, color: str) -> None:
        points = (x0 + r, y0, x1 - r, y0, x1, y0, x1, y0 + r, x1, y1 - r, x1, y1,
                  x1 - r, y1, x0 + r, y1, x0, y1, x0, y1 - r, x0, y0 + r, x0, y0)
        self.canvas.create_polygon(points, smooth=True, fill=color, outline="")

    def draw(self) -> None:
        px, c, cv, w = self.px, self.c, self.canvas, self.words
        if self.hits and self.root.winfo_viewable() and (self.text.get().strip() or self.at):
            self.outline(self.hits[self.at])
        else:
            self.unframe()
        cv.delete("all")
        cv.create_line(0, 0, self.width, 0, fill=c["line"])
        for i, cmd in enumerate(self.hits):
            self.draw_row(cmd, px(TOP) + i * px(ROW_H), i == self.at)
        y = px(TOP) + len(self.hits) * px(ROW_H)
        if not self.hits:
            message = (w["reading"] if self.commands is None else self.error or
                       (w["none"] if self.text.get().strip() else w["empty"]))
            cv.create_text(px(14), y + px(ROW_H) // 2, text=message, anchor="w", fill=c["dim"], font=self.mid)
            y += px(ROW_H)
        y += px(TOP)
        cv.create_line(0, y, self.width, y, fill=c["line"])
        middle = y + px(FOOT_H) // 2
        x = px(12)
        for key, does in (("Enter", w["press"]), ("Ctrl Enter", w["show"]), ("Esc", w["close"])):
            x = self.draw_key(key, x, middle) + px(5)
            cv.create_text(x, middle, text=does, anchor="w", fill=c["dim"], font=self.small)
            x += self.small.measure(does) + px(10)
        if self.commands:
            cv.create_text(self.width - px(14), middle, text=w["count"].format(n=len(self.commands)), anchor="e",
                           fill=c["dim"], font=self.small)
        cv.configure(height=y + px(FOOT_H))

    def draw_key(self, key: str, x: int, middle: int) -> int:
        """Draw one key cap from x to the right and return where it ends."""
        end = x + self.small.measure(key) + self.px(10)
        self.pill(x, middle - self.px(8), end, middle + self.px(8), self.px(4), self.c["key"])
        self.canvas.create_text((x + end) // 2, middle, text=key, fill=self.c["fg"], font=self.small)
        return end

    def draw_row(self, cmd: Command, y: int, chosen: bool) -> None:
        px, c, cv = self.px, self.c, self.canvas
        middle = y + px(ROW_H) // 2
        if chosen:
            self.pill(px(6), y, self.width - px(6), y + px(ROW_H), px(6), c["row"])
            cv.create_rectangle(px(6), middle - px(7), px(8), middle + px(7), fill=c["hit"], outline="")
        right = self.width - px(14)
        keys = [k.strip() for k in cmd.keys.split("+") if k.strip()] if len(cmd.keys) < 24 else []
        for key in reversed(keys):
            self.draw_key(key, right - self.small.measure(key) - px(10), middle)
            right -= self.small.measure(key) + px(13)
        side = self.words["off"] if not cmd.enabled else (
            " \u203a ".join(cmd.where) or self.words.get(cmd.role, ""))
        if cmd.process and cmd.process != self.process:
            side = f"{cmd.process}  {side}"
        if side:
            side = self.fit(side, self.small, px(150))
            right -= px(6) if keys else 0
            cv.create_text(right, middle, text=side, anchor="e", fill=c["dim"], font=self.small)
            right -= self.small.measure(side)
        x, name = px(16), self.fit(cmd.name, self.mid, right - px(28))
        typed = " ".join(self.text.get().lower().split())
        at = name.lower().find(typed) if typed else -1
        parts = [(name, False)] if at < 0 else [
            (name[:at], False), (name[at:at + len(typed)], True), (name[at + len(typed):], False)]
        for text, hit in parts:
            color = c["dim"] if not cmd.enabled else c["hit"] if hit else c["fg"]
            cv.create_text(x, middle, text=text, anchor="w", fill=color, font=self.mid)
            x += self.mid.measure(text)

    def run(self, i: int) -> None:
        if not 0 <= i < len(self.hits) or not self.hits[i].enabled:
            return
        cmd, hwnd = self.hits[i], self.hwnd
        seen = self.recent.setdefault(self.app, [])
        self.recent[self.app] = [cmd.label, *(x for x in seen if x != cmd.label)][:3]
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
