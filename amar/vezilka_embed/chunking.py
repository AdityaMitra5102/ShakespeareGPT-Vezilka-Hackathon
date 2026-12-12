"""Split text into overlapping chunks on natural boundaries.

Works on character offsets so every chunk knows exactly where it came from
(``char_start``/``char_end`` within its segment).
"""

from __future__ import annotations

from dataclasses import dataclass

# Coarsest to finest. Separators stay attached to the piece before them.
SEPARATORS = ("\n\n", "\n", ". ", "? ", "! ", "; ", ", ", " ")


@dataclass(frozen=True)
class Chunk:
    text: str
    start: int
    end: int


def _split(
    text: str, start: int, end: int, size: int, seps: tuple[str, ...]
) -> list[tuple[int, int]]:
    if end - start <= size:
        return [(start, end)]
    for i, sep in enumerate(seps):
        if text.find(sep, start, end) == -1:
            continue
        pieces, pos = [], start
        while pos < end:
            hit = text.find(sep, pos, end)
            nxt = end if hit == -1 else hit + len(sep)
            pieces.append((pos, nxt))
            pos = nxt
        out: list[tuple[int, int]] = []
        for s, e in pieces:
            out.extend(
                _split(text, s, e, size, seps[i + 1 :]) if e - s > size else [(s, e)]
            )
        return out
    return [
        (s, min(s + size, end)) for s in range(start, end, size)
    ]  # no separator: hard cut


def chunk_text(text: str, size: int = 1500, overlap: int = 200) -> list[Chunk]:
    if size <= 0:
        raise ValueError("size must be positive")
    overlap = max(0, min(overlap, size // 2))
    if not text.strip():
        return []

    spans = _split(text, 0, len(text), size, SEPARATORS)
    raw: list[tuple[int, int]] = []
    i = 0
    while i < len(spans):
        cur_start = spans[i][0]
        j = i
        while j + 1 < len(spans) and spans[j + 1][1] - cur_start <= size:
            j += 1
        cur_end = spans[j][1]
        raw.append((cur_start, cur_end))
        if j + 1 >= len(spans):
            break
        # Start the next chunk at the earliest span that keeps the overlap within budget.
        k = j + 1
        while k - 1 > i and cur_end - spans[k - 1][0] <= overlap:
            k -= 1
        # The overlap must leave room for at least one new span, or we'd loop on old text.
        if spans[j + 1][1] - spans[k][0] > size:
            k = j + 1
        i = k

    chunks = []
    for s, e in raw:
        piece = text[s:e]
        lead = len(piece) - len(piece.lstrip())
        trail = len(piece) - len(piece.rstrip())
        if e - s - lead - trail <= 0:
            continue
        chunks.append(Chunk(piece.strip(), s + lead, e - trail))
    return chunks
