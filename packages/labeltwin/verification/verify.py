"""Engine 3: verify a RENDERED label against what was required (system_design §3.5; FR-40…FR-44).

The verifier reads the actual PDF bytes (text layer + positions) and decodes the barcode from the
rendered pixels. Expected values come from the compiled obligations and the production record,
never from the artwork itself. A green result means "selected checks passed", never "compliant".
"""

import re
import unicodedata
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field
from typing import Any, Literal

import pymupdf

from labeltwin.authoring.render import Layout, pdf_to_png
from labeltwin.authoring.slots import ProductionData, SlotPlan
from labeltwin.authoring.symbols import Cell, all_cells, cell_rect, grid_rect, identify
from labeltwin.authoring.symbols import symbol_pattern as expected_pattern
from labeltwin.compiler.model import CompiledSet
from labeltwin.domain.gs1 import GS1Error, parse_hri
from labeltwin.domain.hashing import bytes_hash
from labeltwin.verification.barcode import BarcodeNotFound, decode_gs1_datamatrix

VERIFIER_VERSION = (
    "verify-0.3.0"  # 0.1.1 D-003; 0.2.0 symbol images (ADR-022); 0.3.0 header (ADR-026)
)
Severity = Literal["blocking", "review", "info"]
APPROVED = "APPROVED_FOR_DEMO"
TOLERANCE = 2.0  # pt
SYMBOL_DPI = 600  # symbol boxes are read at this resolution
_SAMPLE_MARGIN = 0.7  # pt: read only the middle of each cell, away from its edges
_DARK = 128  # mean grey below this = filled cell


@dataclass(frozen=True)
class Finding:
    check_id: str
    element_key: str | None
    severity: Severity
    message: str
    expected: Any = None
    actual: Any = None

    def as_dict(self) -> dict[str, Any]:
        return {
            "check_id": self.check_id,
            "element_key": self.element_key,
            "severity": self.severity,
            "message": self.message,
            "expected": self.expected,
            "actual": self.actual,
        }


@dataclass(frozen=True)
class ValidationReport:
    artifact_hash: str
    findings: tuple[Finding, ...]
    decoded: Mapping[str, Any] | None = None
    verifier_version: str = VERIFIER_VERSION
    counts: Mapping[str, int] = field(default_factory=dict)

    @property
    def verdict(self) -> str:
        sev = {f.severity for f in self.findings}
        if "blocking" in sev:
            return "BLOCKED"
        return "REVIEW_REQUIRED" if "review" in sev else "SELECTED_CHECKS_PASSED"

    def blocking(self) -> list[Finding]:
        return [f for f in self.findings if f.severity == "blocking"]

    def as_dict(self) -> dict[str, Any]:
        return {
            "artifact_hash": self.artifact_hash,
            "verdict": self.verdict,
            "verifier_version": self.verifier_version,
            "counts": {
                s: sum(f.severity == s for f in self.findings)
                for s in ("blocking", "review", "info")
            },
            "findings": [f.as_dict() for f in self.findings],
            "decoded": self.decoded,
        }


def _norm(text: str) -> str:
    return re.sub(r"\s+", " ", unicodedata.normalize("NFC", text)).strip()


def _inside(word: tuple[Any, ...], bbox: tuple[float, float, float, float]) -> bool:
    cx, cy = (word[0] + word[2]) / 2, (word[1] + word[3]) / 2
    x0, top, x1, bot = bbox
    return bool(x0 - TOLERANCE <= cx <= x1 + TOLERANCE and top - TOLERANCE <= cy <= bot + TOLERANCE)


