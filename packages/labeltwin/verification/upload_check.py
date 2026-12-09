"""Check an UPLOADED label PDF against what a variant requires (FR-45, ADR-029).

Unlike `verify.verify_label`, the file may come from anywhere: another layout, page size or tool.
So every check is position-independent. Required text must appear in the page's text layer; the
GS1 DataMatrix is decoded from the page pixels; this project's own symbol drawings are found by
their picture, wherever they are printed (ADR-038). A page with no text layer (a scan or outlined
artwork) is read by OCR (bundled Tesseract, English model): OCR can only CONFIRM text (UNKNOWN ->
FOUND); text it cannot read stays UNKNOWN for review, so an OCR error never passes a missing
element and never blocks a correct one. What cannot be read (outside symbol artwork) is UNKNOWN and
goes to review: it never passes. A green result means "selected checks passed", never "compliant".
Deterministic: no AI, no network.
"""

import re
import unicodedata
from calendar import monthrange
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import date
from difflib import SequenceMatcher
from pathlib import Path
from typing import Any, Literal

import pymupdf

from labeltwin.authoring.render import FOOTER
from labeltwin.authoring.slots import VALUE_SYMBOLS, Slot, SlotPlan
from labeltwin.authoring.symbols import CAPTION_GAP, Rect, drawable, symbol_size
from labeltwin.compiler.model import CompiledSet
from labeltwin.domain.catalog import PhraseLibrary
from labeltwin.domain.gs1 import GS1Error, parse_hri
from labeltwin.domain.hashing import bytes_hash
from labeltwin.verification.barcode import BarcodeNotFound, decode_gs1_datamatrix
from labeltwin.verification.symbol_image import SymbolFinder, read_symbol
from labeltwin.verification.verify import APPROVED, Finding, Severity

# 0.2.0: OCR fallback for pages without a text layer; 0.3.0: symbols found by picture (ADR-038)
CHECKER_VERSION = "upload-check-0.3.0"
TESSDATA = Path(__file__).parent.parent / "manufacturing" / "tessdata"
OCR_DPI = 300
Status = Literal["FOUND", "MISSING", "MISMATCH", "NOT_APPROVED", "UNKNOWN"]
MatchKind = Literal["FOUND", "CASE", "NEAR", "ABSENT"]

NEAR_RATIO = 0.8  # similarity at or above which absent text counts as altered, not missing
MAX_PIXELS = 40_000_000  # cap for the page image the barcode is decoded from
BARCODE_DPI = 300

_RANK: dict[Status, int] = {
    "FOUND": 0,
    "UNKNOWN": 1,
    "NOT_APPROVED": 2,
    "MISMATCH": 3,
    "MISSING": 4,
}
_STATUS_OF: dict[str, Status] = {
    "TEXT_MISSING": "MISSING",
    "SYMBOL_MISSING": "MISSING",
    "UDI_NOT_DECODED": "MISSING",
    "UDI_PI_MISSING": "MISSING",
    "HRI_NOT_FOUND": "MISSING",
    "TEXT_UNKNOWN": "UNKNOWN",
    "SYMBOL_UNKNOWN": "UNKNOWN",
    "HRI_UNKNOWN": "UNKNOWN",
    "UNAPPROVED_PHRASE": "NOT_APPROVED",
}


class UploadError(ValueError):
    """The upload is not a readable, unencrypted PDF with at least one page."""


# ---- text matching ----

_TYPOGRAPHY = str.maketrans(
    {
        "‘": "'",
        "’": "'",
        "“": '"',
        "”": '"',
        "–": "-",
        "—": "-",
        "−": "-",
        "­": "",  # soft hyphen
    }
)


def normalise(text: str) -> str:
    """Compatibility forms (ligatures, no-break spaces), typographic quotes and dashes, spacing."""
    text = unicodedata.normalize("NFKC", text).translate(_TYPOGRAPHY)
    return re.sub(r"\s+", " ", text).strip()


def _variants(text: str) -> list[str]:
    """The text as printed, plus line-break hyphenation joined two ways ('re- use')."""
    t = normalise(text)
    out = [t, re.sub(r"(?<=\w)- (?=\w)", "-", t), re.sub(r"(?<=\w)- (?=\w)", "", t)]
    return list(dict.fromkeys(out))


def _pattern(expected: str, flags: int = 0) -> re.Pattern[str]:
    """Word-bounded: 'CE' is not found inside 'DEVICE'."""
    left = r"(?<!\w)" if re.match(r"\w", expected[0]) else ""
    right = r"(?!\w)" if re.match(r"\w", expected[-1]) else ""
    return re.compile(left + re.escape(expected) + right, flags)


