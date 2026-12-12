"""Shared context passed to every extractor."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Callable, Protocol

from ..config import Settings


class RemoteServices(Protocol):
    """What extractors need from the endpoint (VezilkaClient satisfies this)."""

    def ocr_image(self, image_bytes: bytes, mime: str = "image/png") -> str: ...

    def transcribe(self, audio_bytes: bytes, filename: str) -> str: ...


@dataclass
class ExtractContext:
    filename: str
    settings: Settings
    # Lazily created so purely local files (txt, docx...) never need an API key.
    get_services: Callable[[], RemoteServices]

    @property
    def services(self) -> RemoteServices:
        return self.get_services()
