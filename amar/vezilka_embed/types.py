"""Public data types."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass
class EmbeddingResult:
    """One embedded chunk of a document.

    All chunks of the same file share ``metadata["document_id"]`` (sha256 of the
    raw bytes), so results can be grouped back into documents.
    """

    text: str
    vector: list[float]
    chunk_index: int
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass
class Segment:
    """A piece of extracted text with location info (page, slide, sheet...).

    Extractors return segments; the chunker splits each segment further, so a
    chunk never crosses a page/slide/sheet boundary and keeps its location.
    """

    text: str
    metadata: dict[str, Any] = field(default_factory=dict)


class VezilkaEmbedError(Exception):
    """Base error for this package."""


class UnsupportedFileType(VezilkaEmbedError):
    """The file extension is not supported and the content is not decodable text."""


class ExtractionError(VezilkaEmbedError):
    """Text could not be extracted from the file."""
