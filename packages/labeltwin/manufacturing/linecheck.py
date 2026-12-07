"""Simulated line-side check (review fix 7, ADR-025). Pure: no database, no network.

The GS1 barcode identifies the product (GTIN), lot and expiry, but two artwork revisions of the
same pack carry the SAME barcode. So the print job adds a revision code in a strip OUTSIDE the
label artwork (the approved artwork is placed unchanged):

    LTREV1|<revision id>|<artifact hash prefix>|<work order id>

At the line, the operator's scan is decoded from pixels (both codes) and compared with the work
order and with the revision that is current for the pack. A demonstration, never line clearance.
"""

import io
from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Any

import numpy as np
import pymupdf
import zxingcpp
from PIL import Image

from labeltwin.domain.gs1 import GS1Error, parse_element_string, validate_element

CODE_PREFIX = "LTREV1"
HASH_CHARS = 16  # hex characters of the artifact sha256 carried in the code
STRIP_PT = 64.0  # height of the print-job strip below the label
SCAN_DPI = 300
NOTICE = "SIMULATED PRINT JOB - demonstration, not line clearance"


@dataclass(frozen=True)
class RevisionCode:
    revision_id: str
    hash_prefix: str
    work_order_id: str

    def text(self) -> str:
        return f"{CODE_PREFIX}|{self.revision_id}|{self.hash_prefix}|{self.work_order_id}"

    @staticmethod
    def for_revision(revision_id: str, artifact_hash: str, work_order_id: str) -> "RevisionCode":
        return RevisionCode(
            revision_id, artifact_hash.removeprefix("sha256:")[:HASH_CHARS], work_order_id
        )

    @staticmethod
    def parse(text: str) -> "RevisionCode | None":
        parts = text.split("|")
        if len(parts) != 4 or parts[0] != CODE_PREFIX or not all(parts[1:]):
            return None
        return RevisionCode(parts[1], parts[2], parts[3])


def _qr_png(text: str) -> bytes:
    code = zxingcpp.create_barcode(text, zxingcpp.BarcodeFormat.QRCode)
    img = Image.fromarray(np.asarray(code.to_image(scale=6, add_quiet_zones=True)))
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def build_print_job(label_pdf: bytes, code: RevisionCode, caption: str) -> bytes:
    """One page: the released label artwork, unchanged, with the revision strip below it."""
    with pymupdf.open(stream=label_pdf, filetype="pdf") as src:
        w, h = src[0].rect.width, src[0].rect.height
        out = pymupdf.open()
        page = out.new_page(width=w, height=h + STRIP_PT)
        page.show_pdf_page(pymupdf.Rect(0, 0, w, h), src, 0)
    qr = STRIP_PT - 8
    page.insert_image(pymupdf.Rect(4, h + 4, 4 + qr, h + 4 + qr), stream=_qr_png(code.text()))
    lines = [NOTICE, caption, f"artwork revision {code.revision_id} · {code.hash_prefix}"]
    for i, line in enumerate(lines):
        page.insert_text((qr + 12, h + 16 + i * 12), line, fontsize=6.5, fontname="helv")
    data: bytes = out.tobytes(garbage=3, deflate=True, no_new_id=True)
    out.close()
    return data


@dataclass
class DecodedPack:
    product: dict[str, str] | None = (
        None  # GS1 elements, e.g. {"01": GTIN, "10": lot, "17": expiry}
    )
    product_is_gs1: bool = False
    product_error: str | None = None
    revision_code: RevisionCode | None = None
    other_codes: list[str] = field(default_factory=list)
    invalid_expiry: bool = False

    def as_dict(self) -> dict[str, Any]:
        return {
            "product": self.product,
            "product_is_gs1": self.product_is_gs1,
            "product_error": self.product_error,
            "revision_code": vars(self.revision_code) if self.revision_code else None,
            "other_codes": self.other_codes,
        }


def pack_image(data: bytes, kind: str) -> Image.Image:
    if kind == "pdf":
        with pymupdf.open(stream=data, filetype="pdf") as doc:
            png = doc[0].get_pixmap(dpi=SCAN_DPI).tobytes("png")
        return Image.open(io.BytesIO(png))
    if kind == "png":
        return Image.open(io.BytesIO(data))
    raise ValueError("kind must be pdf or png")