@dataclass(frozen=True)
class Match:
    kind: MatchKind
    actual: str | None = None


def locate(expected: str, texts: Sequence[str]) -> Match:
    """Find `expected` in any of `texts` (whole page text in one or more reading orders)."""
    exp = normalise(expected)
    if not exp:
        return Match("ABSENT")
    hay = [v for t in texts for v in _variants(t)]
    if any(_pattern(exp).search(h) for h in hay):
        return Match("FOUND", exp)
    for h in hay:
        m = _pattern(exp, re.IGNORECASE).search(h)
        if m:
            return Match("CASE", m.group(0))
    n = len(exp.split(" "))
    best, best_text = 0.0, None
    for h in (normalise(t) for t in texts):
        words = h.split(" ")
        for size in sorted({max(1, n - 1), n, n + 1}):
            for i in range(len(words) - size + 1):
                cand = " ".join(words[i : i + size])
                ratio = SequenceMatcher(None, exp, cand, autojunk=False).ratio()
                if ratio > best:
                    best, best_text = ratio, cand
    return Match("NEAR", best_text) if best >= NEAR_RATIO else Match("ABSENT")


# ---- report ----


@dataclass(frozen=True)
class ElementResult:
    element_key: str
    kind: str
    status: Status
    severity: Severity  # what a problem with this element weighs: blocking or review
    expected: Any
    actual: Any
    rules: tuple[tuple[str, str], ...]  # (rule key, citation)

    def as_dict(self) -> dict[str, Any]:
        return {
            "element_key": self.element_key,
            "kind": self.kind,
            "status": self.status,
            "severity": self.severity,
            "expected": self.expected,
            "actual": self.actual,
            "rules": [{"rule": r, "citation": c} for r, c in self.rules],
        }


@dataclass(frozen=True)
class UploadReport:
    file_sha256: str
    pages: int
    text_layer: bool
    symbol_mode: Literal["project", "outside", "unknown"]
    production_basis: Literal["supplied", "barcode", "none"]
    elements: tuple[ElementResult, ...]
    findings: tuple[Finding, ...]
    decoded: Mapping[str, Any] | None = None
    checker_version: str = CHECKER_VERSION
    counts: Mapping[str, int] = field(default_factory=dict)
    text_source: Literal["text_layer", "ocr", "none"] = "text_layer"

    @property
    def verdict(self) -> str:
        sev = {f.severity for f in self.findings}
        if "blocking" in sev:
            return "BLOCKED"
        return "REVIEW_REQUIRED" if "review" in sev else "SELECTED_CHECKS_PASSED"

    def as_dict(self) -> dict[str, Any]:
        return {
            "file_sha256": self.file_sha256,
            "verdict": self.verdict,
            "checker_version": self.checker_version,
            "pages": self.pages,
            "text_layer": self.text_layer,
            "text_source": self.text_source,
            "symbol_mode": self.symbol_mode,
            "production_basis": self.production_basis,
            "counts": {
                s: sum(f.severity == s for f in self.findings)
                for s in ("blocking", "review", "info")
            },
            "elements": [e.as_dict() for e in self.elements],
            "findings": [f.as_dict() for f in self.findings],
            "decoded": self.decoded,
        }


# ---- reading the file ----


@dataclass(frozen=True)
class _Span:
    text: str
    x: float  # baseline origin, top-left coordinates
    y: float
    size: float


def open_pdf(pdf: bytes) -> pymupdf.Document:
    if not pdf.lstrip()[:5] == b"%PDF-":
        raise UploadError("the file is not a PDF")
    try:
        doc = pymupdf.open(stream=pdf, filetype="pdf")
    except Exception as exc:  # any parser failure is a bad upload, never a pass
        raise UploadError("the PDF could not be read") from exc
    if doc.needs_pass or doc.is_encrypted:
        doc.close()
        raise UploadError("the PDF is encrypted")
    if doc.page_count < 1:
        doc.close()
        raise UploadError("the PDF has no pages")
    return doc


def _spans(page: pymupdf.Page) -> list[_Span]:
    out = []
    for block in page.get_text("dict")["blocks"]:
        for line in block.get("lines", []):
            for s in line["spans"]:
                if s["text"].strip():
                    out.append(
                        _Span(normalise(s["text"]), s["origin"][0], s["origin"][1], s["size"])
                    )
    return out


