"""The ``embed(filename, content)`` entry point."""

from __future__ import annotations

import hashlib
import io
import logging
import os
from typing import Any, BinaryIO, Union
from tqdm import tqdm

from .chunking import chunk_text
from .client import VezilkaClient
from .config import Settings
from .extractors import LEGACY_OFFICE, REGISTRY, ExtractContext
from .extractors.text import extract_plain, looks_binary
from .types import EmbeddingResult, ExtractionError, Segment, UnsupportedFileType

log = logging.getLogger(__name__)

Content = Union[bytes, bytearray, memoryview, str, BinaryIO]

# Qwen3-Embedding is instruction-aware: queries get a task prefix, documents don't.
DEFAULT_QUERY_INSTRUCTION = (
    "Given a search query, retrieve relevant passages that answer the query"
)


def _read_content(content: Content) -> bytes:
    if isinstance(content, (bytes, bytearray, memoryview)):
        return bytes(content)
    if isinstance(content, str):
        return content.encode("utf-8")
    if hasattr(content, "read"):
        data = content.read()
        return data.encode("utf-8") if isinstance(data, str) else bytes(data)
    raise TypeError(
        f"content must be bytes, str or a binary stream, not {type(content).__name__}"
    )


def _basename(filename: str) -> str:
    """'samples/report.pdf' or 'C:\\docs\\report.pdf' -> 'report.pdf'."""
    return filename.replace("\\", "/").rstrip("/").rsplit("/", 1)[-1] or filename


def _extension(filename: str) -> str:
    return os.path.splitext(filename)[1].lower().lstrip(".")


class Embedder:
    """Reusable embedder. Holds one HTTP client; create once and call many times."""

    def __init__(self, settings: Settings | None = None, client: Any | None = None):
        self.settings = settings or Settings.from_env()
        self._client = client  # anything with embed_texts / ocr_image / transcribe

    @property
    def client(self):
        if self._client is None:
            self._client = VezilkaClient(self.settings)
        return self._client

    # -- extraction -----------------------------------------------------------
    def extract(self, filename: str, data: bytes) -> tuple[str, list[Segment]]:
        """Return (source_type, segments) for the file. No embedding happens here."""
        filename = _basename(filename)
        ext = _extension(filename)
        ctx = ExtractContext(
            filename=filename, settings=self.settings, get_services=lambda: self.client
        )

        if ext in REGISTRY:
            source_type, extractor = REGISTRY[ext]
            return source_type, extractor(data, ctx)

        if ext in LEGACY_OFFICE:
            raise UnsupportedFileType(
                f"{filename!r}: legacy .{ext} is not supported; convert it to .{LEGACY_OFFICE[ext]} "
                f"(e.g. `soffice --headless --convert-to {LEGACY_OFFICE[ext]} {filename}`)"
            )
        # Unknown extension: accept it only if it is clearly UTF-8 text.
        if not looks_binary(data):
            try:
                data.decode("utf-8-sig")
                log.info("%s: unknown extension .%s, treating as text", filename, ext)
                return "text", extract_plain(data, ctx)
            except UnicodeDecodeError:
                pass
        raise UnsupportedFileType(f"{filename!r}: unsupported file type '.{ext}'")

    # -- main API ---------------------------------------------------------------
    def embed(
        self,
        filename: str,
        content: Content,
        metadata: dict[str, Any] | None = None,
    ) -> list[EmbeddingResult]:
        """Extract text from the file, chunk it, and embed every chunk.

        Returns one ``EmbeddingResult`` per chunk (empty list if the file has no
        text). ``metadata`` is copied into every result's metadata.
        """
        filename = _basename(filename)  # metadata keeps only the name, never the path
        data = _read_content(content)
        if not data:
            return []
        document_id = hashlib.sha256(data).hexdigest()
        source_type, segments = self.extract(filename, data)

        s = self.settings
        pending: list[tuple[str, dict[str, Any]]] = []
        for seg_idx, seg in enumerate(segments):
            for ch in chunk_text(seg.text, s.chunk_size, s.chunk_overlap):
                pending.append(
                    (
                        ch.text,
                        {
                            **seg.metadata,
                            "segment_index": seg_idx,
                            "char_start": ch.start,
                            "char_end": ch.end,
                        },
                    )
                )
        if not pending:
            log.warning("%s: no text extracted, nothing to embed", filename)
            return []

        vectors = self.client.embed_texts([t for t, _ in tqdm(pending)])

        base = {
            **(metadata or {}),
            "document_id": document_id,
            "filename": filename,
            "extension": _extension(filename),
            "source_type": source_type,
            "model": s.embedding_model,
            "total_chunks": len(pending),
        }
        return [
            EmbeddingResult(
                text=text,
                vector=vec,
                chunk_index=i,
                metadata={**base, **meta, "embedding_dim": len(vec)},
            )
            for i, ((text, meta), vec) in enumerate(zip(pending, vectors))
        ]

    def embed_to_vector(self, filename: str, content: Content) -> bytes:
        """File in -> ``.zip`` bytes out (index.faiss + chunks.jsonl)."""
        from .vector_file import to_vector_bytes

        return to_vector_bytes(self.embed(filename, content))

    def embed_query(
        self, query: str, instruction: str = DEFAULT_QUERY_INSTRUCTION
    ) -> list[float]:
        """Embed a search query (with Qwen3-Embedding's instruction prefix)."""
        text = f"Instruct: {instruction}\nQuery: {query}" if instruction else query
        return self.client.embed_texts([text])[0]


_default: Embedder | None = None


def _get_default() -> Embedder:
    global _default
    if _default is None:
        _default = Embedder()
    return _default


def embed(
    filename: str, content: Content, metadata: dict[str, Any] | None = None
) -> list[EmbeddingResult]:
    """Embed a file. ``content`` is bytes, str, or a binary stream (e.g. ``open(f, 'rb')``)."""
    return _get_default().embed(filename, content, metadata)


def embed_to_vector(filename: str, content: Content) -> bytes:
    """Embed a file and return ``.zip`` bytes (FAISS index + chunks.jsonl)."""
    return _get_default().embed_to_vector(filename, content)


def embed_query(
    query: str, instruction: str = DEFAULT_QUERY_INSTRUCTION
) -> list[float]:
    """Embed a search query to compare against ``embed()`` results."""
    return _get_default().embed_query(query, instruction)
