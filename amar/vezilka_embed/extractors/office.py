"""Word (.docx), Excel (.xlsx/.xlsm) and PowerPoint (.pptx).

Legacy binary formats (.doc/.xls/.ppt) are not supported: convert them to the
OOXML formats first (e.g. ``soffice --headless --convert-to docx file.doc``).
"""

from __future__ import annotations

import io
import logging
import zipfile
from datetime import date, datetime, time

from ..types import ExtractionError, Segment
from .base import ExtractContext
from .image import ocr_image_bytes
from .tabular import rows_to_segments

log = logging.getLogger(__name__)


def _open_error(kind: str, ctx: ExtractContext, exc: Exception) -> ExtractionError:
    return ExtractionError(f"cannot open {kind} file {ctx.filename!r}: {exc}")


def _ocr_pictures(
    blobs: list[bytes], ctx: ExtractContext, base_meta: dict
) -> list[Segment]:
    segments = []
    for n, blob in enumerate(blobs, start=1):
        try:
            text = ocr_image_bytes(blob, ctx)
        except ExtractionError as exc:  # e.g. EMF/WMF vector images Pillow can't read
            log.info("skipping embedded picture %d in %s: %s", n, ctx.filename, exc)
            continue
        if text.strip():
            segments.append(
                Segment(
                    text,
                    {
                        **base_meta,
                        "extractor": ctx.settings.ocr_model,
                        "image_index": n,
                    },
                )
            )
    return segments


# -- Word ----------------------------------------------------------------------
def extract_docx(data: bytes, ctx: ExtractContext) -> list[Segment]:
    import docx
    from docx.table import Table
    from docx.text.paragraph import Paragraph

    try:
        doc = docx.Document(io.BytesIO(data))
    except (zipfile.BadZipFile, KeyError, ValueError) as exc:
        raise _open_error("Word", ctx, exc) from exc

    def table_text(table: Table) -> str:
        rows = []
        for row in table.rows:
            cells, prev = [], None
            for cell in row.cells:
                if cell._tc is prev:  # merged cells repeat the same element
                    continue
                prev = cell._tc
                cells.append(" ".join(cell.text.split()))
            if any(cells):
                rows.append(" | ".join(cells))
        return "\n".join(rows)

    blocks: list[str] = []
    for item in doc.iter_inner_content():  # paragraphs and tables in document order
        if isinstance(item, Paragraph):
            if item.text.strip():
                blocks.append(item.text.strip())
        elif isinstance(item, Table):
            t = table_text(item)
            if t:
                blocks.append(t)

    segments = [Segment("\n\n".join(blocks), {"extractor": "docx"})]

    if ctx.settings.ocr_embedded_images:
        blobs = [
            rel.target_part.blob
            for rel in doc.part.rels.values()
            if not rel.is_external and "image" in rel.reltype
        ]
        segments += _ocr_pictures(blobs, ctx, {})
    return segments


# -- PowerPoint ------------------------------------------------------------------
def extract_pptx(data: bytes, ctx: ExtractContext) -> list[Segment]:
    from pptx import Presentation
    from pptx.enum.shapes import MSO_SHAPE_TYPE

    try:
        prs = Presentation(io.BytesIO(data))
    except (zipfile.BadZipFile, KeyError, ValueError) as exc:
        raise _open_error("PowerPoint", ctx, exc) from exc

    def shape_texts(shapes, pictures: list[bytes]):
        for shape in shapes:
            if shape.shape_type == MSO_SHAPE_TYPE.GROUP:
                yield from shape_texts(shape.shapes, pictures)
                continue
            if shape.has_text_frame and shape.text_frame.text.strip():
                yield shape.text_frame.text.strip()
            if getattr(shape, "has_table", False) and shape.has_table:
                rows = [
                    " | ".join(" ".join(c.text.split()) for c in row.cells)
                    for row in shape.table.rows
                ]
                yield "\n".join(r for r in rows if r.strip(" |"))
            if shape.shape_type == MSO_SHAPE_TYPE.PICTURE:
                try:
                    pictures.append(shape.image.blob)
                except Exception:  # noqa: BLE001 - linked/missing images
                    pass

    total = len(prs.slides)
    segments: list[Segment] = []
    for idx, slide in enumerate(prs.slides, start=1):
        pictures: list[bytes] = []
        parts = list(shape_texts(slide.shapes, pictures))
        if slide.has_notes_slide:
            notes = (
                slide.notes_slide.notes_text_frame.text.strip()
                if slide.notes_slide.notes_text_frame
                else ""
            )
            if notes:
                parts.append(f"Notes: {notes}")
        meta = {"slide": idx, "total_slides": total, "extractor": "pptx"}
        segments.append(Segment("\n\n".join(parts), meta))
        if ctx.settings.ocr_embedded_images and pictures:
            segments += _ocr_pictures(
                pictures, ctx, {"slide": idx, "total_slides": total}
            )
    return segments


# -- Excel -----------------------------------------------------------------------
def _cell_str(value) -> str:
    if value is None:
        return ""
    if isinstance(value, datetime):
        return (
            value.isoformat(sep=" ", timespec="minutes")
            if value.time() != time()
            else value.date().isoformat()
        )
    if isinstance(value, (date, time)):
        return value.isoformat()
    if isinstance(value, float) and value.is_integer():
        return str(int(value))
    return " ".join(str(value).split())


def extract_xlsx(data: bytes, ctx: ExtractContext) -> list[Segment]:
    import openpyxl

    try:
        wb = openpyxl.load_workbook(io.BytesIO(data), read_only=True, data_only=True)
    except (zipfile.BadZipFile, KeyError, ValueError, OSError) as exc:
        raise _open_error("Excel", ctx, exc) from exc

    segments: list[Segment] = []
    try:
        for ws in wb.worksheets:
            rows = []
            for row_no, row in enumerate(ws.iter_rows(values_only=True), start=1):
                cells = [_cell_str(v) for v in row]
                while cells and not cells[-1]:
                    cells.pop()
                if any(cells):
                    rows.append((row_no, cells))
            segments += rows_to_segments(
                rows,
                ctx.settings.chunk_size,
                base_meta={"sheet": ws.title, "extractor": "xlsx"},
            )
    finally:
        wb.close()
    return segments
