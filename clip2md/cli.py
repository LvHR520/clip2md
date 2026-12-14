"""clip2md command line interface."""

import argparse
import codecs
import os
import re
import sys

from . import __version__
from .converter import convert

PROG = "clip2md"


def build_parser():
    parser = argparse.ArgumentParser(
        prog=PROG,
        description="Turn HTML into clean Markdown. Reads a file, stdin or the clipboard.",
        epilog=(
            "Examples:\n"
            "  clip2md --file page.html\n"
            "  clip2md --file page.html --out page.md\n"
            "  Get-Clipboard -Raw | clip2md -\n"
            "  clip2md                     (clipboard, Windows)\n"
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument("source", nargs="?", default=None,
                        help="HTML file, or - for stdin (default: clipboard)")
    parser.add_argument("-f", "--file", dest="file", default=None,
                        help="HTML file to read (same as the positional source)")
    parser.add_argument("-o", "--out", dest="out", default=None,
                        help="write Markdown to this file instead of stdout")
    parser.add_argument("-c", "--clipboard", action="store_true",
                        help="read HTML from the Windows clipboard")
    parser.add_argument("--base-url", default="",
                        help="resolve relative links and images against this URL")
    parser.add_argument("--no-images", action="store_true",
                        help="drop images instead of keeping them")
    parser.add_argument("--no-links", action="store_true",
                        help="keep link text, drop the URLs")
    parser.add_argument("--full", action="store_true",
                        help="convert the whole page, not just <main>/<article>")
    parser.add_argument("--stats", action="store_true",
                        help="print a one-line summary to stderr")
    parser.add_argument("-V", "--version", action="version",
                        version="%s %s" % (PROG, __version__))
    return parser


def _decode(raw):
    """Decode bytes using BOM, <meta charset>, then utf-8/gb18030."""
    if raw.startswith(codecs.BOM_UTF8):
        return raw.decode("utf-8-sig")
    if raw[:2] in (codecs.BOM_UTF16_LE, codecs.BOM_UTF16_BE):
        return raw.decode("utf-16")
    head = raw[:4096].decode("ascii", "ignore")
    found = re.search(r"""charset\s*=\s*["']?([\w.-]+)""", head, re.I)
    encodings = ([found.group(1)] if found else []) + ["utf-8", "gb18030", "cp1252"]
    for encoding in encodings:
        try:
            return raw.decode(encoding)
        except (LookupError, UnicodeDecodeError):
            continue
    return raw.decode("utf-8", "replace")


def read_clipboard():
    """Return clipboard text on Windows; raise RuntimeError otherwise."""
    if os.name != "nt":
        raise RuntimeError("clipboard input is Windows-only; use --file or stdin")
    import ctypes
    from ctypes import wintypes

    CF_UNICODETEXT = 13
    user32 = ctypes.windll.user32
    kernel32 = ctypes.windll.kernel32
    user32.GetClipboardData.restype = wintypes.HANDLE
    kernel32.GlobalLock.restype = wintypes.LPVOID
    kernel32.GlobalLock.argtypes = [wintypes.HANDLE]
    kernel32.GlobalUnlock.argtypes = [wintypes.HANDLE]

    if not user32.OpenClipboard(None):
        raise RuntimeError("clipboard is locked by another application")
    try:
        handle = user32.GetClipboardData(CF_UNICODETEXT)
        if not handle:
            return ""
        pointer = kernel32.GlobalLock(handle)
        if not pointer:
            return ""
        try:
            return ctypes.wstring_at(pointer)
        finally:
            kernel32.GlobalUnlock(handle)
    finally:
        user32.CloseClipboard()


def read_source(args):
    """Return (html, label). Raises ValueError for unusable input."""
    if args.file and args.source:
        raise ValueError("give either a source argument or --file, not both")
    path = args.file or (args.source if args.source not in (None, "-") else None)

    if path:
        try:
            with open(path, "rb") as handle:
                raw = handle.read()
        except OSError as exc:
            raise ValueError("cannot read %s: %s" % (path, exc.strerror or exc))
        return _decode(raw), path

    if args.clipboard:
        try:
            return read_clipboard(), "clipboard"
        except RuntimeError as exc:
            raise ValueError(str(exc))

    if args.source == "-" or not sys.stdin.isatty():
        return _decode(sys.stdin.buffer.read()), "stdin"

    try:
        return read_clipboard(), "clipboard"
    except RuntimeError as exc:
        raise ValueError(str(exc) + " (pass --file, or pipe HTML in with '-')")


def human(n):
    return "{:,}".format(n)


def main(argv=None):
    # Windows pipes fall back to the ANSI code page; force UTF-8 so Chinese and
    # typographic punctuation reach the next program (and demo recordings) intact.
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8")
        except (AttributeError, ValueError):
            pass

    args = build_parser().parse_args(argv)
    try:
        html, label = read_source(args)
    except ValueError as exc:
        sys.stderr.write("%s: %s\n" % (PROG, exc))
        return 2

    if not html.strip():
        sys.stderr.write("%s: %s is empty, nothing to convert\n" % (PROG, label))
        return 1

    markdown, stats = convert(
        html,
        base_url=args.base_url,
        images=not args.no_images,
        links=not args.no_links,
        full=args.full,
    )

    if not markdown.strip():
        sys.stderr.write("%s: no readable content in %s (script-only or empty page)\n"
                         % (PROG, label))
        return 1

    output = markdown + "\n"
    if args.out:
        with open(args.out, "w", encoding="utf-8", newline="\n") as handle:
            handle.write(output)
        sys.stderr.write("wrote %s (%d lines, %s chars)\n"
                         % (args.out, output.count("\n"), human(len(markdown))))
    else:
        sys.stdout.write(output)
        sys.stdout.flush()

    if args.stats:
        saved = ""
        if stats.chars_in:
            percent = 100.0 * (1 - float(stats.chars_out) / stats.chars_in)
            saved = " (%+.0f%%)" % -percent if percent >= 0 else " (+%.0f%%)" % -percent
        kept = []
        if stats.headings:
            kept.append("%d headings" % stats.headings)
        if stats.links:
            kept.append("%d links" % stats.links)
        if stats.images:
            kept.append("%d images" % stats.images)
        if stats.tables:
            kept.append("%d tables" % stats.tables)
        if stats.code_blocks:
            kept.append("%d code blocks" % stats.code_blocks)
        if stats.list_items:
            kept.append("%d list items" % stats.list_items)
        sys.stderr.write("%s %s   %s chars in -> %s out%s\n"
                         % (PROG, __version__, human(stats.chars_in),
                            human(stats.chars_out), saved))
        if kept:
            sys.stderr.write("kept: %s\n" % ", ".join(kept))
        noise = stats.as_dict()["noise"]
        if noise:
            sys.stderr.write("dropped page furniture: %s\n" % ", ".join(noise))
    return 0