def decode_pack(data: bytes, kind: str) -> DecodedPack:
    """Read every code on the pack from its pixels (never from the PDF's text or objects)."""
    out = DecodedPack()
    for r in zxingcpp.read_barcodes(pack_image(data, kind)):
        fmt = str(r.format)
        is_dm = r.format == zxingcpp.BarcodeFormat.DataMatrix
        if is_dm and out.product is None and out.product_error is None:
            out.product_is_gs1 = r.content_type == zxingcpp.ContentType.GS1
            raw = bytes(r.bytes).decode("latin-1")
            if out.product_is_gs1:
                try:
                    out.product = parse_element_string(raw)
                except GS1Error as exc:
                    out.product_error = str(exc)
                    try:
                        fields = parse_element_string(raw, validate=False)
                    except GS1Error:
                        fields = {}
                    if "17" in fields:
                        try:
                            validate_element("17", fields["17"])
                        except GS1Error:
                            out.invalid_expiry = True
            else:
                out.product_error = "DataMatrix is not GS1 (no FNC1)"
        elif r.format == zxingcpp.BarcodeFormat.QRCode and out.revision_code is None:
            out.revision_code = RevisionCode.parse(str(r.text))
            if out.revision_code is None:
                out.other_codes.append(str(r.text))
        else:
            out.other_codes.append(f"{fmt}: {r.text}")
    return out


BLOCKING = "blocking"
REVIEW = "review"


@dataclass(frozen=True)
class Reason:
    code: str
    message: str
    severity: str = BLOCKING  # BLOCKING -> HOLD; REVIEW -> REVIEW_REQUIRED unless something blocks

    def as_dict(self) -> dict[str, str]:
        return {"code": self.code, "message": self.message, "severity": self.severity}


@dataclass(frozen=True)
class Expected:
    """What the work order and today's records say the pack must be."""

    work_order_id: str
    gtin: str
    lot: str
    revision_id: str
    artifact_hash: str
    current_revision_id: str | None  # revision in effect for the pack now (None: none released)
    released_revisions: Mapping[str, str] = field(
        default_factory=dict
    )  # earlier ones: id -> status
    expiry_required: bool | None = None
    expiry_ai17: str | None = None


ARTWORK_WIDTH_PX = 300  # both images are area-averaged to this width before comparing
ARTWORK_CELL_PX = 8  # compared in cells of this size (after resizing)
ARTWORK_CELL_DELTA = 25.0  # mean grey difference at which a cell counts as different
ARTWORK_ASPECT_TOL = 0.01  # a capture whose shape differs more is not a flat digital scan
ARTWORK_MATCH_MAX = 0.001  # tuned 7 Dec on 64 genuine dev captures (max 0.0) and 24 defects
ARTWORK_MISMATCH_MIN = 0.002  # smallest dev defect (one removed symbol or statement): 0.0043


@dataclass(frozen=True)
class ArtworkCheck:
    """Visible label artwork on the pack vs the approved artwork the revision code points to.

    MATCH / MISMATCH only for a flat digital capture of a print job (same page shape); a photo,
    rotated or cropped capture is UNCONFIRMED (not judged: the revision code is still checked).
    """

    status: str  # MATCH | MISMATCH | UNCONFIRMED
    diff_fraction: float | None = None
    note: str = ""

    def as_dict(self) -> dict[str, Any]:
        return {"status": self.status, "diff_fraction": self.diff_fraction, "note": self.note}


