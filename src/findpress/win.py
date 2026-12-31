"""Read a live window and press things in it. Windows only.

UI Automation is asked for the whole window in one cached call. Asking element
by element costs a round trip to the other app for every property.
Classic menu bars are read straight from the menu handle, so their items are
found without opening the menu.
"""

from __future__ import annotations

import ctypes
import os
import sys
import threading
import time
from typing import Any, Iterator

from .commands import Command, add_seen, clean, from_tree

ROLES = {
    50000: "Button", 50001: "Calendar", 50002: "CheckBox", 50003: "ComboBox", 50004: "Edit", 50005: "Hyperlink",
    50006: "Image", 50007: "ListItem", 50008: "List", 50009: "Menu", 50010: "MenuBar", 50011: "MenuItem",
    50012: "ProgressBar", 50013: "RadioButton", 50014: "ScrollBar", 50015: "Slider", 50016: "Spinner",
    50017: "StatusBar", 50018: "Tab", 50019: "TabItem", 50020: "Text", 50021: "ToolBar", 50022: "ToolTip",
    50023: "Tree", 50024: "TreeItem", 50025: "Custom", 50026: "Group", 50027: "Thumb", 50028: "DataGrid",
    50029: "DataItem", 50030: "Document", 50031: "SplitButton", 50032: "Window", 50033: "Pane", 50034: "Header",
    50035: "HeaderItem", 50036: "Table", 50037: "TitleBar", 50038: "Separator",
}
RECT, PROCESS, CONTROL_TYPE, NAME, ACCELERATOR, ENABLED = 30001, 30002, 30003, 30005, 30006, 30010
AUTOMATION_ID, HELP, OFFSCREEN, CLASS_NAME, CAN_INVOKE = 30011, 30013, 30022, 30012, 30031
INVOKE, EXPAND, SELECT, TOGGLE, SCROLL_ITEM = 10000, 10005, 10010, 10015, 10017
SUBTREE = 7
MF_BYPOSITION, MF_GRAYED, MF_DISABLED, MF_SEPARATOR = 0x400, 0x1, 0x2, 0x800
WM_COMMAND, GA_ROOT = 0x111, 2
MAX_NODES = 8000
TASKBAR = "Taskbar", "작업 표시줄"

_local = threading.local()


def _api() -> tuple[Any, Any]:
    """(IUIAutomation, its generated module), one per thread."""
    if sys.platform != "win32":
        raise RuntimeError("Reading a live window needs Windows.")
    if not hasattr(_local, "uia"):
        sys.coinit_flags = 0  # multithreaded: elements read in one thread are pressed in another
        import comtypes
        import comtypes.client

        comtypes.CoInitializeEx(comtypes.COINIT_MULTITHREADED)
        comtypes.client.GetModule("UIAutomationCore.dll")
        from comtypes.gen import UIAutomationClient as mod

        _local.uia = comtypes.CoCreateInstance(
            mod.CUIAutomation._reg_clsid_, interface=mod.IUIAutomation, clsctx=comtypes.CLSCTX_INPROC_SERVER)
        _local.mod = mod
    return _local.uia, _local.mod


def _user32() -> Any:
    from ctypes import wintypes as w

    u = ctypes.WinDLL("user32", use_last_error=True)
    u.GetForegroundWindow.restype = w.HWND
    u.GetAncestor.argtypes, u.GetAncestor.restype = [w.HWND, w.UINT], w.HWND
    u.GetMenu.argtypes, u.GetMenu.restype = [w.HWND], w.HMENU
    u.GetSubMenu.argtypes, u.GetSubMenu.restype = [w.HMENU, ctypes.c_int], w.HMENU
    u.GetMenuItemCount.argtypes = [w.HMENU]
    u.GetMenuItemID.argtypes, u.GetMenuItemID.restype = [w.HMENU, ctypes.c_int], w.UINT
    u.GetMenuState.argtypes, u.GetMenuState.restype = [w.HMENU, w.UINT, w.UINT], w.UINT
    u.GetMenuStringW.argtypes = [w.HMENU, w.UINT, w.LPWSTR, ctypes.c_int, w.UINT]
    u.PostMessageW.argtypes = [w.HWND, w.UINT, w.WPARAM, w.LPARAM]
    u.SetForegroundWindow.argtypes = [w.HWND]
    u.GetWindowLongW.argtypes = [w.HWND, ctypes.c_int]
    u.GetClassNameW.argtypes = [w.HWND, w.LPWSTR, ctypes.c_int]
    u.EnumChildWindows.argtypes = [w.HWND, ctypes.c_void_p, w.LPARAM]
    u.IsIconic.argtypes, u.ShowWindow.argtypes = [w.HWND], [w.HWND, ctypes.c_int]
    u.IsWindowVisible.argtypes = [w.HWND]
    u.GetWindowTextW.argtypes = [w.HWND, w.LPWSTR, ctypes.c_int]
    u.GetWindowThreadProcessId.argtypes = [w.HWND, ctypes.POINTER(w.DWORD)]
    return u