def verify_label(
    pdf: bytes,
    plan: SlotPlan,
    layout: Layout,
    compiled: CompiledSet,
    facts: Mapping[str, Any],
    production: ProductionData,
    expected_artifact_hash: str | None = None,
    known_symbols: Iterable[str] = (),
) -> ValidationReport:
    """`known_symbols`: symbol keys to name in a SYMBOL_IMAGE_MISMATCH (message only)."""
    findings: list[Finding] = []
    actual_hash = bytes_hash(pdf)
    if expected_artifact_hash and actual_hash != expected_artifact_hash:
        findings.append(
            Finding(
                "ARTIFACT_HASH_MISMATCH",
                None,
                "blocking",
                "the file is not the artifact that was rendered and recorded",
                expected_artifact_hash,
                actual_hash,
            )
        )

    # 1. Every compiled obligation must have been authored; unresolved items never pass (FR-44).
    authored = {s.element_key for s in plan.slots}
    for key in sorted(set(compiled.obligations) - authored):
        findings.append(
            Finding(
                "MISSING_ELEMENT", key, "blocking", "required element was not placed on the label"
            )
        )
    for u in compiled.unresolved:
        sev: Severity = "review" if u.kind.value == "JUDGMENT_REQUIRED" else "blocking"
        findings.append(Finding(f"UNRESOLVED_{u.kind.value}", u.key, sev, u.detail))

    # 2. Text layer: each slot's text present inside its own box; nothing overflows.
    with pymupdf.open(stream=pdf, filetype="pdf") as doc:
        page = doc[0]
        words = page.get_text("words")
        width, height = page.rect.width, page.rect.height
    by_key = {p.element_key: p for p in layout.placed}
    # Text that belongs to no element's box. An element counts as merely MISPLACED only if its
    # text is found here: text inside ANOTHER element (e.g. the lot code inside the barcode's
    # human-readable line) never stands in for it (D-003, found by the Phase 7 held-out run).
    unclaimed = _norm(
        " ".join(w[4] for w in words if not any(_inside(w, p.bbox) for p in layout.placed))
    )
    for slot in plan.slots:
        placed = by_key.get(slot.element_key)
        if placed is None:
            continue
        found = _norm(" ".join(w[4] for w in words if _inside(w, placed.bbox)))
        expected = slot.text
        same = (
            found.replace(" ", "") == expected.replace(" ", "")
            if slot.kind == "barcode"
            else found == _norm(expected)
        )
        if not same:
            sev = "blocking" if slot.obligation else "review"
            elsewhere = bool(_norm(expected)) and _norm(expected) in unclaimed
            findings.append(
                Finding(
                    "TEXT_MISPLACED" if elsewhere else "TEXT_MISSING_OR_ALTERED",
                    slot.element_key,
                    "review" if elsewhere else sev,
                    "label text does not match the required content in its position",
                    _norm(expected),
                    found,
                )
            )
        if slot.phrase_key and slot.phrase_status != APPROVED:
            findings.append(
                Finding(
                    "UNAPPROVED_PHRASE",
                    slot.element_key,
                    "blocking",
                    f"phrase {slot.phrase_key} ({compiled.context.language}) is "
                    f"{slot.phrase_status}; only approved phrases may be released",
                    APPROVED,
                    slot.phrase_status,
                )
            )
        if slot.schematic:
            findings.append(
                Finding(
                    "SCHEMATIC_SYMBOL",
                    slot.element_key,
                    "info",
                    f"symbol {slot.symbol_key} is a schematic placeholder, not licensed artwork",
                )
            )
    for w in words:
        if w[0] < -0.5 or w[1] < -0.5 or w[2] > width + 0.5 or w[3] > height + 0.5:
            findings.append(
                Finding(
                    "TEXT_OVERFLOW", None, "blocking", "text runs outside the label", None, w[4]
                )
            )

    # 2b. Symbol pictures, read from the rendered pixels (ADR-022; FR-43 symbol part).
    _check_symbols(pdf, plan, by_key, set(known_symbols), findings)

    # 2c. Header (ADR-026): the family's approved description, never a missing value. Found by
    # the FieldScale WR-83 proof review: a ruler printed 'None Fr', 'None cm', 'None-lumen'.
    _check_header(plan, words, by_key, findings)

    # 3. Barcode, decoded from the rendered pixels (FR-41).
    decoded_info: dict[str, Any] | None = None
    udi = next((s for s in plan.slots if s.kind == "barcode"), None)
    if udi is not None:
        decoded_info = _check_barcode(
            pdf, udi.element_key, udi.text, words, by_key, compiled, facts, production, findings
        )
    return ValidationReport(actual_hash, tuple(findings), decoded_info)


HEADER_KEY = "DEVICE_IDENTIFICATION"
_MISSING = re.compile(r"\bNone\b")


def _check_header(
    plan: SlotPlan, words: list[Any], by_key: Mapping[str, Any], findings: list[Finding]
) -> None:
    head = next((s for s in plan.slots if s.element_key == HEADER_KEY), None)
    placed = by_key.get(HEADER_KEY)
    if head is None or placed is None:
        return
    expected = _norm(head.text)
    printed = _norm(" ".join(w[4] for w in words if _inside(w, placed.bbox)))
    if _MISSING.search(printed) or _MISSING.search(expected) or "?" in expected:
        findings.append(
            Finding(
                "HEADER_MISSING_VALUE",
                HEADER_KEY,
                "blocking",
                "the header prints a field with no value: use the family's approved description "
                "(label_header)",
                expected,
                printed,
            )
        )
    elif printed.replace(" ", "") != expected.replace(" ", ""):
        findings.append(
            Finding(
                "HEADER_MISMATCH",
                HEADER_KEY,
                "blocking",
                "the printed header is not the family's approved description",
                expected,
                printed,
            )
        )


