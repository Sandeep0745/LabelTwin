"""Check an uploaded PICTURE of a label against what a variant requires (FR-79, ADR-049).

The page is checked by `upload_check` as a scan (text by OCR, barcode decoded). Then every part the
OCR could not settle, above all the symbols, is compared with the required artwork as a picture.

A picture can confirm, and it can show that a part looks different. It never passes the label as a
whole and it never blocks on print: both stay with a person. A barcode is data and can block.
"""

import io
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass, replace
from datetime import date
from typing import Any

from PIL import Image

from labeltwin.authoring.render import PREVIEW_DPI, RenderedLabel
from labeltwin.authoring.slots import SlotPlan
from labeltwin.compiler.model import CompiledSet
from labeltwin.domain.catalog import PhraseLibrary
from labeltwin.domain.hashing import bytes_hash
from labeltwin.verification import live_scan
from labeltwin.verification.barcode import BarcodeNotFound, decode_gs1_datamatrix
from labeltwin.verification.picture import (
    Rgb,
    lay_over,
    open_picture,
    own_size,
    page_grey,
    page_pdf,
    png,
)
from labeltwin.verification.upload_check import (
    ElementResult,
    Status,
    UploadReport,
    _iso_date,
    check_upload,
    open_pdf,
)
from labeltwin.verification.verify import Finding

CHECKER_VERSION = "picture-check-0.1.0"
UNSETTLED = {"TEXT_UNKNOWN", "SYMBOL_UNKNOWN", "HRI_UNKNOWN"}
MIN_SAME = 0.5  # share of parts that must be the same before a different one is called different

# Draws the required label with the lot and use-by date that are in the barcode of the picture.
Draw = Callable[[str | None, date | None], RenderedLabel | None]


@dataclass(frozen=True)
class Mark:
    """Where an element belongs on the page, as shares of its width and height."""

    element_key: str
    box: tuple[float, float, float, float]


@dataclass(frozen=True)
class Shown:
    """The page as it is shown beside the result. No marks: the layout is not the required one."""

    page_png: bytes
    marks: tuple[Mark, ...]


def _artwork(image: Rgb, draw: Draw) -> tuple[RenderedLabel | None, dict[str, str]]:
    """The required label with the production data of this picture, and its barcode fields."""
    buf = io.BytesIO()
    image.save(buf, format="PNG")
    try:
        data = decode_gs1_datamatrix(buf.getvalue()).elements or {}
    except BarcodeNotFound:
        data = {}
    expires = _iso_date(data.get("17"))
    return draw(data.get("10"), date.fromisoformat(expires) if expires else None), data


def _marks(art: RenderedLabel) -> tuple[Mark, ...]:
    w, h = art.layout.width, art.layout.height
    out = []
    for p in art.layout.placed:
        boxes = [p.bbox]
        if p.kind == "barcode" and art.layout.barcode_bbox:
            boxes = [
                art.layout.barcode_bbox,
                *([art.layout.hri_bbox] if art.layout.hri_bbox else []),
            ]
        for x0, y0, x1, y1 in boxes:
            out.append(Mark(p.element_key, (x0 / w, y0 / h, x1 / w, y1 / h)))
    return tuple(out)


def show_pdf(pdf: bytes, draw: Draw) -> Shown:
    """Page 1 of a PDF with the places of the required elements. Does not judge anything."""
    with open_pdf(pdf) as doc:
        page = doc[0]
        inches = page.rect.width * page.rect.height / 72**2
        dpi = max(36, min(PREVIEW_DPI, int((40_000_000 / max(inches, 1e-6)) ** 0.5)))
        data = page.get_pixmap(dpi=dpi, alpha=False).tobytes("png")
        size = (page.rect.width, page.rect.height)
    image = Image.open(io.BytesIO(data)).convert("RGB")
    art, _ = _artwork(image, draw)
    same_page = art is not None and all(
        abs(a - b) < 1 for a, b in zip(size, (art.layout.width, art.layout.height), strict=True)
    )
    if art is None or not same_page:
        return Shown(png(image), ())
    there = live_scan.place(image, live_scan.prepare(art.png, art.layout)) is not None
    return Shown(png(image), _marks(art) if there else ())


