"""A frame around a button on the screen, with a short note beside it. It never takes the focus."""

from __future__ import annotations

import ctypes
import sys
from ctypes import wintypes as w

COLOR = "#ff5c39"  # stands out on light and dark apps


def click_through(hwnd: int) -> None:
    """Let the mouse reach the app under the window, and never take the focus."""
    if sys.platform != "win32":
        return
    from . import win

    u = win._user32()
    top = u.GetAncestor(hwnd, win.GA_ROOT)
    u.GetWindowLongW.argtypes, u.SetWindowLongW.argtypes = [w.HWND, ctypes.c_int], [w.HWND, ctypes.c_int, ctypes.c_long]
    u.SetWindowLongW(top, -20, u.GetWindowLongW(top, -20) | 0x20 | 0x80 | 0x08000000)


class Frame:
    def __init__(self, root, scale: float):
        import tkinter as tk
        from tkinter import font

        self.scale, self.job, self.root = scale, None, root
        self.sides = [self._bare(tk.Toplevel(root)) for _ in range(4)]
        for side in self.sides:
            side.configure(bg=COLOR)
        self.note = self._bare(tk.Toplevel(root))
        self.label = tk.Label(self.note, bg=COLOR, fg="#1b1b1b", justify="left", wraplength=round(360 * scale),
                              font=font.Font(root=root, family="Segoe UI", size=-round(14 * scale), weight="bold"),
                              padx=round(10 * scale), pady=round(5 * scale))
        self.label.pack()

    @staticmethod
    def _bare(window):
        window.withdraw()
        window.overrideredirect(True)
        window.attributes("-topmost", True)
        window.attributes("-alpha", 0.99)  # makes it a layered window, which the next step needs
        window.update_idletasks()
        click_through(window.winfo_id())
        return window

    def show(self, rect: tuple[int, int, int, int], note: str = "", ms: int = 0) -> None:
        self.hide()
        x0, y0, x1, y1 = rect
        if x1 - x0 < 2 or y1 - y0 < 2:
            return
        t = round(3 * self.scale)
        places = ((x0 - t, y0 - t, x1 - x0 + 2 * t, t), (x0 - t, y1, x1 - x0 + 2 * t, t),
                  (x0 - t, y0, t, y1 - y0), (x1, y0, t, y1 - y0))
        for side, (x, y, w, h) in zip(self.sides, places):
            side.geometry(f"{w}x{h}+{x}+{y}")
            side.deiconify()
        if note:
            self.label.configure(text=note)
            self.note.update_idletasks()
            tall = self.label.winfo_reqheight()
            low = y1 + 2 * t + tall < self.root.winfo_screenheight()
            self.note.geometry(f"+{x0 - t}+{y1 + 2 * t if low else y0 - 2 * t - tall}")
            self.note.deiconify()
        if ms:
            self.job = self.root.after(ms, self.hide)

    def hide(self) -> None:
        if self.job:
            self.root.after_cancel(self.job)
            self.job = None
        for window in (*self.sides, self.note):
            window.withdraw()


CLICKED, ELSEWHERE = 10, 11  # what main returns; 0 when time ran out


def main(rect: tuple[int, int, int, int], note: str, seconds: float) -> int:
    """Show one frame, until the next mouse click or until time is up. Says where the click was."""
    import time
    import tkinter as tk

    root = tk.Tk()
    root.withdraw()
    frame = Frame(root, root.winfo_fpixels("1i") / 96)
    frame.show(rect, note)
    down = ctypes.WinDLL("user32").GetAsyncKeyState
    down(1)
    end, result = time.monotonic() + seconds, 0

    def watch() -> None:
        nonlocal result
        if down(1) & 0x8001:
            at = w.POINT()
            ctypes.WinDLL("user32").GetCursorPos(ctypes.byref(at))
            result = CLICKED if rect[0] <= at.x <= rect[2] and rect[1] <= at.y <= rect[3] else ELSEWHERE
            root.destroy()
        elif time.monotonic() > end:
            root.destroy()
        else:
            root.after(30, watch)

    root.after(300, watch)
    root.mainloop()
    return result