def _ocr_words(page: pymupdf.Page) -> list[str]:
    """Words read by Tesseract from the rendered page (bundled English model; deterministic)."""
    try:
        tp = page.get_textpage_ocr(language="eng", dpi=OCR_DPI, full=True, tessdata=str(TESSDATA))
    except (RuntimeError, ValueError):  # no usable Tesseract: report UNKNOWN, never guess
        return []
    return [str(w[4]) for w in page.get_text("words", textpage=tp, sort=True)]


def _page_png(page: pymupdf.Page) -> bytes:
    inches = (page.rect.width / 72) * (page.rect.height / 72)
    dpi = min(BARCODE_DPI, int((MAX_PIXELS / max(inches, 1e-6)) ** 0.5))
    return bytes(page.get_pixmap(dpi=max(dpi, 72)).tobytes("png"))


_HRI = re.compile(r"\(\d{2,4}\)[^\s()]+(?:\s*\(\d{2,4}\)[^\s()]+)*")


def _printed_hri(texts: Sequence[str]) -> str | None:
    found = [m.group(0) for t in texts for m in _HRI.finditer(normalise(t))]
    with_di = [h for h in found if "(01)" in h]
    return max(with_di or found, key=len) if found else None


# ---- the check ----


def check_upload(
    pdf: bytes,
    plan: SlotPlan,
    compiled: CompiledSet,
    facts: Mapping[str, Any],
    *,
    lot: str | None = None,
    expiry: date | None = None,
    known_symbols: Iterable[str] = (),
    library: PhraseLibrary | None = None,
    ocr: bool = True,
) -> UploadReport:
    """`lot` / `expiry`: the production record to compare the barcode with, if the user has one.
    `library`: approved phrases and symbols; any printed but not required goes to review."""
    sha = bytes_hash(pdf)
    findings: list[Finding] = []
    with open_pdf(pdf) as doc:
        pages = doc.page_count
        page = doc[0]
        words = page.get_text("words")
        texts = [
            " ".join(w[4] for w in words),
            " ".join(w[4] for w in page.get_text("words", sort=True)),
        ]
        spans = _spans(page)
        text_layer = bool(words)
        known = set(known_symbols) | {s.symbol_key for s in plan.slots if s.symbol_key}
        symbol_mode: Literal["project", "outside", "unknown"] = (
            "unknown"
            if not text_layer
            else "project"
            if locate(FOOTER, texts).kind == "FOUND"
            else "outside"
        )
        finder = SymbolFinder(page) if symbol_mode == "project" else None
        if pages > 1:
            findings.append(
                Finding("MULTI_PAGE", None, "review", f"only page 1 of {pages} was checked")
            )
        text_source: Literal["text_layer", "ocr", "none"] = "text_layer"
        if not text_layer:
            ocr_words = _ocr_words(page) if ocr else []
            text_source = "ocr" if ocr_words else "none"
            if ocr_words:
                texts = [" ".join(ocr_words)]
            findings.append(
                Finding(
                    "NO_TEXT_LAYER",
                    None,
                    "review",
                    "the page has no text layer (a scan or outlined text): text was read by OCR "
                    "(English model); text OCR confirms counts as found, text it cannot read is "
                    "UNKNOWN for review (OCR never passes a missing element or blocks on a misread)"
                    if ocr_words
                    else "the page has no text layer (a scan or outlined text) and OCR read "
                    "nothing: every text element is UNKNOWN",
                )
            )
        for key, problem in plan.issues:
            findings.append(Finding("EXPECTED_CONTENT_UNRESOLVED", key, "blocking", problem))
        for u in compiled.unresolved:
            sev: Severity = "review" if u.kind.value == "JUDGMENT_REQUIRED" else "blocking"
            findings.append(Finding(f"UNRESOLVED_{u.kind.value}", u.key, sev, u.detail))

        decoded: dict[str, Any] | None = None
        basis: Literal["supplied", "barcode", "none"] = "none"
        udi = next((s for s in plan.slots if s.kind == "barcode"), None)
        if udi is not None:
            decoded = _check_barcode(
                _page_png(page), udi, texts, text_layer, compiled, facts, lot, expiry, findings
            )
        if lot is not None or expiry is not None:
            basis = "supplied"
        elif decoded is not None and decoded.get("elements"):
            basis = "barcode"
        if (lot is None or expiry is None) and udi is not None:
            missing = " and ".join(
                n for n, v in (("lot", lot), ("expiry date", expiry)) if v is None
            )
            findings.append(
                Finding(
                    "PRODUCTION_NOT_SUPPLIED",
                    udi.element_key,
                    "info",
                    f"no {missing} supplied: the barcode's production identifiers were checked for "
                    "presence and against the printed text only, not against a production record",
                )
            )
        in_barcode = (decoded or {}).get("elements") or {}
        # What must stand beside the lot and use-by symbols: the production record if supplied,
        # else what the label's own barcode says.
        values = {
            "LOT": lot or in_barcode.get("10"),
            "USE_BY": expiry.isoformat() if expiry else _iso_date(in_barcode.get("17")),
        }

        expected_of: dict[str, Any] = {}
        for slot in plan.slots:
            if slot.kind == "barcode":
                ob = compiled.obligations.get(slot.element_key)
                expected_of[slot.element_key] = {
                    "01": ob.required_value if ob else None,
                    "requires": [
                        ai
                        for ai, needed in (
                            ("17", _needs_expiry(facts)),
                            ("10", bool(facts.get("has_lot_or_batch_number"))),
                        )
                        if needed
                    ],
                }
                continue
            sev_bad: Severity = "blocking" if slot.obligation else "review"
            is_value = slot.symbol_key in VALUE_SYMBOLS
            expected_of[slot.element_key] = slot.text or slot.symbol_key
            if slot.text and not is_value:
                _check_text(slot, texts, text_layer, sev_bad, findings, ocr=text_source == "ocr")
            if slot.phrase_key and slot.phrase_status != APPROVED:
                findings.append(
                    Finding(
                        "UNAPPROVED_PHRASE",
                        slot.element_key,
                        "blocking",
                        f"the required wording {slot.phrase_key} ({compiled.context.language}) is "
                        f"{slot.phrase_status}; only approved phrases may be released",
                        APPROVED,
                        slot.phrase_status,
                    )
                )
            if slot.kind == "symbol":
                caption = values.get(slot.symbol_key or "", slot.text)
                if is_value:
                    expected_of[slot.element_key] = caption or "the value in the barcode"
                _check_symbol(
                    page, finder, slot, caption, spans, symbol_mode, known, sev_bad, findings
                )
        if library is not None and text_layer:
            _check_unexpected(library, plan, compiled.context.language, texts, finder, findings)

    elements = tuple(_element(slot, expected_of, compiled, findings) for slot in plan.slots)
    return UploadReport(
        sha,
        pages,
        text_layer,
        symbol_mode,
        basis,
        elements,
        tuple(findings),
        decoded,
        text_source=text_source,
    )


