"""Read the text drawn in a window with the OCR that comes with Windows. Nothing leaves the PC.

Needed where the name an app reports is not what is on the screen, and where it
reports nothing at all, such as a canvas.
"""

from __future__ import annotations

import ctypes
import struct
import threading
import zlib
from typing import NamedTuple

from . import win

_lock = threading.Lock()


class Picture(NamedTuple):
    left: int
    top: int
    width: int
    height: int
    pixels: bytes  # BGRA, top row first


def capture(hwnd: int, scale: int = 1) -> Picture:
    """The window's own picture, also when other windows cover it."""
    from ctypes import wintypes as w

    u, g, r = win._user32(), ctypes.WinDLL("gdi32"), w.RECT()
    for f, args, res in (
        (u.GetWindowRect, [w.HWND, ctypes.c_void_p], w.BOOL), (u.GetDC, [w.HWND], w.HDC),
        (u.ReleaseDC, [w.HWND, w.HDC], ctypes.c_int), (u.PrintWindow, [w.HWND, w.HDC, w.UINT], w.BOOL),
        (g.CreateCompatibleDC, [w.HDC], w.HDC), (g.CreateCompatibleBitmap, [w.HDC, ctypes.c_int, ctypes.c_int], w.HBITMAP),
        (g.SelectObject, [w.HDC, w.HGDIOBJ], w.HGDIOBJ), (g.DeleteObject, [w.HGDIOBJ], w.BOOL), (g.DeleteDC, [w.HDC], w.BOOL),
        (g.SetStretchBltMode, [w.HDC, ctypes.c_int], ctypes.c_int),
        (g.StretchBlt, [w.HDC, *[ctypes.c_int] * 4, w.HDC, *[ctypes.c_int] * 4, w.DWORD], w.BOOL),
        (g.GetDIBits, [w.HDC, w.HBITMAP, w.UINT, w.UINT, ctypes.c_void_p, ctypes.c_void_p, w.UINT], ctypes.c_int),
    ):
        f.argtypes, f.restype = args, res
    u.GetWindowRect(hwnd, ctypes.byref(r))
    width, height = r.right - r.left, r.bottom - r.top
    if width < 1 or height < 1:
        raise RuntimeError("the window has no size")
    screen = u.GetDC(None)
    made = []
    try:
        def canvas(cw: int, ch: int):
            dc, bmp = g.CreateCompatibleDC(screen), g.CreateCompatibleBitmap(screen, cw, ch)
            made.append((dc, bmp, g.SelectObject(dc, bmp)))
            return dc, bmp

        dc, bmp = canvas(width, height)
        u.PrintWindow(hwnd, dc, 2)  # 2: include what the graphics card draws
        if scale > 1:
            big, big_bmp = canvas(width * scale, height * scale)
            g.SetStretchBltMode(big, 4)
            g.StretchBlt(big, 0, 0, width * scale, height * scale, dc, 0, 0, width, height, 0xCC0020)
            dc, bmp = big, big_bmp
        w2, h2 = width * scale, height * scale
        buf = ctypes.create_string_buffer(w2 * h2 * 4)
        head = struct.pack("<IiiHHIIiiII", 40, w2, -h2, 1, 32, 0, 0, 0, 0, 0, 0)
        g.GetDIBits(dc, bmp, 0, h2, buf, head, 0)
        return Picture(r.left, r.top, w2, h2, buf.raw)
    finally:
        for dc, bmp, old in made:
            g.SelectObject(dc, old)
            g.DeleteObject(bmp)
            g.DeleteDC(dc)
        u.ReleaseDC(None, screen)


def png(pic: Picture, box: tuple[int, int, int, int], zoom: int = 2) -> bytes:
    """Cut `box` (screen coordinates) out of a picture taken at scale 1."""
    x0, y0 = max(box[0] - pic.left, 0), max(box[1] - pic.top, 0)
    x1, y1 = min(box[2] - pic.left, pic.width), min(box[3] - pic.top, pic.height)
    rows = bytearray()
    for y in range(y0, y1):
        line = bytearray(b"\0")
        for x in range(x0, x1):
            at = (y * pic.width + x) * 4
            b, g, r = pic.pixels[at:at + 3]
            line += bytes((r, g, b)) * zoom
        rows += bytes(line) * zoom

    def chunk(kind: bytes, data: bytes) -> bytes:
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))

    head = struct.pack(">IIBBBBB", max(x1 - x0, 0) * zoom, max(y1 - y0, 0) * zoom, 8, 2, 0, 0, 0)
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", head) + chunk(b"IDAT", zlib.compress(bytes(rows))) + chunk(b"IEND", b"")


def words_to_phrases(lines: list[list[tuple[str, float, float, float, float]]]) -> list[tuple[str, tuple]]:
    """OCR returns whole lines. Buttons sit side by side on one line, so cut at wide gaps."""
    out = []
    for words in lines:
        group: list = []
        for word in words:
            if group and word[1] - group[-1][3] > 0.9 * max(word[4] - word[2], group[-1][4] - group[-1][2]):
                out.append(group)
                group = []
            group.append(word)
        if group:
            out.append(group)
    return [(" ".join(w[0] for w in g), (round(min(w[1] for w in g)), round(min(w[2] for w in g)),
             round(max(w[3] for w in g)), round(max(w[4] for w in g)))) for g in out]


def _engine():
    from winrt.windows.media.ocr import OcrEngine

    return OcrEngine.try_create_from_user_profile_languages()


def language() -> str:
    """Language OCR reads here, such as 'ko'. Empty if this PC cannot do OCR."""
    try:
        engine = _engine()
    except ImportError:
        return ""
    return engine.recognizer_language.language_tag if engine else ""


def available() -> bool:
    return bool(language())


def phrases(hwnd: int) -> list[tuple[str, tuple[int, int, int, int]]]:
    """Every piece of text in the window with its place on the screen."""
    from winrt.windows.graphics.imaging import BitmapPixelFormat, SoftwareBitmap
    from winrt.windows.media.ocr import OcrEngine
    from winrt.windows.storage.streams import DataWriter

    win._api()  # this thread needs COM
    engine = _engine()
    if engine is None:
        return []
    with _lock:
        pic = capture(hwnd)
        # Small text reads far better at twice the size. Very large windows stay as they are.
        scale = 2 if pic.width * pic.height <= 4_500_000 and max(pic[2:4]) * 2 <= OcrEngine.max_image_dimension else 1
        if scale > 1:
            pic = capture(hwnd, scale)
        writer = DataWriter()
        writer.write_bytes(pic.pixels)
        bitmap = SoftwareBitmap.create_copy_from_buffer(
            writer.detach_buffer(), BitmapPixelFormat.BGRA8, pic.width, pic.height)
        result = engine.recognize_async(bitmap).get()
    lines = []
    for line in result.lines:
        lines.append([(w.text, pic.left + b.x / scale, pic.top + b.y / scale, pic.left + (b.x + b.width) / scale,
                       pic.top + (b.y + b.height) / scale) for w in line.words for b in [w.bounding_rect]])
    return words_to_phrases(lines)
