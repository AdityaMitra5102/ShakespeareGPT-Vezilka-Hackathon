"""Audio -> text via speech-to-text (whisper)."""

from __future__ import annotations

from ..types import Segment
from .base import ExtractContext


def extract_audio(data: bytes, ctx: ExtractContext) -> list[Segment]:
    text = ctx.services.transcribe(data, ctx.filename)
    return [Segment(text, {"extractor": ctx.settings.asr_model})]
