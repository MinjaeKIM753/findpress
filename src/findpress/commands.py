"""Turn a UI Automation tree into a flat list of things you can press.

The tree is a plain dict, so this module runs and is tested on any OS.
Node keys: role, name, id, cls, rect, enabled, offscreen, keys, help, ref, children.
"""

from __future__ import annotations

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
    ref: Any = None
    """Whatever the reader needs to press it later. Not used here."""

    @property
    def label(self) -> str:
        return " > ".join((*self.where, self.name))


def clean(name: str | None) -> str:
    """'&Save As...\\tCtrl+S' -> 'Save As'"""
    text = (name or "").split("\t")[0].replace("&&", "\0").replace("&", "").replace("\0", "&")
    return " ".join(text.split()).rstrip(".… ").strip()


def _texts(node: dict) -> list[str]:
    out = []
    for child in node.get("children", ()):
        if child["role"] == "Text":
            out.append(clean(child.get("name")))
        elif child["role"] not in PRESSABLE:
            out += _texts(child)
    # Icon fonts put private-use characters here. Nobody types those.
    return [t for t in out if t and not all(0xE000 <= ord(c) <= 0xF8FF for c in t)]


def from_tree(root: dict) -> list[Command]:
    out: list[Command] = []
    title = clean(root.get("name"))

    def walk(node: dict, where: tuple[str, ...]) -> None:
        role, name = node["role"], clean(node.get("name"))
        if role in PRESSABLE:
            texts = _texts(node)
            shown = name or (texts[0] if texts else "") or clean(node.get("help"))
            if shown:
                out.append(Command(
                    name=shown, role=role, where=where,
                    aliases=tuple(dict.fromkeys(t for t in (*texts, clean(node.get("help"))) if t and t != shown)),
                    keys=node.get("keys") or "", enabled=node.get("enabled", True),
                    offscreen=node.get("offscreen", False), ref=node.get("ref"),
                ))
        inner = where
        if role in PLACES and name and name != title and (not where or where[-1] != name):
            inner = (*where, name)
        for child in node.get("children", ()):
            walk(child, inner)

    walk(root, ())
    return out
