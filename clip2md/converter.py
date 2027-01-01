"""HTML to Markdown conversion, standard library only.

The goal is not to round-trip every corner of HTML. It is to turn a page that was
copied out of a browser into Markdown a person would actually paste into a
document: headings, paragraphs, lists, tables, code, quotes and links survive;
scripts, nav bars, footers and other page furniture do not.
"""

import json
import re
from html.parser import HTMLParser
from urllib.parse import urljoin

__all__ = ["convert", "Stats"]

VOID_TAGS = {
    "area", "base", "br", "col", "embed", "hr", "img", "input", "link",
    "meta", "param", "source", "track", "wbr",
}

BLOCK_TAGS = {
    "address", "article", "blockquote", "body", "caption", "dd", "details",
    "dialog", "div", "dl", "dt", "fieldset", "figcaption", "figure", "footer",
    "form", "h1", "h2", "h3", "h4", "h5", "h6", "header", "hgroup", "hr",
    "html", "li", "main", "menu", "nav", "ol", "p", "pre", "section",
    "summary", "table", "tbody", "td", "tfoot", "th", "thead", "tr", "ul",
}

# Page furniture. If it is never content, it never becomes Markdown.
SKIP_TAGS = {
    "audio", "button", "canvas", "dialog", "embed", "footer", "form", "head",
    "iframe", "input", "link", "map", "meta", "nav", "noscript", "object",
    "option", "optgroup", "select", "source", "style", "script", "svg",
    "template", "textarea", "track", "video",
}

NOISE_ROLES = {"navigation", "banner", "contentinfo", "complementary", "search"}

# A block start implicitly closes these still-open tags (real pages forget </p>).
AUTO_CLOSE = {
    "p": BLOCK_TAGS,
    "li": {"li"},
    "td": {"td", "th"},
    "th": {"td", "th"},
    "tr": {"tr", "td", "th"},
    "dt": {"dt", "dd"},
    "dd": {"dt", "dd"},
    "option": {"option"},
}

HEADINGS = {"h1": 1, "h2": 2, "h3": 3, "h4": 4, "h5": 5, "h6": 6}
TIGHT_BLOCKS = {"li", "td", "th", "dt", "dd", "figcaption", "caption", "option"}

# Survives whitespace collapsing, then becomes a real hard break (or <br>).
HARD_BREAK = "\ue000"


def _image_source(node):
    src = (node.get("src") or "").strip()
    if src and not src.lower().startswith("data:"):
        return src

    def candidates():
        for attr in ("data-src", "data-original", "data-lazy-src"):
            yield node.get(attr)
        raw = node.get("data-attrs")
        if raw:
            try:
                metadata = json.loads(raw)
            except (ValueError, RecursionError):
                return
            if isinstance(metadata, dict):
                yield metadata.get("src")

    for value in candidates():
        if not isinstance(value, str):
            continue
        value = value.strip()
        if not value or re.search(r"[\x00-\x1f<>\\]", value):
            continue
        if re.match(r"^[a-z][a-z0-9+.-]*:", value, re.I) and not re.match(
                r"^https?://", value, re.I):
            continue
        return value
    return ""



class Node(object):
    __slots__ = ("tag", "attrs", "children")

    def __init__(self, tag, attrs=None, children=None):
        self.tag = tag
        self.attrs = attrs or {}
        self.children = children if children is not None else []

    def get(self, name, default=""):
        value = self.attrs.get(name)
        return default if value is None else value


class _TreeBuilder(HTMLParser):
    def __init__(self):
        HTMLParser.__init__(self, convert_charrefs=True)
        self.root = Node("#document")
        self.stack = [self.root]

    def _open(self, tag, attrs):
        parent = self.stack[-1]
        # Close forgotten tags before opening an element they cannot contain.
        # Only tags that may be left open get popped: opening a <p> closes an
        # open <p>, but it must not close the <article> around it.
        closers = AUTO_CLOSE.get(tag)
        if closers:
            while (len(self.stack) > 1
                   and self.stack[-1].tag in AUTO_CLOSE
                   and self.stack[-1].tag in closers):
                self.stack.pop()
            parent = self.stack[-1]
        node = Node(tag, {k.lower(): (v or "") for k, v in attrs})
        parent.children.append(node)
        if tag not in VOID_TAGS:
            self.stack.append(node)

    def handle_starttag(self, tag, attrs):
        self._open(tag.lower(), attrs)

    def handle_startendtag(self, tag, attrs):
        self._open(tag.lower(), attrs)

    def handle_endtag(self, tag):
        tag = tag.lower()
        for i in range(len(self.stack) - 1, 0, -1):
            if self.stack[i].tag == tag:
                del self.stack[i:]
                return
        # Stray close tag: browsers ignore it, so do we.

    def handle_data(self, data):
        if data:
            self.stack[-1].children.append(data)


