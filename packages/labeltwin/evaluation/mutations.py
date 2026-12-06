"""Fault injector shared by judge mode (Phase 4) and the benchmark (Phase 5). benchmark.md §2.

Artwork faults are applied AFTER rendering, to the finished PDF bytes, by this module only; the
verifier never sees how a fault was made. Input faults (UNKNOWN_FACT, CONFLICT_FACT) are returned
as change specs, because they are wrong data, not wrong artwork.
"""

import io
from enum import StrEnum

import numpy as np
import pymupdf
import zxingcpp
from PIL import Image

from labeltwin.authoring.barcode import render_gs1_datamatrix
from labeltwin.authoring.render import Layout
from labeltwin.authoring.symbols import cell_rect, grid_rect, symbol_pattern
from labeltwin.compiler.changes import ChangeSpec, parse_change
from labeltwin.domain.gs1 import parse_hri


class Fault(StrEnum):
    REMOVE_ELEMENT = "REMOVE_ELEMENT"  # delete a required phrase/symbol caption from the artwork
    CORRUPT_GTIN = "CORRUPT_GTIN"  # barcode GTIN with a wrong check digit (HRI left intact)
    WRONG_DI = "WRONG_DI"  # valid barcode carrying another product's GTIN
    DROP_PI = "DROP_PI"  # barcode without the production identifier (lot/expiry)
    PLAIN_DATAMATRIX = "PLAIN_DATAMATRIX"  # looks like GS1 text but no FNC1 (not GS1)
    SWAP_FILE = "SWAP_FILE"  # a different file substituted for the approved artifact
    UNKNOWN_FACT = "UNKNOWN_FACT"  # input fault: a needed fact becomes unknown
    CONFLICT_FACT = "CONFLICT_FACT"  # input fault: PLM and ERP disagree
    # Phase 5 additions (benchmark T1)
    HRI_MISMATCH = "HRI_MISMATCH"  # printed human-readable text differs from the barcode
    REPLACE_TEXT = "REPLACE_TEXT"  # an element's printed text replaced (wrong symbol/language)
    DAMAGE_BARCODE = "DAMAGE_BARCODE"  # part of the symbol blanked out (visual corruption)
    # Review fix 2 (ADR-022): judge mode and tests only; not part of the frozen T1 generator
    WRONG_SYMBOL_IMAGE = "WRONG_SYMBOL_IMAGE"  # another symbol's picture, caption unchanged


def _save(doc: pymupdf.Document) -> bytes:
    data: bytes = doc.tobytes(garbage=3, deflate=True, no_new_id=True)
    return data


def remove_element(pdf: bytes, layout: Layout, element_key: str) -> bytes:
    placed = next(p for p in layout.placed if p.element_key == element_key)
    with pymupdf.open(stream=pdf, filetype="pdf") as doc:
        page = doc[0]
        page.add_redact_annot(pymupdf.Rect(*placed.bbox), fill=(1, 1, 1))
        page.apply_redactions(images=pymupdf.PDF_REDACT_IMAGE_NONE)
        return _save(doc)


def _overlay_barcode(pdf: bytes, layout: Layout, png: bytes) -> bytes:
    assert layout.barcode_bbox is not None
    rect = pymupdf.Rect(*layout.barcode_bbox)
    with pymupdf.open(stream=pdf, filetype="pdf") as doc:
        page = doc[0]
        page.draw_rect(rect, color=None, fill=(1, 1, 1))
        page.insert_image(rect, stream=png)
        return _save(doc)


def corrupt_gtin(pdf: bytes, layout: Layout, hri: str) -> bytes:
    """Flip the GTIN check digit inside the barcode only; the printed HRI keeps the right one."""
    elements = parse_hri(hri)
    gtin = elements["01"]
    bad = gtin[:-1] + str((int(gtin[-1]) + 1) % 10)
    bad_hri = hri.replace(f"(01){gtin}", f"(01){bad}")
    return _overlay_barcode(pdf, layout, render_gs1_datamatrix(bad_hri, check_gs1=False).png)


def wrong_di(pdf: bytes, layout: Layout, hri: str, other_gtin: str) -> bytes:
    gtin = parse_hri(hri)["01"]
    return _overlay_barcode(pdf, layout, render_gs1_datamatrix(hri.replace(gtin, other_gtin)).png)


