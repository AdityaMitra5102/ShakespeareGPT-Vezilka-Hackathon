"""vezilka_embed: turn any file into chunked embeddings via the VEZILKA LiteLLM endpoint.

    from vezilka_embed import embed

    with open("report.pdf", "rb") as f:
        results = embed("report.pdf", f)
    for r in results:
        print(r.chunk_index, r.metadata["page"], len(r.vector))

    # .zip bytes with index.faiss + chunks.jsonl
    from vezilka_embed import embed_to_vector, from_vector_bytes
    data = embed_to_vector("report.pdf", open("report.pdf", "rb"))
    bundle = from_vector_bytes(data)   # bundle.index, bundle.chunks, bundle.search(q)
"""

from .chunking import chunk_text
from .config import Settings
from .core import Embedder, embed, embed_query, embed_to_vector
from .extractors import SUPPORTED_EXTENSIONS
from .vector_file import (
    VectorBundle,
    build_index,
    from_vector_bytes,
    load_vector_file,
    save_vector_file,
    to_vector_bytes,
    vectors_from_bytes,
)
from .types import (
    EmbeddingResult,
    ExtractionError,
    Segment,
    UnsupportedFileType,
    VezilkaEmbedError,
)

__all__ = [
    "embed",
    "embed_query",
    "embed_to_vector",
    "VectorBundle",
    "to_vector_bytes",
    "from_vector_bytes",
    "vectors_from_bytes",
    "build_index",
    "save_vector_file",
    "load_vector_file",
    "Embedder",
    "EmbeddingResult",
    "Segment",
    "Settings",
    "chunk_text",
    "SUPPORTED_EXTENSIONS",
    "VezilkaEmbedError",
    "UnsupportedFileType",
    "ExtractionError",
]