def _iso_date(yymmdd: str | None) -> str | None:
    """A barcode's AI (17) as the date the label prints. GS1 day 00 means the last day."""
    try:
        yy, mm, dd = (int(yymmdd[i : i + 2]) for i in (0, 2, 4)) if yymmdd else (0, 0, 0)
        return date(2000 + yy, mm, dd or monthrange(2000 + yy, mm)[1]).isoformat()
    except ValueError:
        return None


def _needs_expiry(facts: Mapping[str, Any]) -> bool:
    return bool(facts.get("has_expiration_date")) and isinstance(
        facts.get("shelf_life_months"), int
    )


def _check_text(
    slot: Slot,
    texts: Sequence[str],
    text_layer: bool,
    sev: Severity,
    findings: list[Finding],
    *,
    ocr: bool = False,
) -> None:
    key, expected = slot.element_key, normalise(slot.text)
    if ocr:
        # OCR may confirm presence; it never proves absence or a wrong value.
        m = locate(slot.text, texts)
        if m.kind != "FOUND":
            findings.append(
                Finding(
                    "TEXT_UNKNOWN",
                    key,
                    "review",
                    "OCR could not confirm this text: check it by eye",
                    expected,
                    m.actual,
                )
            )
        return
    if not text_layer:
        findings.append(
            Finding("TEXT_UNKNOWN", key, "review", "no text layer: confirm by eye", expected)
        )
        return
    m = locate(slot.text, texts)
    if m.kind == "CASE":
        findings.append(
            Finding(
                "TEXT_CASE_DIFFERS",
                key,
                "review",
                "the required text is printed with different capitalisation",
                expected,
                m.actual,
            )
        )
    elif m.kind == "NEAR":
        findings.append(
            Finding(
                "TEXT_ALTERED",
                key,
                sev,
                "similar but different text is printed instead of the required wording",
                expected,
                m.actual,
            )
        )
    elif m.kind == "ABSENT":
        findings.append(
            Finding("TEXT_MISSING", key, sev, "the required text is not on the label", expected)
        )


