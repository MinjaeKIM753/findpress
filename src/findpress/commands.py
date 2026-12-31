"""Turn a UI Automation tree into a flat list of things you can press.

The tree is a plain dict, so this module runs and is tested on any OS.
Node keys: role, name, id, cls, rect, enabled, offscreen, keys, help, press, process, ref, children.
`press` is true when the app says the element can be clicked, whatever its role.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, replace
from typing import Any

from . import icons

PRESSABLE = {
    "Button", "SplitButton", "MenuItem", "TabItem", "CheckBox", "RadioButton",
    "ComboBox", "Hyperlink", "ListItem", "TreeItem", "Edit",
}
# Roles whose name is worth showing as "where" a command lives.
PLACES = {"Menu", "MenuBar", "MenuItem", "ToolBar", "Tab", "TabItem", "Group", "Tree", "List", "Pane"}


@dataclass
class Command:
    name: str
    role: str
    where: tuple[str, ...] = ()
    aliases: tuple[str, ...] = ()
    keys: str = ""
    enabled: bool = True
    offscreen: bool = False
    rect: tuple[int, int, int, int] = (0, 0, 0, 0)
    process: str = ""
    in_page: bool = False
    """Inside a web page or document, not in the frame around it."""
    unnamed: bool = False
    """The app gave no name. `name` was made from its id or its place in the window."""
    near: str = ""
    """Text beside it, filled in when several buttons share a name."""
    click: bool = False
    """Press with a real mouse click. The app offers no other way, or its own way is not reliable."""
    ref: Any = None
    """Whatever the reader needs to press it later. Not used here."""

    @property
    def label(self) -> str:
        return " > ".join((*self.where, self.name)) + (f" ({self.near})" if self.near else "")

    @property
    def is_text(self) -> bool:
        """Only words on the screen. It may or may not react to a click."""
        return self.role in ("Text", "Seen")


def clean(name: str | None) -> str:
    """'&Save As...\\tCtrl+S' -> 'Save As'"""
    text = (name or "").split("\t")[0].replace("&&", "\0").replace("&", "").replace("\0", "&")
    return " ".join(text.split()).rstrip(".… ").strip()


def name_from_id(ident: str | None) -> str:
    """'openNotifications' -> 'open notifications'. Ids made by a machine give ''."""
    text = re.sub(r"([a-z])([A-Z])", r"\1 \2", ident or "")
    words = re.split(r"[^A-Za-z]+", text)
    generic = {"", "view", "button", "btn", "icon", "id", "ember", "react", "root", "radix", "mat", "r"}
    if re.search(r"\d{2,}|[0-9a-f]{8}|:", text) or all(w.lower() in generic for w in words) or len(text) > 40:
        return ""
    return " ".join(w.lower() for w in words if w)


def place_in(rect: tuple, window: tuple) -> tuple[str, str]:
    """Where it sits in the window, in English and Korean."""
    def third(a: int, b: int, low: int, high: int) -> int:
        return min(2, max(0, 3 * ((a + b) // 2 - low) // max(high - low, 1)))

    x, y = third(rect[0], rect[2], window[0], window[2]), third(rect[1], rect[3], window[1], window[3])
    if x == y == 1:
        return "center", "가운데"
    return (" ".join(w for w in (("top", "", "bottom")[y], ("left", "", "right")[x]) if w),
            " ".join(w for w in (("오른쪽", "", "왼쪽")[2 - x], ("위", "", "아래")[y]) if w))


def _holds_pressable(node: dict) -> bool:
    return any(c["role"] in PRESSABLE or c.get("press") or _holds_pressable(c) for c in node.get("children", ()))


def _text_nodes(node: dict) -> list[dict]:
    out = []
    for child in node.get("children", ()):
        if child["role"] == "Text":
            out.append(child)
        elif child["role"] not in PRESSABLE:
            out += _text_nodes(child)
    return out


def _idents(node: dict) -> list[str]:
    """Class names and ids of a node and what is inside it. Makers often name icons there."""
    out = [node.get("cls") or "", node.get("id") or ""]
    for child in node.get("children", ()):
        out += _idents(child)
    return [i for i in out if i]


def _after_icon(name: str) -> tuple[str, ...]:
    """'display_settings Console' -> 'Console'. Google's icon font draws the first word as a picture."""
    found = re.match(r"[a-z0-9]+(?:_[a-z0-9]+)+ (.+)", name)
    return (found[1],) if found else ()


def _readable(text: str) -> bool:
    """False for '', an emoji, or a character from an icon font."""
    return any(c.isalnum() for c in text)