def foreground() -> int:
    u = _user32()
    return u.GetAncestor(u.GetForegroundWindow(), GA_ROOT) or 0


def main_window(hwnd: int) -> int:
    """The browser window behind a bubble such as "Translate this page?". Other windows stay as they are."""
    buf = ctypes.create_unicode_buffer(64)
    u = _user32()
    u.GetClassNameW(hwnd, buf, 64)
    return u.GetAncestor(hwnd, 3) or hwnd if buf.value.startswith("Chrome_") else hwnd


def windows() -> list[tuple[int, str]]:
    """Visible top-level windows that have a title, front to back, then the taskbars."""
    from ctypes import wintypes as w

    dwm = ctypes.WinDLL("dwmapi")
    dwm.DwmGetWindowAttribute.argtypes = [w.HWND, w.DWORD, ctypes.c_void_p, w.DWORD]

    def hidden(hwnd: int) -> bool:
        """Store apps keep suspended windows that count as visible."""
        flag = ctypes.c_int(0)
        dwm.DwmGetWindowAttribute(hwnd, 14, ctypes.byref(flag), 4)
        return bool(flag.value)

    u, out, bars = _user32(), [], []

    @ctypes.WINFUNCTYPE(w.BOOL, w.HWND, w.LPARAM)
    def each(hwnd, _):
        buf = ctypes.create_unicode_buffer(512)
        if u.IsWindowVisible(hwnd) and is_taskbar(hwnd):
            bars.append((hwnd, title(hwnd)))
            return True
        ours = u.GetWindowLongW(hwnd, -20) & 0x20  # click-through windows, such as our own frame
        if u.IsWindowVisible(hwnd) and not ours and u.GetWindowTextW(hwnd, buf, 512) and not hidden(hwnd):
            out.append((hwnd, buf.value))
        return True

    u.EnumWindows(each, 0)
    return out + bars


def is_taskbar(hwnd: int) -> bool:
    """One per monitor. It has no title of its own."""
    buf = ctypes.create_unicode_buffer(64)
    _user32().GetClassNameW(hwnd, buf, 64)
    return buf.value in ("Shell_TrayWnd", "Shell_SecondaryTrayWnd")


def title(hwnd: int) -> str:
    if is_taskbar(hwnd):
        return TASKBAR[language() == 0x12]
    buf = ctypes.create_unicode_buffer(512)
    _user32().GetWindowTextW(hwnd, buf, 512)
    return buf.value


def dark_mode() -> bool:
    try:
        import winreg

        path = r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize"
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, path) as key:
            return not winreg.QueryValueEx(key, "AppsUseLightTheme")[0]
    except (ImportError, OSError):
        return False


def language() -> int:
    """Primary language of the Windows display language. 0x12 is Korean."""
    return ctypes.WinDLL("kernel32").GetUserDefaultUILanguage() & 0x3FF if sys.platform == "win32" else 0


def round_corners(hwnd: int) -> None:
    """Windows 11 look. Older versions ignore it."""
    if sys.platform != "win32":
        return
    from ctypes import wintypes as w

    top, value = _user32().GetAncestor(hwnd, GA_ROOT), ctypes.c_int(2)
    dwm = ctypes.WinDLL("dwmapi")
    dwm.DwmSetWindowAttribute.argtypes = [w.HWND, w.DWORD, ctypes.c_void_p, w.DWORD]
    dwm.DwmSetWindowAttribute(top, 33, ctypes.byref(value), 4)


def find_window(title: str) -> int:
    want = title.lower().strip()
    for hwnd, text in windows():
        if want in text.lower() or (want in (n.lower() for n in TASKBAR) and is_taskbar(hwnd)):
            return hwnd
    raise LookupError(f"no window with {title!r} in its title")


def app_name(hwnd: int) -> str:
    """'notepad.exe'. Says which app a window is without showing its title."""
    from ctypes import wintypes as w

    pid = w.DWORD()
    _user32().GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
    return process_name(pid.value)


def process_name(pid: int) -> str:
    from ctypes import wintypes as w

    k = ctypes.WinDLL("kernel32")
    k.OpenProcess.restype = w.HANDLE
    k.QueryFullProcessImageNameW.argtypes = [w.HANDLE, w.DWORD, w.LPWSTR, ctypes.POINTER(w.DWORD)]
    k.CloseHandle.argtypes = [w.HANDLE]
    handle = k.OpenProcess(0x1000, False, pid)
    if not handle:
        return "?"
    buf, size = ctypes.create_unicode_buffer(1024), w.DWORD(1024)
    ok = k.QueryFullProcessImageNameW(handle, 0, buf, ctypes.byref(size))
    k.CloseHandle(handle)
    return os.path.basename(buf.value) if ok else "?"


