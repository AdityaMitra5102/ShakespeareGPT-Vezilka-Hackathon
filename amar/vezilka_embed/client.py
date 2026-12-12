"""Thin wrapper over the VEZILKA LiteLLM endpoint (OpenAI-compatible).

The endpoint is shared by all teams and allows one request in flight per model,
so every call for a given model is serialised through a process-wide lock.
Transient errors (429/5xx/timeouts) are retried with backoff by the OpenAI SDK.
"""

from __future__ import annotations

import base64
import logging
import threading
from collections import defaultdict

from openai import OpenAI

from .config import Settings
from .types import VezilkaEmbedError

log = logging.getLogger(__name__)

_model_locks: dict[str, threading.Lock] = defaultdict(threading.Lock)
_locks_guard = threading.Lock()


def _lock_for(model: str) -> threading.Lock:
    with _locks_guard:
        return _model_locks[model]


class VezilkaClient:
    def __init__(self, settings: Settings):
        if not settings.api_key:
            raise VezilkaEmbedError(
                "LITELLM_API_KEY is not set. Put it in a git-ignored .env file or the environment."
            )
        self.settings = settings
        self._openai = OpenAI(
            base_url=settings.base_url,
            api_key=settings.api_key,
            timeout=settings.timeout,
            max_retries=settings.max_retries,
        )

    # -- embeddings ---------------------------------------------------------
    def embed_texts(self, texts: list[str]) -> list[list[float]]:
        model = self.settings.embedding_model
        vectors: list[list[float]] = []
        size = max(1, self.settings.embed_batch_size)
        for i in range(0, len(texts), size):
            batch = texts[i : i + size]
            with _lock_for(model):
                resp = self._openai.embeddings.create(model=model, input=batch)
            data = sorted(resp.data, key=lambda d: d.index)
            if len(data) != len(batch):
                raise VezilkaEmbedError(
                    f"Embedding endpoint returned {len(data)} vectors for {len(batch)} inputs"
                )
            vectors.extend(list(d.embedding) for d in data)
        return vectors

    # -- OCR ----------------------------------------------------------------
    def ocr_image(self, image_bytes: bytes, mime: str = "image/png") -> str:
        """OCR one image with paddleocr-v8 (POST /v1/ocr). Returns markdown text."""
        model = self.settings.ocr_model
        b64 = base64.b64encode(image_bytes).decode("ascii")
        body = {
            "model": model,
            "document": {"type": "image_url", "image_url": f"data:{mime};base64,{b64}"},
        }
        with _lock_for(model):
            payload = self._openai.post(
                "/ocr", body=body, cast_to=object
            )  # parsed JSON
        if not isinstance(payload, dict):
            raise VezilkaEmbedError(f"unexpected OCR response: {str(payload)[:200]}")
        pages = payload.get("pages") or []
        return "\n\n".join((p.get("markdown") or "").strip() for p in pages).strip()

    # -- speech-to-text -----------------------------------------------------
    def transcribe(self, audio_bytes: bytes, filename: str) -> str:
        model = self.settings.asr_model
        with _lock_for(model):
            resp = self._openai.audio.transcriptions.create(
                model=model, file=(filename, audio_bytes)
            )
        return (getattr(resp, "text", None) or "").strip()