def from_tree(root: dict, korean: bool = False) -> list[Command]:
    out: list[Command] = []
    title = clean(root.get("name"))
    window = tuple(root.get("rect") or (0, 0, 0, 0))

    def add(node: dict, name: str, where: tuple[str, ...], in_page: bool, **more: Any) -> None:
        out.append(Command(**{
            "name": name, "role": node["role"], "where": where, "keys": node.get("keys") or "",
            "enabled": node.get("enabled", True), "offscreen": node.get("offscreen", False),
            "rect": tuple(node.get("rect") or (0, 0, 0, 0)), "process": node.get("process") or "",
            "in_page": in_page, "ref": node.get("ref"), **more}))

    def add_unnamed(node: dict, drawn: str, where: tuple[str, ...], in_page: bool) -> None:
        en, ko = place_in(tuple(node.get("rect") or (0, 0, 0, 0)), window)
        en, ko = f"icon, {en}", f"아이콘, {ko}"
        known = icons.meaning(drawn, _idents(node))
        if known:
            name, aliases = known[1] if korean else known[0], [known[0], known[1], *known[2].split()]
        else:
            name, aliases = name_from_id(node.get("id")) or (ko if korean else en), []
        aliases = tuple(a for a in dict.fromkeys((*aliases, drawn, en, ko)) if a and a != name)
        add(node, name, where, in_page, aliases=aliases, unnamed=True)

    def walk(node: dict, where: tuple[str, ...], in_page: bool, inside: bool) -> None:
        role, name = node["role"], clean(node.get("name"))
        texts = _text_nodes(node)
        if role in PRESSABLE:
            words = [clean(t.get("name")) for t in texts]
            shown = next((t for t in (name, *words, clean(node.get("help"))) if _readable(t)), "")
            if shown:
                aliases = tuple(dict.fromkeys(
                    t for t in (*_after_icon(shown), *words, clean(node.get("help"))) if _readable(t) and t != shown))
                add(node, shown, where, in_page, aliases=aliases)
            elif role not in ("Edit", "ListItem", "TreeItem"):
                add_unnamed(node, name or "".join(words), where, in_page)
            inside = True
        # A web page can put one click handler around a whole section. That is not a button.
        elif node.get("press") and not _holds_pressable(node):
            readable = [t for t in texts if _readable(clean(t.get("name")))]
            for t in readable:
                # Click the words themselves: the page may look at what exactly was clicked.
                add({**node, "rect": t.get("rect") or node.get("rect"), "ref": t.get("ref") or node.get("ref")},
                    clean(t["name"]), where, in_page, click=True)
            if not readable:
                if _readable(name):
                    add(node, name, where, in_page)
                else:
                    add_unnamed(node, name, where, in_page)
            inside = True
        elif role == "Text" and not inside and _readable(name) and len(name) <= 80:
            add(node, name, where, in_page, click=True)
        inner = where
        if role in PLACES and name and name != title and (not where or where[-1] != name):
            inner = (*where, name)
        for child in node.get("children", ()):
            walk(child, inner, in_page or role == "Document", inside)

    walk(root, (), False, False)
    return tell_apart(out)


def _inside(rect: tuple, x: float, y: float) -> bool:
    return rect[0] <= x <= rect[2] and rect[1] <= y <= rect[3]


def add_seen(commands: list[Command], phrases: list[tuple[str, tuple]], window: tuple) -> list[Command]:
    """Add what OCR read: as another name of the button it is drawn on, or on its own."""
    out = [replace(c) for c in commands]
    area = max((window[2] - window[0]) * (window[3] - window[1]), 1)
    boxes = [(c, (c.rect[2] - c.rect[0]) * (c.rect[3] - c.rect[1])) for c in out if not c.offscreen]
    boxes = sorted((b for b in boxes if 0 < b[1] < area / 6), key=lambda b: b[1])
    drawn: dict[int, list[str]] = {}
    for text, rect in phrases:
        text = clean(text)
        if not _readable(text):
            continue
        x, y = (rect[0] + rect[2]) / 2, (rect[1] + rect[3]) / 2
        home = next((c for c, _ in boxes if _inside(c.rect, x, y)), None)
        if home is None:
            if len(text) > 1:
                out.append(Command(text, "Seen", rect=rect, click=True, process=out[0].process if out else ""))
        elif not home.is_text:
            drawn.setdefault(id(home), []).append(text)
    for c in out:
        words = " ".join(drawn.get(id(c), []))
        # One character read on an icon is mostly a misread icon.
        if not words or (c.unnamed and len(words) < 2) or squeeze(words) in squeeze(c.name):
            continue
        if c.unnamed:
            c.name, c.unnamed, c.aliases = words, False, (c.name, *c.aliases)
        else:
            c.aliases = (words, *(a for a in c.aliases if a != words))
    return tell_apart(out)


def squeeze(text: str) -> str:
    return "".join(ch for ch in text.lower() if ch.isalnum())


def tell_apart(commands: list[Command]) -> list[Command]:
    """Three buttons called Remove: note the text beside each."""
    names: dict[str, int] = {}
    for c in commands:
        if not c.is_text:
            names[c.name] = names.get(c.name, 0) + 1
    texts = [c for c in commands if c.is_text]
    for c in commands:
        if c.is_text or names[c.name] < 2 or c.rect[2] <= c.rect[0]:
            continue
        middle, height = (c.rect[1] + c.rect[3]) / 2, c.rect[3] - c.rect[1]
        row = [t for t in texts if t.rect[1] <= middle <= t.rect[3] and t.rect[2] <= c.rect[0] + 2]
        above = [t for t in texts if 0 <= c.rect[1] - t.rect[3] < 3 * height and t.rect[0] < c.rect[2]
                 and t.rect[2] > c.rect[0] - 4 * height]
        best = max(row, key=lambda t: t.rect[2], default=None) or max(above, key=lambda t: t.rect[3], default=None)
        c.near = best.name[:40] if best else ""
    return commands
