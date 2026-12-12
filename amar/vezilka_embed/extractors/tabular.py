"""Turn table rows into segments that each repeat the header row.

A spreadsheet chunk without its header is hard to understand (and to embed),
so every segment starts with the header line followed by as many data rows as
fit in ``max_chars``.
"""

from __future__ import annotations

from ..types import Segment


def _line(cells: list[str]) -> str:
    return " | ".join(cells).rstrip(" |")


def rows_to_segments(
    rows: list[tuple[int, list[str]]],
    max_chars: int,
    base_meta: dict | None = None,
) -> list[Segment]:
    """``rows`` = [(row_number, cells), ...] with empty rows already removed."""
    if not rows:
        return []
    base_meta = dict(base_meta or {})
    header_no, header_cells = rows[0]
    header = _line(header_cells)
    body = rows[1:]
    if not body:
        return [
            Segment(header, {**base_meta, "row_start": header_no, "row_end": header_no})
        ]

    segments: list[Segment] = []
    lines: list[str] = []
    start = end = None
    size = len(header)
    for row_no, cells in body:
        line = _line(cells)
        if lines and size + 1 + len(line) > max_chars:
            segments.append(_make(header, lines, start, end, base_meta))
            lines, size = [], len(header)
        if not lines:
            start = row_no
        lines.append(line)
        end = row_no
        size += 1 + len(line)
    if lines:
        segments.append(_make(header, lines, start, end, base_meta))
    return segments


def _make(header, lines, start, end, meta) -> Segment:
    return Segment(
        "\n".join([header, *lines]),
        {**meta, "row_start": start, "row_end": end, "has_header": True},
    )