def _symbol_beside(
    spans: Sequence[_Span], caption: str, places: Sequence[Rect]
) -> tuple[bool, Rect | None]:
    """(is the value printed after a picture at all?, the place found directly before it).
    Matching text runs next to a picture, not page text, keeps the lot inside
    '(10)DEMO-LOT-001' from standing in for the lot beside its symbol (the D-003 trap)."""
    cap = normalise(caption)
    printed = False
    for sp in spans:
        if re.match(r"\(\d{2,4}\)", sp.text):
            continue
        if not (sp.text.startswith(cap) or (len(sp.text) >= 4 and cap.startswith(sp.text))):
            continue
        printed = True
        for box in places:
            beside = abs(sp.x - box[2] - CAPTION_GAP) <= 1.5
            level = box[1] - sp.size <= sp.y <= box[3] + sp.size
            if beside and level:
                return True, box
    return printed, None


def _picture_before(
    page: pymupdf.Page, spans: Sequence[_Span], caption: str, symbol: str, known: set[str]
) -> str | None:
    """Names the wrong picture printed where the expected one belongs (message only)."""
    cap = normalise(caption)
    width, height = symbol_size(symbol)
    for sp in spans:
        if not sp.text.startswith(cap) or sp.x < width + CAPTION_GAP:
            continue
        right, middle = sp.x - CAPTION_GAP, sp.y - sp.size * 0.375
        box = (right - width, middle - height / 2, right, middle + height / 2)
        found = read_symbol(page, symbol, box, known).looks_like
        if found is not None:
            return found
    return None


def _check_symbol(
    page: pymupdf.Page,
    finder: SymbolFinder | None,
    slot: Slot,
    caption: str | None,
    spans: Sequence[_Span],
    mode: str,
    known: set[str],
    sev: Severity,
    findings: list[Finding],
) -> None:
    key, symbol = slot.element_key, slot.symbol_key
    if finder is None or symbol is None or caption is None:
        why = (
            "no text layer"
            if mode == "unknown"
            else "its value could not be read from the barcode or the request"
            if caption is None
            else "outside artwork: this checker reads only the project's own symbol drawings"
        )
        findings.append(
            Finding(
                "SYMBOL_UNKNOWN",
                key,
                "review",
                f"symbol {symbol} could not be checked ({why}); confirm it by eye",
                symbol,
            )
        )
        return
    places = finder.find(symbol)
    if not caption:  # the symbol stands alone: the picture itself is the content
        if not places:
            findings.append(
                Finding("SYMBOL_MISSING", key, sev, f"symbol {symbol} is not on the label", symbol)
            )
        return
    printed, box = _symbol_beside(spans, caption, places)
    if box is not None:
        return
    if not printed:
        findings.append(
            Finding(
                "SYMBOL_MISSING",
                key,
                sev,
                f"symbol {symbol} with its text is not on the label",
                normalise(caption),
            )
        )
        return
    looks_like = _picture_before(page, spans, caption, symbol, known)
    findings.append(
        Finding(
            "SYMBOL_IMAGE_MISMATCH",
            key,
            "blocking",
            f"the picture before {normalise(caption)!r} is not {symbol}"
            + (f"; it looks like {looks_like}" if looks_like else "; not a known symbol"),
            symbol,
            looks_like,
        )
    )


def _check_unexpected(
    library: PhraseLibrary,
    plan: SlotPlan,
    language: str,
    texts: Sequence[str],
    finder: SymbolFinder | None,
    findings: list[Finding],
) -> None:
    """Approved library content printed but not required for this variant (ORPHAN_REVIEW):
    e.g. old artwork still carrying the MR Unsafe symbol after an MR Conditional change.
    Sentences only (two words or more): a caption like 'LOT' also occurs inside lot codes."""
    phrases = {s.phrase_key for s in plan.slots if s.phrase_key}
    symbols = {s.symbol_key for s in plan.slots if s.symbol_key}
    for p in library.phrases:
        tr = p.translations.get(language)
        if p.key in phrases or tr is None or len(normalise(tr.text).split(" ")) < 2:
            continue
        if locate(tr.text, texts).kind == "FOUND":
            findings.append(
                Finding(
                    "UNEXPECTED_CONTENT",
                    p.key,
                    "review",
                    f"approved phrase {p.key} is printed but no rule requires it for this "
                    "variant: confirm it should stay",
                    None,
                    normalise(tr.text),
                )
            )
    if finder is None:
        return
    for sym in library.symbols:
        if sym.key not in symbols and sym.key in drawable() and finder.find(sym.key):
            findings.append(
                Finding(
                    "UNEXPECTED_CONTENT",
                    sym.key,
                    "review",
                    f"symbol {sym.key} is printed but no rule requires it for this variant: "
                    "confirm it should stay",
                    None,
                    sym.meaning,
                )
            )


