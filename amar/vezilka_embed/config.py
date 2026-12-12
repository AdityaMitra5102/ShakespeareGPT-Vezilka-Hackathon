"""Settings, read from environment variables (and a .env file if present)."""

from __future__ import annotations

import os
from dataclasses import dataclass

from dotenv import find_dotenv, load_dotenv

DEFAULT_BASE_URL = "https://litellm.vezilka.ai/v1"


@dataclass
class Settings:
    api_key: str | None = None
    base_url: str = DEFAULT_BASE_URL

    embedding_model: str = "qwen3-embedding-0.6b"
    ocr_model: str = "paddleocr-v8"  # POST /v1/ocr, Mistral OCR request shape
    asr_model: str = "whisper"  # POST /v1/audio/transcriptions

    # Chunking (characters). Conservative until the model's token limit is confirmed.
    chunk_size: int = 1500
    chunk_overlap: int = 200

    # Requests
    embed_batch_size: int = 16
    timeout: float = 180.0  # the shared queue can hold a request for ~2 min
    max_retries: int = 5

    # PDF: pages with less extracted text than this are treated as scanned and OCR'd.
    pdf_min_text_chars: int = 20
    pdf_render_scale: float = 2.0  # 72 dpi * 2 = 144 dpi for OCR
    # OCR pictures embedded in .docx / .pptx (one OCR call per picture; slower).
    ocr_embedded_images: bool = False
    # Largest image side sent to OCR; bigger images are downscaled.
    max_image_side: int = 3000

    @classmethod
    def from_env(cls, **overrides) -> "Settings":
        load_dotenv(find_dotenv(usecwd=True))
        values = dict(
            api_key=os.getenv("LITELLM_API_KEY"),
            base_url=os.getenv("LITELLM_BASE_URL", DEFAULT_BASE_URL),
            embedding_model=os.getenv("VEZILKA_EMBEDDING_MODEL", cls.embedding_model),
            ocr_model=os.getenv("VEZILKA_OCR_MODEL", cls.ocr_model),
            asr_model=os.getenv("VEZILKA_ASR_MODEL", cls.asr_model),
        )
        values.update(overrides)
        return cls(**values)
