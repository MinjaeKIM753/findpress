"""findpress: press any button in any Windows app by typing its name."""

from .commands import Command, from_tree
from .search import search

__version__ = "0.5.0"
__all__ = ["Command", "from_tree", "search"]