def drop_pi(pdf: bytes, layout: Layout, hri: str) -> bytes:
    gtin = parse_hri(hri)["01"]
    return _overlay_barcode(pdf, layout, render_gs1_datamatrix(f"(01){gtin}").png)


def plain_datamatrix(pdf: bytes, layout: Layout, hri: str) -> bytes:
    """A plain (non-GS1) DataMatrix whose text merely looks like '(01)…'."""
    code = zxingcpp.create_barcode(hri, zxingcpp.BarcodeFormat.DataMatrix)
    img = Image.fromarray(np.asarray(code.to_image(scale=8)))
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return _overlay_barcode(pdf, layout, buf.getvalue())


def unknown_fact(fact_key: str, sku: str) -> ChangeSpec:
    return parse_change({"type": "facts", "skus": [sku], "set": {fact_key: None}})


def conflict_fact(
    sku: str, field_key: str = "length_cm", plm: int = 20, erp: int = 25
) -> ChangeSpec:
    return parse_change(
        {
            "type": "observations",
            "sku": sku,
            "field_key": field_key,
            "values": {"PLM": plm, "ERP": erp},
        }
    )


def _write_text(
    page: pymupdf.Page, bbox: tuple[float, float, float, float], text: str, size: float
) -> None:
    """Redact a box and write new text into it, shrinking the font until it fits."""
    rect = pymupdf.Rect(*bbox)
    page.add_redact_annot(rect, fill=(1, 1, 1))
    page.apply_redactions(images=pymupdf.PDF_REDACT_IMAGE_NONE)
    while size >= 3.0:
        if page.insert_textbox(rect, text, fontsize=size, fontname="helv") >= 0:
            return
        size -= 0.5
    page.insert_text((rect.x0, rect.y1 - 1), text, fontsize=3.0, fontname="helv")


def replace_text(pdf: bytes, layout: Layout, element_key: str, new_text: str) -> bytes:
    """Print different text in an element's box (wrong symbol caption, wrong language, ...)."""
    placed = next(p for p in layout.placed if p.element_key == element_key)
    with pymupdf.open(stream=pdf, filetype="pdf") as doc:
        _write_text(doc[0], placed.bbox, new_text, placed.size)
        return _save(doc)


def alter_hri(pdf: bytes, layout: Layout, hri: str, new_lot: str = "DEMO-LOT-999") -> bytes:
    """Change the printed lot in the human-readable text only; the barcode keeps the real one."""
    assert layout.hri_bbox is not None
    lot = parse_hri(hri).get("10")
    altered = hri.replace(f"(10){lot}", f"(10){new_lot}") if lot else hri + f"(10){new_lot}"
    size = next(p.size for p in layout.placed if p.kind == "barcode")
    with pymupdf.open(stream=pdf, filetype="pdf") as doc:
        _write_text(doc[0], layout.hri_bbox, altered.replace("(", " (").strip(), size)
        return _save(doc)


def damage_barcode(pdf: bytes, layout: Layout, fraction: float = 0.6) -> bytes:
    """Blank the right part of the symbol (smudge/print failure): it should no longer decode."""
    assert layout.barcode_bbox is not None
    x0, top, x1, bottom = layout.barcode_bbox
    rect = pymupdf.Rect(x1 - (x1 - x0) * fraction, top, x1, bottom)
    with pymupdf.open(stream=pdf, filetype="pdf") as doc:
        doc[0].draw_rect(rect, color=None, fill=(1, 1, 1))
        return _save(doc)


def wrong_symbol_image(
    pdf: bytes, layout: Layout, element_key: str, other_symbol: str | None
) -> bytes:
    """Draw another symbol's pattern (or nothing, if None) in the element's symbol box. The
    caption and every other text stays exactly as approved: only the picture is wrong."""
    placed = next(p for p in layout.placed if p.element_key == element_key)
    if placed.kind != "symbol":
        raise ValueError(f"{element_key} is not a symbol element")
    x0, top = placed.bbox[0], placed.bbox[1]
    with pymupdf.open(stream=pdf, filetype="pdf") as doc:
        page = doc[0]
        page.draw_rect(pymupdf.Rect(*grid_rect(x0, top)), color=None, fill=(1, 1, 1))
        for cell in sorted(symbol_pattern(other_symbol)) if other_symbol else []:
            page.draw_rect(pymupdf.Rect(*cell_rect(x0, top, cell)), color=None, fill=(0, 0, 0))
        return _save(doc)
