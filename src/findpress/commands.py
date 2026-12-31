"""Turn a UI Automation tree into a flat list of things you can press.

The tree is a plain dict, so this module runs and is tested on any OS.
Node keys: role, name, id, cls, rect, enabled, offscreen, keys, help, press, process, ref, children.
`press` is true when the app says the element can be clicked, whatever its role.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any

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
    ref: Any = None
    """Whatever the reader needs to press it later. Not used here."""

    @property
    def label(self) -> str:
        return " > ".join((*self.where, self.name))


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


def _texts(node: dict) -> list[str]:
    out = []
    for child in node.get("children", ()):
        if child["role"] == "Text":
            out.append(clean(child.get("name")))
        elif child["role"] not in PRESSABLE:
            out += _texts(child)
    # Icon fonts put private-use characters here. Nobody types those.
    return [t for t in out if t and not all(0xE000 <= ord(c) <= 0xF8FF for c in t)]


def from_tree(root: dict, korean: bool = False) -> list[Command]:
    out: list[Command] = []
    title = clean(root.get("name"))
    window = tuple(root.get("rect") or (0, 0, 0, 0))

    def walk(node: dict, where: tuple[str, ...], in_page: bool) -> None:
        role, name = node["role"], clean(node.get("name"))
        # A web page can put one click handler around a whole section. That is not a button.
        if role in PRESSABLE or (node.get("press") and not _holds_pressable(node)):
            texts, rect = _texts(node), tuple(node.get("rect") or (0, 0, 0, 0))
            shown = name or (texts[0] if texts else "") or clean(node.get("help"))
            unnamed = not shown and role not in ("Edit", "ListItem", "TreeItem")
            if unnamed:
                en, ko = place_in(rect, window)
                en, ko = f"icon, {en}", f"아이콘, {ko}"
                guess = name_from_id(node.get("id"))
                shown = guess or (ko if korean else en)
                texts = [en, ko]
            if shown:
                out.append(Command(
                    name=shown, role=role, where=where,
                    aliases=tuple(dict.fromkeys(t for t in (*texts, clean(node.get("help"))) if t and t != shown)),
                    keys=node.get("keys") or "", enabled=node.get("enabled", True),
                    offscreen=node.get("offscreen", False), rect=rect,
                    process=node.get("process") or "", unnamed=unnamed, in_page=in_page, ref=node.get("ref"),
                ))
        inner = where
        if role in PLACES and name and name != title and (not where or where[-1] != name):
            inner = (*where, name)
        for child in node.get("children", ()):
            walk(child, inner, in_page or role == "Document")

    walk(root, (), False)
    return out
