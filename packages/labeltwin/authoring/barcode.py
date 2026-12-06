"""GS1 DataMatrix encoding with Zint (ADR-004). FR-33.

Always a SQUARE symbol (rectangular DMRE symbols are poorly supported by scanners) with a quiet
zone. Zint only *warns* on GS1 data errors such as a bad check digit, so any warning is treated as a
failure here: fail closed.
"""

import io
from dataclasses import dataclass

import numpy as np
import zint
from PIL import Image

from labeltwin.domain.gs1 import GS1Error, parse_hri


@dataclass(frozen=True)
class BarcodeImage:
    png: bytes
    modules: tuple[int, int]  # (rows, columns) of the DataMatrix symbol
    hri: str


def render_gs1_datamatrix(
    hri: str, *, px_per_module: int = 8, quiet_zone_modules: int = 2, check_gs1: bool = True
) -> BarcodeImage:
    """Encode an HRI string like '(01)00614141702015(17)281130(10)LOT1' as a GS1 DataMatrix PNG.

    check_gs1=False skips validation. It exists ONLY so the fault injector can produce deliberately
    invalid codes for negative tests; production authoring must never pass it.
    """
    if check_gs1:
        parse_hri(hri)  # our own validation first; Zint's checks are a second line
    symbol = zint.Symbol()
    symbol.symbology = zint.Symbology.DATAMATRIX
    mode = zint.InputMode.GS1 | zint.InputMode.GS1PARENS
    if not check_gs1:
        mode |= zint.InputMode.GS1NOCHECK
    symbol.input_mode = mode
    symbol.option_3 = zint.DataMatrixOptions.SQUARE
    symbol.whitespace_width = quiet_zone_modules
    symbol.whitespace_height = quiet_zone_modules
    symbol.scale = px_per_module / 2  # Zint draws 2 px per module at scale 1.0 (observed)
    symbol.encode(hri)
    if symbol.errtxt:
        raise GS1Error(f"Zint rejected the data: {symbol.errtxt}")
    symbol.buffer()
    rgb = np.asarray(symbol.bitmap, dtype=np.uint8)
    image = Image.fromarray(rgb).convert("L")
    buf = io.BytesIO()
    image.save(buf, format="PNG")  # no timestamps or text chunks: deterministic bytes
    return BarcodeImage(png=buf.getvalue(), modules=(symbol.rows, symbol.width), hri=hri)
