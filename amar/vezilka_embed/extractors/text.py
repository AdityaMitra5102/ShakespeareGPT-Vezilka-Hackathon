"""Plain text, markup and delimited text (csv/tsv)."""

from __future__ import annotations

import csv
import io
from html.parser import HTMLParser

from ..types import ExtractionError, Segment
from .base import ExtractContext
from .tabular import rows_to_segments

# Tried in order for files we *know* are text. cp1251 is the common legacy
# Windows encoding for Macedonian Cyrillic.
_ENCODINGS = ("utf-8-sig", "utf-16", "cp1251")


def looks_binary(data: bytes) -> bool:
    return b"\x00" in data[:8192] and not data.startswith((b"\xff\xfe", b"\xfe\xff"))


def decode_text(data: bytes, strict: bool = False) -> str:
    """Decode bytes to str. ``strict`` = UTF-8 only (used for unknown extensions)."""
    if strict:
        if looks_binary(data):
            raise ExtractionError("content looks binary")
        return data.decode("utf-8-sig")
    for enc in _ENCODINGS:
        if enc == "utf-16" and not data.startswith((b"\xff\xfe", b"\xfe\xff")):
            continue
        try:
            return data.decode(enc)
        except UnicodeDecodeError:
            continue
    return data.decode("utf-8", errors="replace")


def extract_plain(data: bytes, ctx: ExtractContext) -> list[Segment]:
    text = decode_text(data).replace("\r\n", "\n")
    return [Segment(text, {"extractor": "text"})]


class _HTMLText(HTMLParser):
    _SKIP = {"script", "style", "noscript", "template"}
    _BLOCK = {
        "p",
        "div",
        "br",
        "li",
        "tr",
        "h1",
        "h2",
        "h3",
        "h4",
        "h5",
        "h6",
        "section",
        "article",
        "table",
        "ul",
        "ol",
        "header",
        "footer",
        "pre",
    }

    def __init__(self):
        super().__init__()
        self.parts: list[str] = []
        self._skip_depth = 0

    def handle_starttag(self, tag, attrs):
        if tag in self._SKIP:
            self._skip_depth += 1
        elif tag in self._BLOCK:
            self.parts.append("\n")

    def handle_endtag(self, tag):
        if tag in self._SKIP and self._skip_depth:
            self._skip_depth -= 1
        elif tag in self._BLOCK:
            self.parts.append("\n")

    def handle_data(self, data):
        if not self._skip_depth:
            self.parts.append(data)


def extract_html(data: bytes, ctx: ExtractContext) -> list[Segment]:
    parser = _HTMLText()
    parser.feed(decode_text(data))
    lines = (" ".join(line.split()) for line in "".join(parser.parts).splitlines())
    text, blank = [], False
    for line in lines:
        if line:
            text.append(line)
            blank = False
        elif not blank:
            text.append("")
            blank = True
    return [Segment("\n".join(text).strip(), {"extractor": "html"})]


def extract_delimited(data: bytes, ctx: ExtractContext) -> list[Segment]:
    text = decode_text(data)
    delimiter = "\t" if ctx.filename.lower().endswith(".tsv") else None
    if delimiter is None:
        try:
            delimiter = csv.Sniffer().sniff(text[:4096], delimiters=",;\t|").delimiter
        except csv.Error:
            delimiter = ","
    rows = [
        (i, [c.strip() for c in row])
        for i, row in enumerate(
            csv.reader(io.StringIO(text), delimiter=delimiter), start=1
        )
        if any(c.strip() for c in row)
    ]
    return rows_to_segments(
        rows, ctx.settings.chunk_size, base_meta={"extractor": "csv"}
    )