def parse_html(html):
    builder = _TreeBuilder()
    builder.feed(html)
    builder.close()
    return builder.root


def _walk(node):
    yield node
    for child in node.children:
        if isinstance(child, Node):
            for found in _walk(child):
                yield found


def _find(node, tags):
    for child in _walk(node):
        if child is not node and child.tag in tags:
            return child
    return None


def _text_of(node):
    """Raw text, no formatting, no whitespace collapsing (for <pre>)."""
    parts = []
    for child in node.children:
        if isinstance(child, str):
            parts.append(child)
        elif not _is_skipped(child):
            parts.append(_text_of(child))
    return "".join(parts)


def _is_skipped(node):
    if node.tag in SKIP_TAGS:
        return True
    role = (node.get("role") or "").strip().lower()
    return role in NOISE_ROLES


def _collapse(text):
    return re.sub(r"\s+", " ", text)


def _finish(text, br="\\\n"):
    """Collapse whitespace, then restore explicit <br> break points.

    A backslash at end of line is a hard break in CommonMark and, unlike two
    trailing spaces, it survives the trailing-whitespace cleanup in tidy().
    """
    return _collapse(text).replace(HARD_BREAK, br)


def _wrap(marker, text):
    """Emphasis around a span, keeping the span's outer spaces outside."""
    if not text.strip():
        return text
    lead = text[: len(text) - len(text.lstrip())]
    trail = text[len(text.rstrip()):]
    return lead + marker + text.strip() + marker + trail


class Stats(object):
    def __init__(self):
        self.chars_in = 0
        self.chars_out = 0
        self.links = 0
        self.images = 0
        self.tables = 0
        self.code_blocks = 0
        self.list_items = 0
        self.headings = 0
        self.noise = []

    def as_dict(self):
        return {
            "chars_in": self.chars_in,
            "chars_out": self.chars_out,
            "links": self.links,
            "images": self.images,
            "tables": self.tables,
            "code_blocks": self.code_blocks,
            "list_items": self.list_items,
            "headings": self.headings,
            "noise": sorted(set(self.noise)),
        }