def _cells(img: Image.Image, width: int, height: int) -> np.ndarray:
    g = np.asarray(img.convert("L").resize((width, height), Image.Resampling.BOX), dtype=float)
    c = ARTWORK_CELL_PX
    h, w = (g.shape[0] // c) * c, (g.shape[1] // c) * c
    return g[:h, :w].reshape(h // c, c, w // c, c).mean(axis=(1, 3))


def compare_pack_artwork(data: bytes, kind: str, approved_pdf: bytes) -> ArtworkCheck:
    """Compare the label area of a captured print job with the approved label render."""
    with pymupdf.open(stream=approved_pdf, filetype="pdf") as doc:
        w, h = doc[0].rect.width, doc[0].rect.height
        ref = Image.open(io.BytesIO(doc[0].get_pixmap(dpi=150).tobytes("png")))
    img = pack_image(data, kind)
    expected_aspect = (h + STRIP_PT) / w
    if abs(img.height / img.width - expected_aspect) > ARTWORK_ASPECT_TOL * expected_aspect:
        return ArtworkCheck(
            "UNCONFIRMED", note="capture is not a flat print-job image; artwork not compared"
        )
    label = img.crop((0, 0, img.width, round(img.width * h / w)))
    size = (ARTWORK_WIDTH_PX, round(ARTWORK_WIDTH_PX * h / w))
    a, b = _cells(label, *size), _cells(ref, *size)
    diff = float(np.mean(np.abs(a - b) >= ARTWORK_CELL_DELTA))
    if diff <= ARTWORK_MATCH_MAX:
        return ArtworkCheck("MATCH", round(diff, 5))
    if diff >= ARTWORK_MISMATCH_MIN:
        return ArtworkCheck(
            "MISMATCH",
            round(diff, 5),
            "the printed artwork differs from the approved artwork for this revision",
        )
    return ArtworkCheck("UNCONFIRMED", round(diff, 5), "small difference: inspect by eye")


def decide(
    pack: DecodedPack, exp: Expected, artwork: ArtworkCheck | None = None
) -> tuple[str, list[Reason]]:
    """Three outcomes, blocking first (ADR-025 as amended in v6 review):

    HOLD            any blocking reason (wrong barcode data, wrong/superseded revision, artwork
                    MISMATCH, stale work order); review reasons are still listed alongside.
    REVIEW_REQUIRED nothing blocks, but the visible artwork was not confirmed: the comparison
                    was UNCONFIRMED or was never made. Never a full acceptance.
    ACCEPT          every check passed AND the artwork comparison returned MATCH.
    """
    reasons: list[Reason] = []
    if artwork is None:
        reasons.append(
            Reason(
                "ARTWORK_NOT_COMPARED",
                "the printed artwork was not compared with the approved artwork: route to the "
                "required visual review before acceptance",
                REVIEW,
            )
        )
    elif artwork.status == "UNCONFIRMED":
        reasons.append(
            Reason(
                "ARTWORK_UNCONFIRMED",
                f"{artwork.note}: the printed artwork could not be confirmed against the approved "
                "artwork; route to the required visual review before acceptance",
                REVIEW,
            )
        )
    elif artwork.status == "MISMATCH":
        reasons.append(
            Reason(
                "ARTWORK_MISMATCH",
                f"{artwork.note} ({artwork.diff_fraction:.1%} of the label area differs): the "
                "revision code may have been reused on other artwork",
            )
        )
    if exp.current_revision_id != exp.revision_id:
        reasons.append(
            Reason(
                "WORK_ORDER_REVISION_SUPERSEDED",
                f"the work order pins revision {exp.revision_id}, but {exp.current_revision_id} "
                "is now the current released revision for this pack: reissue the work order",
            )
        )
    if pack.product is None:
        reasons.append(
            Reason("NO_PRODUCT_CODE", pack.product_error or "no GS1 DataMatrix found on the pack")
        )
    else:
        if pack.product.get("01") != exp.gtin:
            reasons.append(
                Reason("GTIN_MISMATCH", f"pack GTIN {pack.product.get('01')} is not {exp.gtin}")
            )
        if pack.product.get("10") != exp.lot:
            reasons.append(
                Reason("LOT_MISMATCH", f"pack lot {pack.product.get('10')} is not {exp.lot}")
            )
    if exp.expiry_required is not None and pack.product is not None:
        value = pack.product.get("17")
        if exp.expiry_required and value is None:
            reasons.append(Reason("EXPIRY_MISSING", "required expiry AI (17) is absent"))
        elif value != exp.expiry_ai17:
            reasons.append(Reason("EXPIRY_MISMATCH", "expiry differs from the work order"))
    if pack.invalid_expiry:
        reasons.append(Reason("EXPIRY_UNREADABLE", "expiry AI (17) could not be validated"))
    code = pack.revision_code
    if code is None:
        reasons.append(
            Reason(
                "NO_REVISION_CODE",
                "no LabelTwin revision code on the pack: the product barcode alone cannot tell "
                "artwork revisions apart",
            )
        )
    elif code.revision_id != exp.revision_id:
        status = exp.released_revisions.get(code.revision_id)
        if status == "SUPERSEDED":
            reasons.append(
                Reason(
                    "SUPERSEDED_REVISION",
                    f"pack printed from superseded revision {code.revision_id}; the work order "
                    f"needs {exp.revision_id}",
                )
            )
        else:
            reasons.append(
                Reason(
                    "WRONG_REVISION",
                    f"pack revision {code.revision_id} is not {exp.revision_id} for this pack",
                )
            )
    elif code.hash_prefix != exp.artifact_hash.removeprefix("sha256:")[:HASH_CHARS]:
        reasons.append(
            Reason("REVISION_CODE_MISMATCH", "revision code does not match the artwork's hash")
        )
    return outcome_of(reasons), reasons


def outcome_of(reasons: list[Reason]) -> str:
    """Blocking reasons take precedence over review reasons."""
    if any(r.severity == BLOCKING for r in reasons):
        return "HOLD"
    return "REVIEW_REQUIRED" if reasons else "ACCEPT"


def pair_revision_reasons(
    side: str,
    code: RevisionCode | None,
    revision_id: str,
    artifact_hash: str,
    released: Mapping[str, str],
) -> list[str]:
    """ADR-037 (b): one pack level of a pouch/carton pair must be the revision in effect.

    `side` is "POUCH" or "CARTON"; `revision_id`/`artifact_hash` are the revision in effect for
    that pack level on the work order's date; `released` maps that variant's released and
    superseded revision ids to their status. Returns reason codes (empty when the pack matches).
    """
    if code is None:
        return [f"{side}_REVISION_CODE_MISSING"]
    if code.revision_id != revision_id:
        if released.get(code.revision_id) == "SUPERSEDED":
            return [f"{side}_REVISION_SUPERSEDED"]
        return [f"{side}_REVISION_NOT_CURRENT"]
    if code.hash_prefix != artifact_hash.removeprefix("sha256:")[:HASH_CHARS]:
        return [f"{side}_HASH_MISMATCH"]
    return []
