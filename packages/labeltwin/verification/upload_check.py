"""Check an UPLOADED label PDF against what a variant requires (FR-45, ADR-029).

Unlike `verify.verify_label`, the file may come from anywhere: another layout, page size or tool.
So every check is position-independent. Required text must appear in the page's text layer; the
GS1 DataMatrix is decoded from the page pixels; symbol pictures are read only where they follow
this project's schematic convention. A page with no text layer (a scan or outlined artwork) is read
by OCR (bundled Tesseract, English model): OCR can only CONFIRM text (UNKNOWN -> FOUND); text it
cannot read stays UNKNOWN for review, so an OCR error never passes a missing element and never
blocks a correct one. What cannot be read (outside symbol artwork) is UNKNOWN and goes to review:
it never passes. A green result means "selected checks passed",
never "compliant". Deterministic: no AI, no network.
"""

import re
import unicodedata
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import date
from difflib import SequenceMatcher
from pathlib import Path
from typing import Any, Literal

import pymupdf

from labeltwin.authoring.render import FOOTER
from labeltwin.authoring.slots import Slot, SlotPlan
from labeltwin.authoring.symbols import box_size, identify
from labeltwin.authoring.symbols import symbol_pattern as expected_pattern
from labeltwin.compiler.model import CompiledSet
from labeltwin.domain.catalog import PhraseLibrary
from labeltwin.domain.gs1 import GS1Error, parse_hri
from labeltwin.domain.hashing import bytes_hash
from labeltwin.verification.barcode import BarcodeNotFound, decode_gs1_datamatrix
from labeltwin.verification.verify import APPROVED, Finding, Severity, read_symbol_pattern

# 0.2.0: OCR fallback for pages without a text layer
# 0.3.0: OCR model chosen from the variant's language; rendered-visibility check of text-layer text
CHECKER_VERSION = "upload-check-0.3.0"
TESSDATA = Path(__file__).parent.parent / "manufacturing" / "tessdata"
OCR_DPI = 300
# Variant language -> Tesseract model(s). English is added as a second model because headers, REF
# numbers and GS1 text are printed the same way on every language variant.
OCR_LANGUAGES: dict[str, str] = {"en": "eng", "de": "deu+eng", "fr": "fra+eng"}
VISIBILITY_DPI = 150
INK_DELTA = 60  # grey levels a pixel must differ from the region's background to count as ink
MIN_INK_FRACTION = 0.01  # below this a word's box shows no printed mark
Status = Literal["FOUND", "MISSING", "MISMATCH", "NOT_APPROVED", "UNKNOWN"]
MatchKind = Literal["FOUND", "CASE", "NEAR", "ABSENT"]

NEAR_RATIO = 0.8  # similarity at or above which absent text counts as altered, not missing
MAX_PIXELS = 40_000_000  # cap for the page image the barcode is decoded from
BARCODE_DPI = 300
MAX_PAGES = 50  # a label proof, not a document: refuse before any page is rendered
MAX_PAGE_PT = 3370.0  # longest page side (~A0, 1189 mm); larger is not a label
_CAPTION_GAP = 2.0  # pt between a symbol box and its caption (authoring/render.py)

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
    "TEXT_NOT_VISIBLE": "MISSING",
    "TEXT_OUTSIDE_PRINT_AREA": "MISSING",
    "SYMBOL_UNKNOWN": "UNKNOWN",
    "HRI_UNKNOWN": "UNKNOWN",
    "UNAPPROVED_PHRASE": "NOT_APPROVED",
}


