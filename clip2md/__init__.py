"""clip2md - clean Markdown from HTML, no dependencies."""

from .converter import Stats, convert

__version__ = "0.2.0"
__all__ = ["convert", "Stats", "__version__"]