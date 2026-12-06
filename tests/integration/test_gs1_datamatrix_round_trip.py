"""Phase 0 exit test: real GS1 DataMatrix round trip (FR-33, FR-41, ADR-004).

Encode with Zint -> PNG bytes -> decode the actual image with zxing-cpp -> parse with our parser.
"""

import io

import numpy as np
import pytest
import zxingcpp
from PIL import Image

from labeltwin.authoring.barcode import render_gs1_datamatrix
from labeltwin.domain.gs1 import GS, GS1Error
from labeltwin.verification.barcode import BarcodeNotFound, decode_gs1_datamatrix

HRI = "(01)00614141702015(17)281130(10)DEMO-LOT-001"
EXPECTED = {"01": "00614141702015", "17": "281130", "10": "DEMO-LOT-001"}


def test_gs1_datamatrix_round_trip() -> None:
    barcode = render_gs1_datamatrix(HRI)
    decoded = decode_gs1_datamatrix(barcode.png)
    assert decoded.is_gs1, "must be a GS1 DataMatrix (FNC1 first), not plain text"
    assert decoded.symbology_identifier == "]d2"
    assert decoded.elements == EXPECTED
    assert decoded.parse_error is None


def test_symbol_is_square_with_quiet_zone() -> None:
    """Rectangular DMRE symbols are poorly supported by scanners: always square."""
    barcode = render_gs1_datamatrix(HRI)
    rows, cols = barcode.modules
    assert rows == cols
    image = Image.open(io.BytesIO(barcode.png)).convert("L")
    w, h = image.size
    assert w == h
    border = [image.getpixel((x, 0)) for x in range(w)] + [image.getpixel((0, y)) for y in range(h)]
    assert min(border) == 255, "quiet zone: the outer edge must be white"


def test_variable_field_first_gets_fnc1_separator() -> None:
    """A lot before fixed fields needs an FNC1 separator, which decodes as GS (0x1D)."""
    barcode = render_gs1_datamatrix("(10)LOT7(01)00614141702015")
    decoded = decode_gs1_datamatrix(barcode.png)
    assert GS in decoded.raw
    assert decoded.elements == {"10": "LOT7", "01": "00614141702015"}


def test_encoder_rejects_bad_check_digit() -> None:
    """Fail closed: Zint only warns on a bad check digit, so our wrapper must raise."""
    with pytest.raises(GS1Error):
        render_gs1_datamatrix("(01)00614141702016(17)281130")


def test_deliberately_invalid_code_is_caught_by_the_verifier() -> None:
    """Fault-injection path (check_gs1=False): the verifier reports the bad check digit."""
    barcode = render_gs1_datamatrix("(01)00614141702016(17)281130", check_gs1=False)
    decoded = decode_gs1_datamatrix(barcode.png)
    assert decoded.is_gs1
    assert decoded.elements is None
    assert decoded.parse_error is not None and "check digit" in decoded.parse_error


def test_plain_datamatrix_is_not_mistaken_for_gs1() -> None:
    """The spike found that plain DataMatrix text '(01)…' decodes to GS1-looking text."""
    plain = zxingcpp.create_barcode(HRI, zxingcpp.BarcodeFormat.DataMatrix)
    image = Image.fromarray(np.asarray(plain.to_image(scale=8)))
    buf = io.BytesIO()
    image.save(buf, format="PNG")
    decoded = decode_gs1_datamatrix(buf.getvalue())
    assert decoded.is_gs1 is False
    assert decoded.elements is None


def test_image_without_barcode_raises() -> None:
    buf = io.BytesIO()
    Image.new("L", (100, 100), 255).save(buf, format="PNG")
    with pytest.raises(BarcodeNotFound):
        decode_gs1_datamatrix(buf.getvalue())


def test_rendering_is_deterministic() -> None:
    """I-8: identical input gives identical bytes."""
    assert render_gs1_datamatrix(HRI).png == render_gs1_datamatrix(HRI).png
