"""Decode a DataMatrix from an actual image and parse it with OUR GS1 parser. FR-41.

The verifier reads the rendered image, never the encoder's input. It reports whether the symbol is
really GS1 (FNC1 in first position) and not a plain DataMatrix that merely contains text looking
like '(01)…', a trap observed during the Phase 0 spike.
"""

import io
from dataclasses import dataclass

import zxingcpp
from PIL import Image

from labeltwin.domain.gs1 import GS1Error, parse_element_string


class BarcodeNotFound(Exception):
    """No DataMatrix could be decoded from the image."""


@dataclass(frozen=True)
class DecodedSymbol:
    symbology_identifier: str  # ']d2' = GS1 DataMatrix (FNC1 first); ']d1' = plain ECC200
    is_gs1: bool
    raw: str  # decoded payload, GS (0x1D) after variable-length fields
    decoder_hri: str  # the decoder's own human-readable rendering, for display only
    elements: dict[str, str] | None  # parsed by our parser; None if not GS1
    parse_error: str | None
    # where the symbol sits in the image, in pixels (x0, y0, x1, y1); used by artwork comparison
    position: tuple[float, float, float, float] | None = None


def decode_gs1_datamatrix(png: bytes) -> DecodedSymbol:
    image = Image.open(io.BytesIO(png))
    results = zxingcpp.read_barcodes(image, formats=zxingcpp.barcode_formats_from_str("DataMatrix"))
    if not results:
        raise BarcodeNotFound("no DataMatrix symbol decoded from the image")
    if len(results) > 1:
        raise BarcodeNotFound(f"expected one DataMatrix, found {len(results)}")
    r = results[0]
    is_gs1 = r.content_type == zxingcpp.ContentType.GS1
    raw = bytes(r.bytes).decode("latin-1")
    elements: dict[str, str] | None = None
    error: str | None = None
    if is_gs1:
        try:
            elements = parse_element_string(raw)
        except GS1Error as exc:
            error = str(exc)
    p = r.position
    corners = (p.top_left, p.top_right, p.bottom_left, p.bottom_right)
    xs, ys = [float(c.x) for c in corners], [float(c.y) for c in corners]
    return DecodedSymbol(
        symbology_identifier=str(r.symbology_identifier),
        is_gs1=is_gs1,
        raw=raw,
        decoder_hri=str(r.text),
        elements=elements,
        parse_error=error,
        position=(min(xs), min(ys), max(xs), max(ys)),
    )