class Converter(object):
    def __init__(self, base_url="", images=True, links=True):
        self.base_url = base_url or ""
        self.images = images
        self.links = links
        self.stats = Stats()
        self._noise_seen = set()

    # ---------- entry ----------
    def convert(self, html, full=False):
        self.stats = Stats()
        self._noise_seen = set()
        self.stats.chars_in = len(html or "")
        root = parse_html(html or "")
        body = _find(root, {"body"}) or root
        self._scan_noise(root)
        container = body
        if not full:
            main = _find(body, {"main"})
            container = main or _find(body, {"article"}) or body
        markdown = self.blocks(container)
        markdown = self.tidy(markdown)
        self.stats.noise = self.collect_noise()
        self.stats.chars_out = len(markdown)
        return markdown

    # ---------- block level ----------
    def blocks(self, node):
        """Render a container: group inline runs into paragraphs, keep blocks apart."""
        out, inline = [], []

        def flush():
            text = _collapse("".join(inline)).strip()
            del inline[:]
            if text:
                out.append(text)

        for child in node.children:
            if isinstance(child, Node) and child.tag in BLOCK_TAGS:
                flush()
                rendered = self.block(child)
                if rendered:
                    out.append(rendered)
            elif isinstance(child, Node) and _is_skipped(child):
                continue
            else:
                inline.append(self.inline(child))
        flush()
        return "\n\n".join(out)

    def block(self, node):
        tag = node.tag
        if _is_skipped(node):
            self._noise_seen.add(tag)
            return ""
        if tag in HEADINGS:
            self.stats.headings += 1
            text = _finish(self.inline_children(node), " ").strip()
            return ("#" * HEADINGS[tag] + " " + text) if text else ""
        if tag == "p":
            return _finish(self.inline_children(node)).strip()
        if tag in ("ul", "ol"):
            return self.list_block(node)
        if tag == "li":
            # Orphan <li> outside a list: treat as a one-item bullet list.
            return "- " + _finish(self.inline_children(node)).strip()
        if tag == "pre":
            return self.code_block(node)
        if tag == "blockquote":
            inner = self.blocks(node)
            if not inner:
                return ""
            return "\n".join("> " + line if line else ">" for line in inner.split("\n"))
        if tag == "table":
            return self.table(node)
        if tag == "hr":
            return "---"
        if tag in ("dt", "dd", "figcaption", "caption"):
            text = _finish(self.inline_children(node)).strip()
            if not text:
                return ""
            return ("**" + text + "**") if tag == "dt" else text
        if tag == "summary":
            text = _finish(self.inline_children(node)).strip()
            return ("**" + text + "**") if text else ""
        # Generic container: recurse so nested paragraphs stay paragraphs.
        return self.blocks(node)

    def inline_children(self, node):
        parts = []
        for child in node.children:
            if isinstance(child, Node) and child.tag in BLOCK_TAGS:
                # Broken markup: a block inside an inline context. Keep its text.
                parts.append(self.blocks(child))
            else:
                parts.append(self.inline(child))
        return "".join(parts)

    def code_block(self, node):
        self.stats.code_blocks += 1
        code = _text_of(node)
        code = code.replace("\r\n", "\n").replace("\r", "\n")
        code = code.strip("\n")
        lang = ""
        probe = node if node.tag == "code" else next(
            (c for c in _walk(node) if c.tag == "code"), None
        )
        if probe is not None:
            match = re.search(r"(?:language|lang)-([\w+#.-]+)", probe.get("class", ""))
            if match:
                lang = match.group(1)
        fence = "`" * max(3, _longest_backtick_run(code) + 1)
        return fence + lang + "\n" + code + "\n" + fence

    def list_block(self, node):
        ordered = node.tag == "ol"
        try:
            number = int((node.get("start") or "1").strip())
        except ValueError:
            number = 1
        lines = []
        for item in node.children:
            if not isinstance(item, Node) or item.tag != "li":
                continue
            self.stats.list_items += 1
            marker = ("%d. " % number) if ordered else "- "
            if ordered:
                number += 1
            head, nested = [], []
            for child in item.children:
                if isinstance(child, Node) and child.tag in ("ul", "ol"):
                    nested.append(self.list_block(child))
                elif isinstance(child, Node) and child.tag in BLOCK_TAGS:
                    rendered = self.block(child)
                    if rendered:
                        head.append(rendered)
                else:
                    head.append(self.inline(child))
            text = _finish(" ".join(head)).strip()
            if text:
                pad = " " * len(marker)
                text = text.replace("\n", "\n" + pad)
                lines.append(marker + text)
            else:
                lines.append(marker.rstrip())
            for block in nested:
                if block:
                    pad = " " * len(marker)
                    lines.append("\n".join(pad + line if line else pad.rstrip()
                                           for line in block.split("\n")))
        return "\n".join(lines)

    def table(self, node):
        rows = [n for n in _walk(node) if n.tag == "tr"]
        if not rows:
            return ""
        grid, aligns = [], []
        for row in rows:
            cells = [c for c in row.children if isinstance(c, Node) and c.tag in ("td", "th")]
            if not cells:
                continue
            grid.append([self._cell(c) for c in cells])
            if not aligns:
                aligns = [self._align(c) for c in cells]
        if not grid:
            return ""
        self.stats.tables += 1
        width = max(len(r) for r in grid)
        header = grid[0] + [""] * (width - len(grid[0]))
        body = [r + [""] * (width - len(r)) for r in grid[1:]]

        def line(cells):
            return "| " + " | ".join(cells) + " |"

        separator = "| " + " | ".join(
            {"left": ":--", "right": "--:", "center": ":-:"}.get(
                aligns[i] if i < len(aligns) else "", "---"
            ) for i in range(width)
        ) + " |"
        out = [line(header), separator]
        out.extend(line(r) for r in body)
        return "\n".join(out)

    def _cell(self, cell):
        text = _finish(self.inline_children(cell), "<br>").strip()
        return text.replace("|", "\\|")

    @staticmethod
    def _align(cell):
        value = (cell.get("align") or "").lower().strip()
        if value in ("left", "right", "center"):
            return value
        match = re.search(r"text-align\s*:\s*(left|right|center)", cell.get("style", ""), re.I)
        return match.group(1).lower() if match else ""

    # ---------- inline ----------
    def inline(self, node):
        if isinstance(node, str):
            return _collapse(node)
        tag = node.tag
        if _is_skipped(node):
            self._noise_seen.add(tag)
            return ""
        if tag == "br":
            return HARD_BREAK
        if tag == "img":
            return self.image(node)
        if tag in ("b", "strong"):
            return _wrap("**", self.inline_children(node))
        if tag in ("i", "em", "cite"):
            return _wrap("*", self.inline_children(node))
        if tag in ("del", "s", "strike"):
            return _wrap("~~", self.inline_children(node))
        if tag == "code":
            return self.code_span(_text_of(node))
        if tag == "a":
            return self.link(node)
        if tag in ("sup", "sub", "small", "span", "u", "mark", "time", "abbr", "q",
                   "font", "label", "var", "kbd", "samp", "ins", "bdi", "bdo"):
            return self.inline_children(node)
        if tag in BLOCK_TAGS:
            return self.blocks(node)
        return self.inline_children(node)

    def code_span(self, text):
        text = _collapse(text)
        if not text:
            return ""
        ticks = "`" * max(1, _longest_backtick_run(text) + 1)
        pad = " " if text.startswith("`") or text.endswith("`") else ""
        return ticks + pad + text + pad + ticks

    def link(self, node):
        href = (node.get("href") or "").strip()
        text = self.inline_children(node)
        if not self.links or not href:
            return text
        low = href.lower()
        if low.startswith(("javascript:", "data:", "vbscript:")):
            return text
        if href.startswith("#"):
            return text
        href = self.absolutize(href)
        label = _finish(text, " ").strip()
        if not label:
            return ""
        if " " in href or "(" in href:
            href = "<" + href + ">"
        self.stats.links += 1
        return "[" + label + "](" + href + ")"

    def image(self, node):
        src = _image_source(node) if self.images else ""
        if not src:
            return ""
        src = self.absolutize(src)
        alt = _collapse(node.get("alt") or "").strip()
        title = (node.get("title") or "").strip()
        suffix = ' "' + title.replace('"', '\\"') + '"' if title else ""
        if " " in src or "(" in src or ")" in src:
            src = "<" + src + ">"
        self.stats.images += 1
        return "![" + alt + "](" + src + suffix + ")"

    def absolutize(self, url):
        if not self.base_url or re.match(r"^[a-z][a-z0-9+.-]*:", url, re.I):
            return url
        return urljoin(self.base_url, url)

    def _scan_noise(self, node):
        """Record page furniture anywhere on the page, including outside <main>.

        Descendants of a dropped element are not walked, so a <script> inside
        <head> is not reported separately: the whole head went away.
        """
        for child in node.children:
            if not isinstance(child, Node):
                continue
            if _is_skipped(child):
                self._noise_seen.add(child.tag)
            else:
                self._scan_noise(child)

    # ---------- output ----------
    @staticmethod
    def tidy(markdown):
        text = markdown.replace("\r\n", "\n").replace("\r", "\n")
        lines = [line.rstrip() for line in text.split("\n")]
        text = "\n".join(lines)
        text = re.sub(r"\n{3,}", "\n\n", text)
        return text.strip()

    def collect_noise(self):
        return sorted(self._noise_seen)


def _longest_backtick_run(text):
    runs = re.findall(r"`+", text)
    return max((len(r) for r in runs), default=0)


def convert(html, base_url="", images=True, links=True, full=False):
    """Convert HTML to Markdown. Returns (markdown, stats)."""
    converter = Converter(base_url=base_url, images=images, links=links)
    markdown = converter.convert(html, full=full)
    return markdown, converter.stats