def tree(hwnd: int) -> dict:
    uia, _ = _api()
    req = uia.CreateCacheRequest()
    for prop in (RECT, PROCESS, CONTROL_TYPE, NAME, ACCELERATOR, ENABLED, AUTOMATION_ID, HELP, OFFSCREEN,
                 CLASS_NAME, CAN_INVOKE):
        req.AddProperty(prop)
    req.TreeScope = SUBTREE
    seen, names = 0, {}

    def process(pid: int) -> str:
        if pid not in names:
            names[pid] = process_name(pid)
        return names[pid]

    def node(el: Any) -> dict:
        nonlocal seen
        seen += 1
        r = el.CachedBoundingRectangle
        out = {
            "id": el.CachedAutomationId or "", "cls": el.CachedClassName or "", "rect": (r.left, r.top, r.right, r.bottom),
            "press": bool(el.GetCachedPropertyValue(CAN_INVOKE)), "process": process(el.CachedProcessId),
            "role": ROLES.get(el.CachedControlType, "Custom"), "name": el.CachedName or "",
            "keys": el.CachedAcceleratorKey or "", "help": el.CachedHelpText or "",
            "enabled": bool(el.CachedIsEnabled), "offscreen": bool(el.CachedIsOffscreen), "ref": el, "children": [],
        }
        kids = el.GetCachedChildren()
        if kids:
            for i in range(kids.Length):
                if seen >= MAX_NODES:
                    break
                out["children"].append(node(kids.GetElement(i)))
        return out

    return node(uia.ElementFromHandleBuildCache(hwnd, req))


def menu_commands(hwnd: int) -> list[Command]:
    """Every item of a classic menu bar, submenus included."""
    u, out = _user32(), []

    def walk(menu: Any, where: tuple[str, ...], depth: int) -> None:
        for i in range(max(u.GetMenuItemCount(menu), 0)):
            state = u.GetMenuState(menu, i, MF_BYPOSITION)
            sub = u.GetSubMenu(menu, i)
            buf = ctypes.create_unicode_buffer(256)
            u.GetMenuStringW(menu, i, buf, 256, MF_BYPOSITION)
            name = clean(buf.value)
            if not name:
                continue
            if sub:
                if depth < 6:
                    walk(sub, (*where, name), depth + 1)
            elif not state & MF_SEPARATOR:
                keys = buf.value.split("\t")[1] if "\t" in buf.value else ""
                out.append(Command(name, "MenuItem", where, keys=keys, enabled=not state & (MF_GRAYED | MF_DISABLED),
                                   ref=("menu", hwnd, u.GetMenuItemID(menu, i))))

    bar = u.GetMenu(hwnd)
    if bar:
        walk(bar, (), 0)
    return out


def has_web(hwnd: int) -> bool:
    """Browsers, Electron apps and apps with a web view inside."""
    from ctypes import wintypes as w

    u, found = _user32(), []

    @ctypes.WINFUNCTYPE(w.BOOL, w.HWND, w.LPARAM)
    def each(child, _):
        buf = ctypes.create_unicode_buffer(64)
        u.GetClassNameW(child, buf, 64)
        if buf.value.startswith(("Chrome_", "Mozilla")):
            found.append(child)
        return not found

    each(hwnd, 0)
    if not found:
        u.EnumChildWindows(hwnd, each, 0)
    return bool(found)


def _read_once(hwnd: int) -> list[Command]:
    menu, app = menu_commands(hwnd), app_name(hwnd)
    for c in menu:
        c.process = app
    known = {(c.name, c.where) for c in menu}
    return menu + [c for c in from_tree(tree(hwnd), language() == 0x12) if (c.name, c.where) not in known]


def reads(hwnd: int) -> Iterator[list[Command]]:
    """The list of commands, then longer ones as they come in.

    Browsers and Electron apps describe a page only after somebody asks, so the
    first answer has just the window frame. Keep asking until it stops growing.
    """
    now = _read_once(hwnd)
    yield now
    start, same = time.monotonic(), 0
    while has_web(hwnd) and time.monotonic() - start < 6 and (same < 2 or time.monotonic() - start < 1.5):
        time.sleep(0.2)
        last, now = now, _read_once(hwnd)
        same = same + 1 if len(now) == len(last) else 0
        if not same:
            yield now
    with_text = seen_too(hwnd, now)
    if with_text is not now:
        yield with_text