def read_symbol_pattern(page: pymupdf.Page, x0: float, top: float) -> frozenset[Cell]:
    """Which cells of the symbol box at (x0, top) are filled, judged from rendered pixels."""
    clip = pymupdf.Rect(*grid_rect(x0, top))
    pix = page.get_pixmap(dpi=SYMBOL_DPI, clip=clip, colorspace=pymupdf.csGRAY, alpha=False)
    scale = SYMBOL_DPI / 72
    filled = set()
    for cell in all_cells():
        cx0, ctop, cx1, cbot = cell_rect(x0, top, cell, margin=_SAMPLE_MARGIN)
        xs = range(max(0, int((cx0 - clip.x0) * scale)), min(pix.w, int((cx1 - clip.x0) * scale)))
        ys = range(max(0, int((ctop - clip.y0) * scale)), min(pix.h, int((cbot - clip.y0) * scale)))
        values = [pix.samples[y * pix.stride + x] for y in ys for x in xs]
        if values and sum(values) / len(values) < _DARK:
            filled.add(cell)
    return frozenset(filled)


def _check_symbols(
    pdf: bytes,
    plan: SlotPlan,
    by_key: Mapping[str, Any],
    known: set[str],
    findings: list[Finding],
) -> None:
    symbols = [s for s in plan.slots if s.kind == "symbol" and s.symbol_key]
    if not symbols:
        return
    known |= {s.symbol_key for s in symbols if s.symbol_key}
    with pymupdf.open(stream=pdf, filetype="pdf") as doc:
        page = doc[0]
        for slot in symbols:
            placed = by_key.get(slot.element_key)
            if placed is None or slot.symbol_key is None:
                continue  # already reported as a layout/text finding
            seen = read_symbol_pattern(page, placed.bbox[0], placed.bbox[1])
            if seen == expected_pattern(slot.symbol_key):
                continue
            looks_like = identify(seen, known)
            findings.append(
                Finding(
                    "SYMBOL_IMAGE_MISMATCH",
                    slot.element_key,
                    "blocking",
                    f"the symbol picture is not {slot.symbol_key}"
                    + (f"; it looks like {looks_like}" if looks_like else "; not a known symbol")
                    + " (caption checked separately)",
                    slot.symbol_key,
                    looks_like,
                )
            )


def _check_barcode(
    pdf: bytes,
    key: str,
    expected_hri: str,
    words: list[Any],
    by_key: Mapping[str, Any],
    compiled: CompiledSet,
    facts: Mapping[str, Any],
    production: ProductionData,
    findings: list[Finding],
) -> dict[str, Any] | None:
    try:
        sym = decode_gs1_datamatrix(pdf_to_png(pdf))
    except BarcodeNotFound as exc:
        findings.append(Finding("UDI_NOT_DECODED", key, "blocking", str(exc)))
        return None
    info: dict[str, Any] = {
        "symbology_identifier": sym.symbology_identifier,
        "is_gs1": sym.is_gs1,
        "elements": sym.elements,
        "decoder_hri": sym.decoder_hri,
        "parse_error": sym.parse_error,
    }
    if not sym.is_gs1:
        findings.append(
            Finding(
                "UDI_NOT_GS1", key, "blocking", "barcode is a plain DataMatrix, not GS1 (no FNC1)"
            )
        )
        return info
    if sym.elements is None:
        findings.append(
            Finding(
                "UDI_INVALID", key, "blocking", f"barcode data is not valid GS1: {sym.parse_error}"
            )
        )
        return info
    ob = compiled.obligations.get(key)
    if ob is not None and sym.elements.get("01") != ob.required_value:
        findings.append(
            Finding(
                "UDI_DI_MISMATCH",
                key,
                "blocking",
                "decoded device identifier differs from the approved GTIN",
                ob.required_value,
                sym.elements.get("01"),
            )
        )
    expected_pi: dict[str, str] = {}
    if facts.get("has_expiration_date") and isinstance(facts.get("shelf_life_months"), int):
        expected_pi["17"] = production.expiry(facts["shelf_life_months"]).strftime("%y%m%d")
    if facts.get("has_lot_or_batch_number"):
        expected_pi["10"] = production.lot
    for ai, want in expected_pi.items():
        got = sym.elements.get(ai)
        if got is None:
            findings.append(
                Finding(
                    "UDI_PI_MISSING",
                    key,
                    "blocking",
                    f"production identifier ({ai}) required on this label is "
                    "missing from the barcode (21 CFR 801.40(b))",
                    want,
                    None,
                )
            )
        elif got != want:
            findings.append(
                Finding(
                    "UDI_PI_MISMATCH",
                    key,
                    "blocking",
                    f"({ai}) differs from the production record",
                    want,
                    got,
                )
            )
    placed = by_key.get(key)
    printed = "".join(w[4] for w in words if placed and _inside(w, placed.bbox))
    try:
        printed_elements = parse_hri(printed, validate=False)
    except GS1Error:
        printed_elements = None
    if printed_elements != sym.elements:
        findings.append(
            Finding(
                "HRI_BARCODE_MISMATCH",
                key,
                "blocking",
                "printed human-readable text differs from the barcode data",
                sym.elements,
                printed_elements or printed,
            )
        )
    if printed.replace(" ", "") != expected_hri:
        info["printed_hri"] = printed
    return info