_UDI_CODES = frozenset(
    {
        "UDI_NOT_DECODED",
        "UDI_NOT_GS1",
        "UDI_INVALID",
        "UDI_DI_MISMATCH",
        "UDI_PI_MISSING",
        "UDI_PI_MISMATCH",
        "HRI_UNKNOWN",
        "HRI_NOT_FOUND",
        "HRI_BARCODE_MISMATCH",
    }
)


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

    @property
    def udi_verification(self) -> dict[str, str]:
        """Three separate levels, so a barcode that merely decodes is never reported as verified
        against production: (1) barcode integrity, (2) printed text = barcode, (3) barcode = an
        independently SUPPLIED production record (lot/expiry). Level 3 is PRODUCTION_RECORD_MISSING
        whenever no record was supplied, even if the barcode carries a lot and expiry."""
        codes = {f.check_id for f in self.findings}
        if self.decoded is None and not codes & _UDI_CODES:
            return {
                "barcode": "NOT_APPLICABLE",
                "printed": "NOT_APPLICABLE",
                "record": "NOT_APPLICABLE",
            }
        barcode = (
            "BARCODE_INVALID"
            if codes & {"UDI_NOT_DECODED", "UDI_NOT_GS1", "UDI_INVALID", "UDI_PI_MISSING"}
            else "BARCODE_VALID"
        )
        if codes & {"HRI_NOT_FOUND", "HRI_BARCODE_MISMATCH"}:
            printed = "PRINTED_CONTENT_MISMATCH"
        elif "HRI_UNKNOWN" in codes or barcode != "BARCODE_VALID":
            printed = "PRINTED_CONTENT_UNCONFIRMED"
        else:
            printed = "PRINTED_CONTENT_MATCHED"
        if codes & {"UDI_DI_MISMATCH", "UDI_PI_MISMATCH"}:
            record = "PRODUCTION_RECORD_MISMATCH"
        elif self.production_basis != "supplied":
            record = "PRODUCTION_RECORD_MISSING"
        elif barcode != "BARCODE_VALID":
            record = "PRODUCTION_RECORD_UNCONFIRMED"
        else:
            record = "PRODUCTION_RECORD_MATCHED"
        return {"barcode": barcode, "printed": printed, "record": record}

    def as_dict(self) -> dict[str, Any]:
        return {
            "file_sha256": self.file_sha256,
            "verdict": self.verdict,
            "udi_verification": self.udi_verification,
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
    if doc.page_count > MAX_PAGES:
        n = doc.page_count
        doc.close()
        raise UploadError(f"the PDF has {n} pages; at most {MAX_PAGES} are accepted")
    first = doc[0].rect
    if max(first.width, first.height) > MAX_PAGE_PT or min(first.width, first.height) < 1:
        doc.close()
        raise UploadError("the first page's size is not a plausible label size")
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


def ocr_model(language: str, tessdata: Path = TESSDATA) -> tuple[str, bool]:
    """The Tesseract model string for a variant language, and whether it is the intended one.
    A language with no installed model falls back to English and says so (the caller reports it);
    OCR can only confirm text, so the fallback can add review work but never a pass."""
    wanted = OCR_LANGUAGES.get(language, "eng")
    if all((tessdata / f"{m}.traineddata").is_file() for m in wanted.split("+")):
        return wanted, True
    return "eng", False


def _ocr_words(page: pymupdf.Page, model: str = "eng") -> list[str]:
    """Words read by Tesseract from the rendered page (bundled models; deterministic)."""
    try:
        tp = page.get_textpage_ocr(language=model, dpi=OCR_DPI, full=True, tessdata=str(TESSDATA))
    except (RuntimeError, ValueError):  # no usable Tesseract: report UNKNOWN, never guess
        return []
    return [str(w[4]) for w in page.get_text("words", textpage=tp, sort=True)]


def _word_boxes(page: pymupdf.Page) -> list[tuple[str, pymupdf.Rect]]:
    return [(normalise(str(w[4])), pymupdf.Rect(w[:4])) for w in page.get_text("words", sort=True)]


def _locate_words(
    expected: str, boxes: Sequence[tuple[str, pymupdf.Rect]]
) -> list[pymupdf.Rect] | None:
    """Boxes of the words that spell `expected` in reading order, or None if not found as a run."""
    tokens = normalise(expected).split(" ")
    if not tokens or not tokens[0]:
        return None
    words = [w for w, _ in boxes]
    n = len(tokens)
    for i in range(len(words) - n + 1):
        if words[i : i + n] == tokens:
            return [r for _, r in boxes[i : i + n]]
    return None


def _ink_fraction(gray: Any, rect: pymupdf.Rect, scale: float) -> float:
    """Share of pixels in `rect` that differ clearly from the region's commonest grey level."""
    box = (
        int(rect.x0 * scale),
        int(rect.y0 * scale),
        max(int(rect.x1 * scale), int(rect.x0 * scale) + 1),
        max(int(rect.y1 * scale), int(rect.y0 * scale) + 1),
    )
    region = gray.crop(box)
    hist: list[int] = list(region.histogram())
    total = sum(hist)
    if total == 0:
        return 0.0
    bg = max(range(256), key=lambda i: hist[i])
    ink: int = sum(c for i, c in enumerate(hist) if abs(i - bg) >= INK_DELTA)
    return float(ink / total)


def _visibility_findings(
    page: pymupdf.Page, checks: Sequence[tuple[str, str, Severity]]
) -> list[Finding]:
    """Text found in the text layer must also be printed: inside the page, and visibly inked.
    Catches invisible text (render mode 3, white on white), text covered by an opaque shape or
    image, and text placed outside the page. A word box that cannot be located gives no verdict
    here (the text check already found the words); one that is located and shows no ink is
    reported, never passed."""
    from PIL import Image

    boxes = _word_boxes(page)
    inches = (page.rect.width / 72) * (page.rect.height / 72)
    dpi = max(36, min(VISIBILITY_DPI, int((MAX_PIXELS / max(inches, 1e-6)) ** 0.5)))
    pix = page.get_pixmap(dpi=dpi, colorspace=pymupdf.csGRAY, alpha=False)
    gray = Image.frombytes("L", (pix.width, pix.height), pix.samples)
    scale = dpi / 72
    area = page.rect
    out: list[Finding] = []
    for key, text, sev in checks:
        rects = _locate_words(text, boxes)
        if rects is None:
            continue
        outside = [r for r in rects if not area.contains(r)]
        if outside:
            out.append(
                Finding(
                    "TEXT_OUTSIDE_PRINT_AREA",
                    key,
                    sev,
                    f"{len(outside)} of {len(rects)} word(s) of the required text lie outside the "
                    "page (cut off when printed)",
                    normalise(text),
                )
            )
            continue
        blank = [r for r in rects if _ink_fraction(gray, r, scale) < MIN_INK_FRACTION]
        if blank:
            out.append(
                Finding(
                    "TEXT_NOT_VISIBLE",
                    key,
                    sev,
                    f"{len(blank)} of {len(rects)} word(s) are in the text layer but show no "
                    "printed mark (invisible, same colour as the background, or covered)",
                    normalise(text),
                )
            )
    return out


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
    visibility: bool = True,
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
            or any(sp.text.startswith(f"[{k}]") for sp in spans for k in known)
            else "outside"
        )
        if pages > 1:
            findings.append(
                Finding(
                    "MULTI_PAGE",
                    None,
                    "review",
                    f"one label per file is expected; only page 1 of {pages} was checked, so the "
                    "file cannot pass as a whole",
                )
            )
        text_source: Literal["text_layer", "ocr", "none"] = "text_layer"
        model, intended = ocr_model(compiled.context.language)
        if not text_layer:
            ocr_words = _ocr_words(page, model) if ocr else []
            if ocr and not intended:
                findings.append(
                    Finding(
                        "OCR_LANGUAGE_FALLBACK",
                        None,
                        "review",
                        f"no OCR model for language {compiled.context.language!r} is installed; "
                        "the English model was used, so fewer elements can be confirmed",
                    )
                )
            text_source = "ocr" if ocr_words else "none"
            if ocr_words:
                texts = [" ".join(ocr_words)]
            findings.append(
                Finding(
                    "NO_TEXT_LAYER",
                    None,
                    "review",
                    "the page has no text layer (a scan or outlined text): text was read by OCR "
                    f"(model {model}); text OCR confirms counts as found, text it cannot read is "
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
        lot_value = lot or ((decoded or {}).get("elements") or {}).get("10")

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
            caption_is_text = slot.kind != "symbol" or slot.phrase_key is not None
            expected_of[slot.element_key] = slot.text
            if caption_is_text:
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
                caption = lot_value if slot.symbol_key == "LOT" else slot.text
                if slot.symbol_key == "LOT":
                    expected_of[slot.element_key] = caption or "the lot printed in the barcode"
                _check_symbol(page, slot, caption, spans, symbol_mode, known, sev_bad, findings)
        if visibility and text_layer:
            visible_checks: list[tuple[str, str, Severity]] = [
                (s.element_key, s.text, "blocking" if s.obligation else "review")
                for s in plan.slots
                if s.kind != "barcode"
                and (s.kind != "symbol" or s.phrase_key is not None)
                and s.text
                and not any(f.element_key == s.element_key for f in findings)
            ]
            findings.extend(_visibility_findings(page, visible_checks))
        if library is not None and text_layer:
            _check_unexpected(
                library, plan, compiled.context.language, texts, spans, symbol_mode, findings
            )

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
        # OCR may confirm presence; it never proves absence or a wrong value. Punctuation between
        # words (the header's middle dots) is ignored on both sides: OCR reads it as '-', ':' or
        # nothing. Words and numbers must still match exactly and in order.
        m = locate(_drop_separators(slot.text), [_drop_separators(t) for t in texts])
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


_TOKEN = re.compile(r"\w+(?:[-./]\w+)*")


def _drop_separators(text: str) -> str:
    """OCR matching only: the text as its word/number tokens in order. Punctuation BETWEEN tokens
    (separators, a colon OCR adds) is ignored; hyphens, dots and slashes INSIDE a token, letters,
    accents and digits must match exactly."""
    return " ".join(_TOKEN.findall(normalise(text)))


def _caption_span(spans: Sequence[_Span], caption: str) -> _Span | None:
    """The text run that starts with the caption and has room for a symbol box on its left.
    Matching runs, not page text, keeps the lot inside '(10)DEMO-LOT-001' from standing in
    for the LOT caption (the D-003 trap)."""
    cap = normalise(caption)
    room = box_size() + _CAPTION_GAP - 0.5
    for sp in spans:
        if sp.x < room or re.match(r"\(\d{2,4}\)", sp.text):
            continue
        if sp.text.startswith(cap) or (len(sp.text) >= 4 and cap.startswith(sp.text)):
            return sp
    return None


def _check_symbol(
    page: pymupdf.Page,
    slot: Slot,
    caption: str | None,
    spans: Sequence[_Span],
    mode: str,
    known: set[str],
    sev: Severity,
    findings: list[Finding],
) -> None:
    key, symbol = slot.element_key, slot.symbol_key
    if mode != "project" or symbol is None or caption is None:
        why = (
            "no text layer"
            if mode == "unknown"
            else "the lot could not be read from the barcode or the request"
            if caption is None
            else "outside artwork: this checker reads only the project's schematic symbols"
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
    sp = _caption_span(spans, caption)
    if sp is None:
        findings.append(
            Finding(
                "SYMBOL_MISSING",
                key,
                sev,
                f"symbol {symbol} with its caption is not on the label",
                normalise(caption),
            )
        )
        return
    x0 = sp.x - box_size() - _CAPTION_GAP
    top = sp.y - sp.size  # renderer: first baseline = block top + font size
    seen = read_symbol_pattern(page, x0, top)
    if seen != expected_pattern(symbol):
        looks_like = identify(seen, known)
        findings.append(
            Finding(
                "SYMBOL_IMAGE_MISMATCH",
                key,
                "blocking",
                f"the symbol picture is not {symbol}"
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
    spans: Sequence[_Span],
    mode: str,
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
    if mode != "project":
        return
    for sym in library.symbols:
        caption = f"[{sym.key}]"
        if sym.key not in symbols and any(sp.text.startswith(caption) for sp in spans):
            findings.append(
                Finding(
                    "UNEXPECTED_CONTENT",
                    sym.key,
                    "review",
                    f"symbol {sym.key} is printed but no rule requires it for this variant: "
                    "confirm it should stay",
                    None,
                    caption,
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