def seen_too(hwnd: int, commands: list[Command]) -> list[Command]:
    """The same list with the text OCR sees in the window. Unchanged if OCR is missing."""
    from ctypes import wintypes as w

    try:
        from . import see

        found = see.phrases(hwnd)
    except (ImportError, OSError, RuntimeError):
        return commands
    r = w.RECT()
    ctypes.WinDLL("user32").GetWindowRect(w.HWND(hwnd), ctypes.byref(r))
    return add_seen(commands, found, (r.left, r.top, r.right, r.bottom)) if found else commands


def read(hwnd: int) -> list[Command]:
    *_, last = reads(hwnd)
    return last


def press(cmd: Command, hwnd: int = 0) -> str:
    """Press it and say how. Tries what the control offers before using the mouse."""
    if isinstance(cmd.ref, tuple):
        _, owner, item = cmd.ref
        _user32().PostMessageW(owner, WM_COMMAND, item, 0)
        return "menu"
    if cmd.click:
        return click(cmd, hwnd)
    _, mod = _api()
    from comtypes import COMError

    el = cmd.ref
    if cmd.role == "Edit":
        el.SetFocus()
        return "focus"
    for how, pid, iface, act in (
        ("invoke", INVOKE, mod.IUIAutomationInvokePattern, "Invoke"),
        ("toggle", TOGGLE, mod.IUIAutomationTogglePattern, "Toggle"),
        ("select", SELECT, mod.IUIAutomationSelectionItemPattern, "Select"),
        ("expand", EXPAND, mod.IUIAutomationExpandCollapsePattern, "Expand"),
    ):
        try:
            found = el.GetCurrentPattern(pid)
            if found:
                getattr(found.QueryInterface(iface), act)()
                return how
        except COMError:  # it offers the action and then refuses it
            continue
    return click(cmd, hwnd)


def where_is(cmd: Command) -> tuple[int, int, int, int]:
    """Its place on the screen now, after scrolling it into view. Four zeros if it has none."""
    if cmd.ref is None:
        return cmd.rect
    if isinstance(cmd.ref, tuple):
        return 0, 0, 0, 0
    _, mod = _api()
    from comtypes import COMError

    try:
        if cmd.ref.CurrentIsOffscreen:
            scroll = cmd.ref.GetCurrentPattern(SCROLL_ITEM)
            if scroll:
                scroll.QueryInterface(mod.IUIAutomationScrollItemPattern).ScrollIntoView()
                time.sleep(0.4)
        if cmd.ref.CurrentIsOffscreen:
            return 0, 0, 0, 0
        r = cmd.ref.CurrentBoundingRectangle
        return r.left, r.top, r.right, r.bottom
    except (COMError, OSError):  # the app closed or redrew that part
        return cmd.rect


def click(cmd: Command, hwnd: int = 0) -> str:
    from ctypes import wintypes as w

    x0, y0, x1, y1 = where_is(cmd)
    if x1 <= x0 or y1 <= y0:
        raise RuntimeError(f"{cmd.name!r} cannot be pressed: it is not on screen and offers no action")
    u, at, before = _user32(), w.POINT((x0 + x1) // 2, (y0 + y1) // 2), w.POINT()
    u.WindowFromPoint.argtypes, u.WindowFromPoint.restype = [w.POINT], w.HWND
    on_top = u.GetAncestor(u.WindowFromPoint(at), GA_ROOT)
    if hwnd and on_top != hwnd:
        raise RuntimeError(f"{cmd.name!r} was not clicked: {app_name(on_top)} covers it")
    u.GetCursorPos(ctypes.byref(before))
    u.SetCursorPos(at.x, at.y)
    u.mouse_event(2, 0, 0, 0, 0)
    u.mouse_event(4, 0, 0, 0, 0)
    time.sleep(0.05)
    u.SetCursorPos(before.x, before.y)
    return "click"


def focus(hwnd: int) -> bool:
    """Bring a window to the front."""
    u = _user32()
    if u.IsIconic(hwnd):
        u.ShowWindow(hwnd, 9)
    for _ in range(3):
        u.SetForegroundWindow(hwnd)
        time.sleep(0.05)
        if foreground() == hwnd:
            return True
        # Windows lets only the program that got the last input do this. Send a key that means nothing.
        u.keybd_event(0xE8, 0, 0, 0)
        u.keybd_event(0xE8, 0, 2, 0)
    return False


def dpi_aware() -> None:
    """Work in real pixels, or positions are off on scaled screens."""
    try:
        ctypes.WinDLL("user32").SetProcessDpiAwarenessContext(ctypes.c_void_p(-4))
    except (AttributeError, OSError):
        pass
