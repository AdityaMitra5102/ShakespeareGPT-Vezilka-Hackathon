"""Extension -> extractor registry."""

from __future__ import annotations

from typing import Callable

from ..types import Segment
from .audio import extract_audio
from .base import ExtractContext
from .image import extract_image
from .office import extract_docx, extract_pptx, extract_xlsx
from .pdf import extract_pdf
from .text import extract_delimited, extract_html, extract_plain

Extractor = Callable[[bytes, ExtractContext], list[Segment]]

_TEXT_EXTS = {
    "txt",
    "text",
    "md",
    "markdown",
    "rst",
    "log",
    "json",
    "jsonl",
    "ndjson",
    "xml",
    "yaml",
    "yml",
    "toml",
    "ini",
    "cfg",
    "conf",
    "env",
    "tex",
    "srt",
    "vtt",
    "py",
    "js",
    "ts",
    "tsx",
    "jsx",
    "java",
    "kt",
    "c",
    "h",
    "cpp",
    "hpp",
    "cs",
    "go",
    "rs",
    "rb",
    "php",
    "swift",
    "scala",
    "sql",
    "sh",
    "bash",
    "zsh",
    "ps1",
    "r",
    "m",
    "css",
    "scss",
    "vue",
    "svelte",
    "dart",
    "lua",
    "pl",
}
_HTML_EXTS = {"html", "htm", "xhtml"}
_DELIMITED_EXTS = {"csv", "tsv"}
_IMAGE_EXTS = {"png", "jpg", "jpeg", "jfif", "webp", "bmp", "gif", "tif", "tiff"}
_AUDIO_EXTS = {
    "mp3",
    "wav",
    "m4a",
    "ogg",
    "oga",
    "flac",
    "webm",
    "mp4",
    "mpeg",
    "mpga",
    "aac",
    "opus",
}

# extension -> (source_type, extractor)
REGISTRY: dict[str, tuple[str, Extractor]] = {
    **{e: ("text", extract_plain) for e in _TEXT_EXTS},
    **{e: ("html", extract_html) for e in _HTML_EXTS},
    **{e: ("table", extract_delimited) for e in _DELIMITED_EXTS},
    **{e: ("image", extract_image) for e in _IMAGE_EXTS},
    **{e: ("audio", extract_audio) for e in _AUDIO_EXTS},
    "pdf": ("pdf", extract_pdf),
    "docx": ("word", extract_docx),
    "docm": ("word", extract_docx),
    "pptx": ("presentation", extract_pptx),
    "pptm": ("presentation", extract_pptx),
    "xlsx": ("spreadsheet", extract_xlsx),
    "xlsm": ("spreadsheet", extract_xlsx),
}

LEGACY_OFFICE = {"doc": "docx", "xls": "xlsx", "ppt": "pptx"}

SUPPORTED_EXTENSIONS = frozenset(REGISTRY)

__all__ = [
    "REGISTRY",
    "SUPPORTED_EXTENSIONS",
    "LEGACY_OFFICE",
    "ExtractContext",
    "Extractor",
]
