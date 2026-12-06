"""Pixel-only identity readers for the simulated catheter line."""

import io
import re
from pathlib import Path

import pymupdf
import zxingcpp

from labeltwin.manufacturing.linecheck import _qr_png, pack_image

MOCK_QR_PREFIX = "VS-MOCK-1|"
SKU = re.compile(r"[A-Za-z0-9_-]{1,60}")
TESSDATA = Path(__file__).with_name("tessdata")


def mock_token_png(sku: str) -> bytes:
    if not SKU.fullmatch(sku):
        raise ValueError("Invalid mock SKU")
    return _qr_png(MOCK_QR_PREFIX + sku)


def read_token(data: bytes, kind: str) -> str | None:
    symbols = zxingcpp.read_barcodes(pack_image(data, kind))
    if len(symbols) != 1 or symbols[0].format != zxingcpp.BarcodeFormat.QRCode:
        return None
    text = str(symbols[0].text)
    prefix, separator, sku = text.partition("|")
    return sku if prefix + separator == MOCK_QR_PREFIX and SKU.fullmatch(sku) else None


def ocr_text(data: bytes, kind: str, *, header_only: bool = False) -> str:
    image = pack_image(data, kind).convert("RGB")
    if header_only:
        image = image.crop((0, 0, image.width, max(1, image.height // 2)))
    stream = io.BytesIO()
    image.save(stream, "PNG")
    pixels = pymupdf.Pixmap(stream.getvalue())  # type: ignore[no-untyped-call]
    pixels.set_dpi(300, 300)  # type: ignore[no-untyped-call]
    raster_pdf = pixels.pdfocr_tobytes(language="eng", tessdata=str(TESSDATA))  # type: ignore[no-untyped-call]
    with pymupdf.open(stream=raster_pdf, filetype="pdf") as doc:  # type: ignore[no-untyped-call]
        return str(doc[0].get_text())


def read_gauge(data: bytes, kind: str) -> tuple[str, int | None]:
    text = ocr_text(data, kind, header_only=True)
    matches = re.findall(r"(?<![\w.,-])(\d{1,2})\s*Fr\b", text, re.IGNORECASE)
    return text, int(matches[0]) if len(matches) == 1 else None
