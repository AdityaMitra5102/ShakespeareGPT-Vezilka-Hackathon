"""PDF -> text, one segment per page.

Pages with a real text layer are read locally (fast, free). Pages with little or
no text that contain an image (scans, photos of documents) are rendered and OCR'd.
"""

from __future__ import annotations

import logging

import pypdfium2 as pdfium
import pypdfium2.raw as pdfium_c

from ..types import ExtractionError, Segment
from .base import ExtractContext
from .image import prepare_for_ocr

log = logging.getLogger(__name__)


def _has_images(page) -> bool:
    return any(
        True
        for _ in page.get_objects(filter=[pdfium_c.FPDF_PAGEOBJ_IMAGE], max_depth=2)
    )


def extract_pdf(data: bytes, ctx: ExtractContext) -> list[Segment]:
    s = ctx.settings
    try:
        pdf = pdfium.PdfDocument(data)
    except pdfium.PdfiumError as exc:
        raise ExtractionError(f"cannot open PDF {ctx.filename!r}: {exc}") from exc

    segments: list[Segment] = []
    try:
        total = len(pdf)
        for i in range(total):
            page = pdf[i]
            try:
                textpage = page.get_textpage()
                text = (
                    textpage.get_text_range().replace("\r\n", "\n").replace("\r", "\n")
                )
                textpage.close()
                meta = {"page": i + 1, "total_pages": total, "extractor": "pdf-text"}

                if len(text.strip()) < s.pdf_min_text_chars and _has_images(page):
                    log.info(
                        "%s page %d has no text layer; running OCR", ctx.filename, i + 1
                    )
                    bitmap = page.render(scale=s.pdf_render_scale)
                    payload, mime = prepare_for_ocr(bitmap.to_pil(), s.max_image_side)
                    text = ctx.services.ocr_image(payload, mime)
                    meta["extractor"] = s.ocr_model
                segments.append(Segment(text, meta))
            finally:
                page.close()
    finally:
        pdf.close()
    return segments
