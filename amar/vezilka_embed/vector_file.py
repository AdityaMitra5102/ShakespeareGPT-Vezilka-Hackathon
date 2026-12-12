"""The output format: a ``.zip`` with the FAISS index and the chunks.

    report.zip
      ├── index.faiss    faiss.serialize_index(IndexFlatIP(512)); row i = chunk i
      └── chunks.jsonl   one JSON object per line: {"chunk_index", "text", "metadata"}

The vectors are unit-normalised, so inner product (IP) equals cosine similarity.
Everything is built in memory; nothing touches disk unless you call
``save_vector_file``.
"""

from __future__ import annotations

import io
import json
import os
import zipfile
from dataclasses import dataclass, field
from typing import Any, Iterable, Sequence

import faiss
import numpy as np

from .types import EmbeddingResult

DEFAULT_DIM = 512  # qwen3-embedding-0.6b on the VEZILKA endpoint
INDEX_NAME = "index.faiss"
CHUNKS_NAME = "chunks.jsonl"


@dataclass
class VectorBundle:
    """A loaded output ``.zip``: the FAISS index plus the chunk for each row."""

    index: faiss.Index
    chunks: list[dict[str, Any]] = field(default_factory=list)

    def __len__(self) -> int:
        return self.index.ntotal

    @property
    def vectors(self) -> np.ndarray:
        """All vectors as a float32 array of shape (n_chunks, dim)."""
        if not self.index.ntotal:
            return np.empty((0, self.index.d), dtype="float32")
        return self.index.reconstruct_n(0, self.index.ntotal)

    def search(
        self, query_vector: Sequence[float], k: int = 5
    ) -> list[tuple[float, dict[str, Any]]]:
        """Top-k chunks for a query vector (e.g. from ``embed_query``): [(score, chunk), ...]."""
        if not self.index.ntotal:
            return []
        q = np.asarray([query_vector], dtype="float32")
        scores, ids = self.index.search(q, min(k, self.index.ntotal))
        return [
            (float(s), self.chunks[i]) for s, i in zip(scores[0], ids[0]) if i != -1
        ]


def build_index(
    vectors: Iterable[Sequence[float]] | Iterable[EmbeddingResult],
    dim: int = DEFAULT_DIM,
) -> faiss.Index:
    """In-memory FAISS index (exact search, cosine via inner product)."""
    rows = [v.vector if isinstance(v, EmbeddingResult) else v for v in vectors]
    index = faiss.IndexFlatIP(len(rows[0]) if rows else dim)
    if rows:
        m = np.ascontiguousarray(np.asarray(rows, dtype="float32"))
        if m.ndim != 2:
            raise ValueError("all vectors must have the same length")
        index.add(m)
    return index


def to_vector_bytes(
    results: Sequence[EmbeddingResult], dim: int = DEFAULT_DIM
) -> bytes:
    """EmbeddingResults -> ``.zip`` bytes (index.faiss + chunks.jsonl)."""
    index_bytes = faiss.serialize_index(build_index(results, dim)).tobytes()
    chunks_jsonl = "".join(
        json.dumps(
            {"chunk_index": r.chunk_index, "text": r.text, "metadata": r.metadata},
            ensure_ascii=False,
            default=str,
        )
        + "\n"
        for r in results
    )
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr(INDEX_NAME, index_bytes)
        zf.writestr(CHUNKS_NAME, chunks_jsonl)
    return buf.getvalue()


def from_vector_bytes(data: bytes) -> VectorBundle:
    """``.zip`` bytes -> VectorBundle(index, chunks)."""
    with zipfile.ZipFile(io.BytesIO(data)) as zf:
        index = faiss.deserialize_index(
            np.frombuffer(zf.read(INDEX_NAME), dtype="uint8")
        )
        lines = zf.read(CHUNKS_NAME).decode("utf-8").splitlines()
    chunks = [json.loads(line) for line in lines if line.strip()]
    if len(chunks) != index.ntotal:
        raise ValueError(
            f"corrupt vector zip: {index.ntotal} vectors but {len(chunks)} chunks"
        )
    return VectorBundle(index, chunks)


def vectors_from_bytes(data: bytes) -> np.ndarray:
    """``.zip`` bytes -> float32 array of shape (n_chunks, dim)."""
    return from_vector_bytes(data).vectors


def save_vector_file(path: str | os.PathLike, data: bytes) -> None:
    with open(path, "wb") as f:
        f.write(data)


def load_vector_file(path: str | os.PathLike) -> VectorBundle:
    with open(path, "rb") as f:
        return from_vector_bytes(f.read())
