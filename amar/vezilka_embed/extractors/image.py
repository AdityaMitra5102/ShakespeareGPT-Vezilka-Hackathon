"""Images -> text via OCR (paddleocr-v8)."""

from __future__ import annotations

import io

from PIL import Image, ImageOps, ImageSequence

from ..types import ExtractionError, Segment
from .base import ExtractContext


def prepare_for_ocr(img: Image.Image, max_side: int) -> tuple[bytes, str]:
    """Fix orientation, downscale, re-encode as PNG (or JPEG for photos)."""
    img = ImageOps.exif_transpose(img)
    if max(img.size) > max_side:
        img.thumbnail((max_side, max_side))
    if img.mode not in ("RGB", "L"):
        background = Image.new("RGB", img.size, "white")
        rgba = img.convert("RGBA")
        background.paste(rgba, mask=rgba.split()[-1])
        img = background
    buf = io.BytesIO()
    if img.mode == "RGB" and img.width * img.height > 2_000_000:
        img.save(buf, format="JPEG", quality=90)
        return buf.getvalue(), "image/jpeg"
    img.save(buf, format="PNG", optimize=True)
    return buf.getvalue(), "image/png"


def ocr_image_bytes(data: bytes, ctx: ExtractContext) -> str:
    """OCR a single image given as raw bytes (any Pillow-readable format)."""
    try:
        img = Image.open(io.BytesIO(data))
        img.load()
    except Exception as exc:  # noqa: BLE001 - Pillow raises many types
        raise ExtractionError(f"cannot read image: {exc}") from exc
    payload, mime = prepare_for_ocr(img, ctx.settings.max_image_side)
    return ctx.services.ocr_image(payload, mime)


def extract_image(data: bytes, ctx: ExtractContext) -> list[Segment]:
    try:
        img = Image.open(io.BytesIO(data))
    except Exception as exc:  # noqa: BLE001
        raise ExtractionError(f"cannot read image {ctx.filename!r}: {exc}") from exc

    extractor = ctx.settings.ocr_model
    n_frames = getattr(img, "n_frames", 1)
    # Multi-page TIFFs (scans) -> one segment per page. Animated GIF/WebP -> first frame only.
    multipage = n_frames > 1 and (img.format or "").upper() == "TIFF"
    frames = ImageSequence.Iterator(img) if multipage else [img]

    segments = []
    for page_no, frame in enumerate(frames, start=1):
        payload, mime = prepare_for_ocr(frame.copy(), ctx.settings.max_image_side)
        text = ctx.services.ocr_image(payload, mime)
        meta = {"extractor": extractor}
        if multipage:
            meta["page"] = page_no
        segments.append(Segment(text, meta))
    return segments