def check_picture(
    data: bytes,
    plan: SlotPlan,
    compiled: CompiledSet,
    facts: Mapping[str, Any],
    draw: Draw,
    *,
    lot: str | None = None,
    expiry: date | None = None,
    known_symbols: Iterable[str] = (),
    library: PhraseLibrary | None = None,
) -> tuple[UploadReport, Shown]:
    image = open_picture(data)
    art, codes = _artwork(image, draw)
    flat, states = None, dict[str, str]()
    if art is not None:
        ref = live_scan.prepare(art.png, art.layout)
        size = (art.layout.width, art.layout.height)
        flat = lay_over(image, ref, size)
        if flat is not None:
            states = _states(flat, ref, same_code=codes == ref.codes)
    page = flat if flat is not None else image
    report = check_upload(
        page_pdf(page, size if flat is not None else own_size(image)),
        plan,
        compiled,
        facts,
        lot=lot,
        expiry=expiry,
        known_symbols=known_symbols,
        library=library,
    )
    findings = _settle(report.findings, states)
    findings = (_notice(flat is not None), *findings)
    result = replace(
        report,
        file_sha256=bytes_hash(data),
        checker_version=CHECKER_VERSION,
        findings=findings,
        elements=tuple(_element(e, findings) for e in report.elements),
    )
    return result, Shown(png(page), _marks(art) if art is not None and flat is not None else ())


def _states(flat: Rgb, ref: live_scan.Reference, *, same_code: bool) -> dict[str, str]:
    """OK / DIFFERENT / UNCLEAR per part, from the straightened picture."""
    page = page_grey(flat, ref)
    level, blur, rows = live_scan.judge(page, ref, same_code=same_code)
    states = {
        e.key: live_scan.state_of(e, rows[e.key], level, blur)
        for e in ref.elements
        if e.kind != "barcode"
    }
    same = sum(s == "OK" for s in states.values())
    if same < MIN_SAME * len(states):  # another layout: a difference says nothing here
        states = {k: "UNCLEAR" if s == "DIFFERENT" else s for k, s in states.items()}
    return states


def _settle(findings: Sequence[Finding], states: Mapping[str, str]) -> tuple[Finding, ...]:
    out = []
    for f in findings:
        if f.check_id == "NO_TEXT_LAYER":
            continue
        if f.check_id not in UNSETTLED or f.element_key is None:
            out.append(f)
            continue
        key = live_scan.PRINTED_CODE if f.check_id == "HRI_UNKNOWN" else f.element_key
        state = states.get(key)
        if state == "OK":
            continue
        if state == "DIFFERENT":
            f = replace(
                f,
                check_id="PICTURE_DIFFERS",
                message="the picture does not look like the required artwork at this place "
                "(missing, changed or covered): check it by eye",
            )
        elif f.check_id == "HRI_UNKNOWN":
            f = replace(
                f, message="the printed line beside the barcode could not be confirmed: check it"
            )
        elif f.check_id == "SYMBOL_UNKNOWN":
            f = replace(f, message="this symbol could not be confirmed: check it by eye")
        out.append(f)
    return tuple(out)


def _notice(straight: bool) -> Finding:
    how = (
        "it was straightened and compared with the required artwork"
        if straight
        else "it does not show the required layout, so only its text and barcode were read"
    )
    return Finding(
        "PICTURE_UPLOADED",
        None,
        "review",
        f"the file is a picture: {how}. A picture never passes by itself: a person confirms it. "
        "Content that should not be there was not searched",
    )


def _element(e: ElementResult, findings: Sequence[Finding]) -> ElementResult:
    """Only what the picture settled changes; every other verdict stays as it was."""
    if e.status != "UNKNOWN":
        return e
    mine = {f.check_id for f in findings if f.element_key == e.element_key and f.severity != "info"}
    status: Status = "MISMATCH" if "PICTURE_DIFFERS" in mine else "UNKNOWN" if mine else "FOUND"
    return replace(e, status=status, actual=None if status == "FOUND" else e.actual)
