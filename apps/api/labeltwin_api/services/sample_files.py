"""Sample files for the two upload screens (FR-79): made from the label that a variant requires
today, with known changes. Synthetic, marked as samples on the screen, never stored or recorded.
The download is an ordinary file: the checks get it the same way as any other upload.
"""

import io
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from PIL import Image
from sqlalchemy.orm import Session

from labeltwin.authoring.render import Layout, RenderedLabel, pdf_to_png
from labeltwin.authoring.symbols import drawable
from labeltwin.domain.gs1 import gtin_check_digit
from labeltwin.evaluation import mutations as M
from labeltwin.evaluation.photo import Pose, take
from labeltwin.rules.loader import Dataset
from labeltwin_api.services.upload_check import Required, required_artwork, required_content
from labeltwin_api.services.workflow import WorkflowError

POSE = Pose(1060, yaw=13, pitch=-7, roll=-6, seed=11)
NOTE = "Simulated photo of a sample label"


@dataclass(frozen=True)
class Sample:
    id: str
    use: str  # check, compare
    title: str
    what: str
    form: str  # pdf, png, jpg, photo
    change: str  # none, missing, symbol, product, edited


SAMPLES = (
    Sample("correct-pdf", "check", "Correct label", "PDF", "pdf", "none"),
    Sample("missing-pdf", "check", "One statement is missing", "PDF", "pdf", "missing"),
    Sample("correct-photo", "check", "Correct label", "Simulated phone photo", "photo", "none"),
    Sample("symbol-png", "check", "One symbol is wrong", "PNG picture", "png", "symbol"),
    Sample("product-photo", "check", "Barcode of another product", "Simulated phone photo",
           "photo", "product"),
    Sample("edited-pdf", "compare", "Revised artwork with several changes", "PDF", "pdf", "edited"),
    Sample("edited-photo", "compare", "The same changes on a printed label",
           "Simulated phone photo", "photo", "edited"),
    Sample("symbol-jpg", "compare", "Only a symbol was changed", "JPG picture", "jpg", "symbol"),
    Sample("same-png", "compare", "Nothing was changed", "PNG picture", "png", "none"),
)  # fmt: skip
MEDIA = {"pdf": "application/pdf", "png": "image/png", "jpg": "image/jpeg", "photo": "image/jpeg"}


def listing() -> list[dict[str, str]]:
    return [{"id": s.id, "use": s.use, "title": s.title, "what": s.what} for s in SAMPLES]


def _symbol(pdf: bytes, layout: Layout, req: Required) -> bytes:
    key = next((p.element_key for p in layout.placed if p.symbol_bbox is not None), None)
    if key is None:
        raise WorkflowError(404, "NOT_FOUND", "this label has no symbol to change")
    now = next(s.symbol_key for s in req.plan.slots if s.element_key == key)
    other = next(s for s in ("STERILE_R", *sorted(drawable())) if s != now)
    return M.wrong_symbol_image(pdf, layout, key, other)


def _missing(pdf: bytes, layout: Layout, req: Required) -> bytes:
    phrases = [p.element_key for p in layout.placed if p.kind == "phrase"]
    if not phrases:
        raise WorkflowError(404, "NOT_FOUND", "this label has no statement to leave out")
    return M.remove_element(pdf, layout, phrases[-1])


def _hri(req: Required) -> str:
    return next(s.text for s in req.plan.slots if s.kind == "barcode")


def _product(pdf: bytes, layout: Layout, req: Required) -> bytes:
    """A valid product number that belongs to no product here."""
    body = "0061414179999"
    return M.wrong_di(pdf, layout, _hri(req), f"{body}{gtin_check_digit(body)}")


def _edited(pdf: bytes, layout: Layout, req: Required) -> bytes:
    """A changed company text, a missing statement, another symbol and another printed lot (that
    line is set again, so it also moves)."""
    out = pdf
    texts = [p for p in layout.placed if p.kind == "text" and p.element_key.startswith("MANUF")]
    for p in texts[:1]:
        line = " ".join(p.lines)
        out = M.replace_text(out, layout, p.element_key, line.replace("Zenith", "Zenit"))
    out = _missing(out, layout, req)
    out = _symbol(out, layout, req)
    return M.alter_hri(out, layout, _hri(req), "DEMO-LOT-007")


CHANGES: dict[str, Callable[[bytes, Layout, Required], bytes]] = {
    "none": lambda pdf, layout, req: pdf,
    "missing": _missing,
    "symbol": _symbol,
    "product": _product,
    "edited": _edited,
}


def _artwork(session: Session, ds: Dataset, variant_id: str) -> tuple[Required, RenderedLabel]:
    req = required_content(session, ds, variant_id, None)
    art = required_artwork(req)
    if art is None:
        raise WorkflowError(409, "NO_ARTWORK", "the required label cannot be drawn")
    return req, art


def approved(session: Session, ds: Dataset, variant_id: str) -> bytes:
    """The unchanged label of today: the approved side of the comparison samples."""
    return _artwork(session, ds, variant_id)[1].pdf


def make(session: Session, ds: Dataset, variant_id: str, sample_id: str) -> tuple[bytes, str]:
    sample = next((s for s in SAMPLES if s.id == sample_id), None)
    if sample is None:
        raise WorkflowError(404, "NOT_FOUND", f"no sample {sample_id!r}")
    req, art = _artwork(session, ds, variant_id)
    pdf = CHANGES[sample.change](art.pdf, art.layout, req)
    return _as(sample.form, pdf), MEDIA[sample.form]


def _as(form: str, pdf: bytes) -> bytes:
    if form == "pdf":
        return pdf
    png = pdf_to_png(pdf)
    if form == "png":
        return png
    if form == "photo":
        return take(png, POSE, (1600, 1150), NOTE)[0]
    buf = io.BytesIO()
    options: dict[str, Any] = {"quality": 88, "dpi": (300, 300)}
    Image.open(io.BytesIO(png)).convert("RGB").save(buf, format="JPEG", **options)
    return buf.getvalue()