def _check_barcode(
    png: bytes,
    slot: Slot,
    texts: Sequence[str],
    text_layer: bool,
    compiled: CompiledSet,
    facts: Mapping[str, Any],
    lot: str | None,
    expiry: date | None,
    findings: list[Finding],
) -> dict[str, Any] | None:
    key = slot.element_key
    sev: Severity = "blocking" if slot.obligation else "review"
    try:
        sym = decode_gs1_datamatrix(png)
    except BarcodeNotFound as exc:
        findings.append(Finding("UDI_NOT_DECODED", key, sev, str(exc)))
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
            Finding("UDI_NOT_GS1", key, sev, "the barcode is a plain DataMatrix, not GS1 (no FNC1)")
        )
        return info
    if sym.elements is None:
        findings.append(
            Finding("UDI_INVALID", key, sev, f"barcode data is not valid GS1: {sym.parse_error}")
        )
        return info
    ob = compiled.obligations.get(key)
    if ob is not None and sym.elements.get("01") != ob.required_value:
        findings.append(
            Finding(
                "UDI_DI_MISMATCH",
                key,
                sev,
                "the decoded device identifier is not the approved GTIN for this variant",
                ob.required_value,
                sym.elements.get("01"),
            )
        )
    required = {"17": _needs_expiry(facts), "10": bool(facts.get("has_lot_or_batch_number"))}
    supplied = {"17": expiry.strftime("%y%m%d") if expiry else None, "10": lot}
    names = {"17": "expiry date", "10": "lot"}
    for ai in ("17", "10"):
        got = sym.elements.get(ai)
        if required[ai] and got is None:
            findings.append(
                Finding(
                    "UDI_PI_MISSING",
                    key,
                    sev,
                    f"the {names[ai]} ({ai}) required for this product is not in the barcode "
                    "(21 CFR 801.40(b); MDR Art. 27(1)(a))",
                )
            )
        elif got is not None and supplied[ai] is not None and got != supplied[ai]:
            findings.append(
                Finding(
                    "UDI_PI_MISMATCH",
                    key,
                    sev,
                    f"the barcode's {names[ai]} ({ai}) differs from the production record supplied",
                    supplied[ai],
                    got,
                )
            )
    if not text_layer:
        findings.append(
            Finding(
                "HRI_UNKNOWN",
                key,
                "review",
                "no text layer: the printed UDI text cannot be compared with the barcode",
            )
        )
        return info
    printed = _printed_hri(texts)
    if printed is None:
        findings.append(
            Finding(
                "HRI_NOT_FOUND",
                key,
                sev,
                "the UDI is not printed in human-readable form next to the barcode",
                sym.decoder_hri,
            )
        )
        return info
    info["printed_hri"] = printed
    try:
        printed_elements: dict[str, str] | None = parse_hri(
            re.sub(r"\s+", "", printed), validate=False
        )
    except GS1Error:
        printed_elements = None
    if printed_elements != sym.elements:
        findings.append(
            Finding(
                "HRI_BARCODE_MISMATCH",
                key,
                "blocking",
                "the printed human-readable UDI differs from the barcode data",
                sym.elements,
                printed_elements or printed,
            )
        )
    return info


def _element(
    slot: Slot, expected_of: Mapping[str, Any], compiled: CompiledSet, findings: list[Finding]
) -> ElementResult:
    mine = [f for f in findings if f.element_key == slot.element_key and f.severity != "info"]
    status: Status = "FOUND"
    actual: Any = None
    for f in mine:
        st = _STATUS_OF.get(f.check_id, "MISMATCH")
        if _RANK[st] > _RANK[status]:
            status, actual = st, f.actual
    ob = compiled.obligations.get(slot.element_key)
    return ElementResult(
        slot.element_key,
        slot.kind,
        status,
        "blocking" if slot.obligation else "review",
        expected_of.get(slot.element_key),
        actual,
        ob.cited if ob else (),
    )
