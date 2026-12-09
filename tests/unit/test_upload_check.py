"""FR-45 (ADR-029): check an UPLOADED label PDF against what a variant requires.

Written before the checker. Every fault must be caught from the file alone; anything the checker
cannot read (no text layer, outside symbol artwork) must be UNKNOWN and go to review, never pass.
"""

import io
from dataclasses import dataclass
from datetime import date
from typing import Any

import pymupdf
import pytest

from labeltwin.authoring.barcode import render_gs1_datamatrix
from labeltwin.authoring.render import RenderedLabel, render_label
from labeltwin.authoring.slots import DEMO_PRODUCTION, SlotPlan, plan_variant, resolve_slots
from labeltwin.compiler.changes import apply_change, parse_change
from labeltwin.compiler.model import CompiledSet, RuleSet, VariantContext
from labeltwin.compiler.simulate import compile_variant
from labeltwin.evaluation import mutations as M
from labeltwin.rules.loader import Dataset, load_dataset
from labeltwin.verification.upload_check import (
    UploadError,
    UploadReport,
    check_upload,
    locate,
)
from tests.integration.test_authoring_verification import drafted

ON = date(2026, 12, 5)
SKU = "CVC-7020-20-1L"


@pytest.fixture(scope="module")
def ds() -> Dataset:
    return load_dataset()


@dataclass
class Label:
    compiled: CompiledSet
    facts: dict[str, Any]
    plan: SlotPlan
    rendered: RenderedLabel

    @property
    def pdf(self) -> bytes:
        return self.rendered.pdf

    @property
    def hri(self) -> str:
        return next(s.text for s in self.plan.slots if s.kind == "barcode")

    @property
    def expiry(self) -> date:
        return DEMO_PRODUCTION.expiry(self.facts["shelf_life_months"])


def make(
    ds: Dataset, market: str = "US", lang: str = "en", pack: str = "unit", sku: str = SKU
) -> Label:
    ctx = VariantContext(sku, pack, market, lang)
    compiled = compile_variant(ds.family, ds.baseline.revision, ctx, RuleSet.active(ds.rules), ON)
    facts = ds.family.fact_view(sku, ds.baseline.revision, pack)
    plan = plan_variant(ds, ds.family, compiled, facts)
    assert not plan.issues
    return Label(compiled, facts, plan, render_label(plan, ds.templates[pack]))


def run(ds: Dataset, lab: Label, pdf: bytes, **kw: Any) -> UploadReport:
    return check_upload(
        pdf,
        lab.plan,
        lab.compiled,
        lab.facts,
        known_symbols=[s.key for s in ds.library.symbols],
        library=ds.library,
        **kw,
    )


def supplied(lab: Label) -> dict[str, Any]:
    return {"lot": DEMO_PRODUCTION.lot, "expiry": lab.expiry}


def status(report: UploadReport, key: str) -> str:
    return next(e.status for e in report.elements if e.element_key == key)


def codes(report: UploadReport, key: str | None = "*") -> set[str]:
    return {f.check_id for f in report.findings if key == "*" or f.element_key == key}


# ---- clean labels ----


@pytest.mark.parametrize("market,lang", [("US", "en"), ("EU", "de"), ("EU", "fr")])
def test_clean_project_label_passes(ds: Dataset, market: str, lang: str) -> None:
    """FR-45: a correct label passes, every required element FOUND, symbols read from pixels."""
    lab = make(ds, market, lang)
    report = run(ds, lab, lab.pdf, **supplied(lab))
    assert report.verdict == "SELECTED_CHECKS_PASSED", [f.as_dict() for f in report.findings]
    assert {e.element_key for e in report.elements} == {s.element_key for s in lab.plan.slots}
    assert all(e.status == "FOUND" for e in report.elements)
    assert report.symbol_mode == "project" and report.text_layer
    assert report.production_basis == "supplied"
    assert report.decoded is not None and report.decoded["elements"]["01"] == (
        lab.compiled.obligations["UDI_DI"].required_value
    )


def test_every_element_carries_its_rule_citations(ds: Dataset) -> None:
    """FR-45 + traceability: each required element names the rules and clauses behind it."""
    lab = make(ds)
    report = run(ds, lab, lab.pdf)
    rx = next(e for e in report.elements if e.element_key == "RX_STATEMENT")
    assert rx.rules == lab.compiled.obligations["RX_STATEMENT"].cited and rx.rules
    header = next(e for e in report.elements if e.element_key == "DEVICE_IDENTIFICATION")
    assert header.rules == () and header.severity == "review"


def test_without_production_values_checks_consistency_only(ds: Dataset) -> None:
    """FR-45: no lot/expiry supplied: passes, but says the PI was not checked against a record."""
    lab = make(ds)
    report = run(ds, lab, lab.pdf)
    assert report.verdict == "SELECTED_CHECKS_PASSED"
    assert report.production_basis == "barcode"
    assert "PRODUCTION_NOT_SUPPLIED" in codes(report)


# ---- text faults ----


def test_removed_phrase_is_missing(ds: Dataset) -> None:
    lab = make(ds)
    pdf = M.remove_element(lab.pdf, lab.rendered.layout, "RX_STATEMENT")
    report = run(ds, lab, pdf, **supplied(lab))
    assert report.verdict == "BLOCKED"
    assert status(report, "RX_STATEMENT") == "MISSING"
    assert "TEXT_MISSING" in codes(report, "RX_STATEMENT")


def test_altered_text_is_a_mismatch_showing_what_was_printed(ds: Dataset) -> None:
    lab = make(ds)
    pdf = M.replace_text(lab.pdf, lab.rendered.layout, "RX_STATEMENT", "Rx 0nly")
    report = run(ds, lab, pdf, **supplied(lab))
    assert report.verdict == "BLOCKED"
    assert status(report, "RX_STATEMENT") == "MISMATCH"
    f = next(f for f in report.findings if f.element_key == "RX_STATEMENT")
    assert f.check_id == "TEXT_ALTERED" and f.actual == "Rx 0nly" and f.expected == "Rx only"


def test_unrelated_text_in_place_of_an_element_is_missing(ds: Dataset) -> None:
    lab = make(ds)
    pdf = M.replace_text(
        lab.pdf, lab.rendered.layout, "MANUFACTURER_ADDRESS", "Contact your distributor"
    )
    report = run(ds, lab, pdf, **supplied(lab))
    assert status(report, "MANUFACTURER_ADDRESS") == "MISSING"
    assert report.verdict == "BLOCKED"


def test_capitalisation_change_goes_to_review_never_passes(ds: Dataset) -> None:
    lab = make(ds)
    pdf = M.replace_text(lab.pdf, lab.rendered.layout, "RX_STATEMENT", "RX ONLY")
    report = run(ds, lab, pdf, **supplied(lab))
    assert report.verdict == "REVIEW_REQUIRED"
    assert status(report, "RX_STATEMENT") == "MISMATCH"
    assert "TEXT_CASE_DIFFERS" in codes(report, "RX_STATEMENT")


def test_unapproved_wording_blocks(ds: Dataset) -> None:
    """FR-45 + FR-33: the required wording itself must be approved."""
    lab = make(ds)
    plan = resolve_slots(
        lab.compiled,
        lab.facts,
        drafted(ds.library),
        ds.family.sku(SKU).catalog_no,
        ds.templates["unit"].slot_order,
        DEMO_PRODUCTION,
        ds.family.header_template,
    )
    report = check_upload(lab.pdf, plan, lab.compiled, lab.facts, **supplied(lab))
    assert report.verdict == "BLOCKED"
    assert status(report, "RX_STATEMENT") == "NOT_APPROVED"
    assert "UNAPPROVED_PHRASE" in codes(report, "RX_STATEMENT")


def after(ds: Dataset, lab: Label, change: dict[str, Any]) -> Label:
    """What the same variant requires after a change; the artwork stays the old one."""
    family, rules = apply_change(
        ds.family, list(ds.rules), ds.baseline.revision, parse_change(change)
    )
    ctx = lab.compiled.context
    compiled = compile_variant(family, ds.baseline.revision, ctx, RuleSet.active(rules), ON)
    facts = family.fact_view(ctx.sku, ds.baseline.revision, ctx.pack_level)
    return Label(compiled, facts, plan_variant(ds, family, compiled, facts), lab.rendered)


def test_old_artwork_against_a_new_requirement(ds: Dataset) -> None:
    """FR-45 with a change: new elements MISSING; the retired symbol is flagged for review."""
    old = make(ds)
    new = after(ds, old, {"type": "facts", "skus": "all", "set": {"mri_safety": "MR Conditional"}})
    report = run(ds, new, old.pdf, **supplied(old))
    assert status(report, "MR_CONDITIONAL_SYMBOL") == "MISSING"
    assert status(report, "MR_CONDITIONS_STATEMENT") == "MISSING"
    assert "UNEXPECTED_CONTENT" in codes(report, "MR_UNSAFE")
    assert report.verdict == "BLOCKED"


def test_text_no_longer_required_goes_to_review(ds: Dataset) -> None:
    """ORPHAN_REVIEW for uploads: 'Rx only' printed after the device stops being Rx."""
    old = make(ds)
    new = after(ds, old, {"type": "facts", "skus": "all", "set": {"rx_device": False}})
    report = run(ds, new, old.pdf, **supplied(old))
    assert "RX_STATEMENT" not in {e.element_key for e in report.elements}
    assert "UNEXPECTED_CONTENT" in codes(report, "RX_ONLY")
    assert report.verdict == "REVIEW_REQUIRED"


# ---- barcode faults ----


@pytest.mark.parametrize(
    "fault,code",
    [
        ("corrupt_gtin", "UDI_INVALID"),
        ("wrong_di", "UDI_DI_MISMATCH"),
        ("drop_pi", "UDI_PI_MISSING"),
        ("plain_datamatrix", "UDI_NOT_GS1"),
        ("alter_hri", "HRI_BARCODE_MISMATCH"),
        ("damage_barcode", "UDI_NOT_DECODED"),
    ],
)
def test_barcode_faults_block(ds: Dataset, fault: str, code: str) -> None:
    """FR-45 + FR-41: decoded from the page pixels, never from the file's text."""
    lab = make(ds)
    layout = lab.rendered.layout
    other = make(ds, sku="CVC-7020-15-1L").compiled.obligations["UDI_DI"].required_value
    pdf = {
        "corrupt_gtin": lambda: M.corrupt_gtin(lab.pdf, layout, lab.hri),
        "wrong_di": lambda: M.wrong_di(lab.pdf, layout, lab.hri, other),
        "drop_pi": lambda: M.drop_pi(lab.pdf, layout, lab.hri),
        "plain_datamatrix": lambda: M.plain_datamatrix(lab.pdf, layout, lab.hri),
        "alter_hri": lambda: M.alter_hri(lab.pdf, layout, lab.hri),
        "damage_barcode": lambda: M.damage_barcode(lab.pdf, layout),
    }[fault]()
    report = run(ds, lab, pdf, **supplied(lab))
    assert report.verdict == "BLOCKED"
    assert code in codes(report, "UDI_DI"), [f.as_dict() for f in report.findings]
    assert status(report, "UDI_DI") != "FOUND"


def test_supplied_lot_and_expiry_must_match_the_barcode(ds: Dataset) -> None:
    lab = make(ds)
    wrong_lot = run(ds, lab, lab.pdf, lot="OTHER-LOT", expiry=lab.expiry)
    assert wrong_lot.verdict == "BLOCKED" and "UDI_PI_MISMATCH" in codes(wrong_lot, "UDI_DI")
    wrong_expiry = run(ds, lab, lab.pdf, lot=DEMO_PRODUCTION.lot, expiry=date(2030, 1, 31))
    assert wrong_expiry.verdict == "BLOCKED"
    assert "UDI_PI_MISMATCH" in codes(wrong_expiry, "UDI_DI")


# ---- symbols ----


@pytest.mark.parametrize("other", ["DO_NOT_REUSE", None])
def test_wrong_or_missing_symbol_picture_blocks(ds: Dataset, other: str | None) -> None:
    """ADR-022, ADR-038: the CE mark stands alone, so a wrong picture means it is not there."""
    lab = make(ds, "EU", "de")
    pdf = M.wrong_symbol_image(lab.pdf, lab.rendered.layout, "CE_MARK", other)
    report = run(ds, lab, pdf, **supplied(lab))
    assert report.verdict == "BLOCKED"
    assert "SYMBOL_MISSING" in codes(report, "CE_MARK")
    assert status(report, "CE_MARK") == "MISSING"


def test_wrong_picture_before_the_right_lot_blocks(ds: Dataset) -> None:
    """The lot itself is printed correctly; only the symbol before it is another one."""
    lab = make(ds, "EU", "de")
    pdf = M.wrong_symbol_image(lab.pdf, lab.rendered.layout, "LOT_NUMBER", "MEDICAL_DEVICE")
    report = run(ds, lab, pdf, **supplied(lab))
    assert report.verdict == "BLOCKED"
    found = [f for f in report.findings if f.check_id == "SYMBOL_IMAGE_MISMATCH"]
    assert [(f.element_key, f.expected, f.actual) for f in found] == [
        ("LOT_NUMBER", "LOT", "MEDICAL_DEVICE")
    ]
    assert status(report, "LOT_NUMBER") == "MISMATCH"


def test_removed_lot_caption_is_missing_although_the_lot_is_in_the_hri(ds: Dataset) -> None:
    """The D-003 trap: the lot code also appears inside '(10)DEMO-LOT-001' and must not count."""
    lab = make(ds, "EU", "de")
    pdf = M.remove_element(lab.pdf, lab.rendered.layout, "LOT_NUMBER")
    report = run(ds, lab, pdf, **supplied(lab))
    assert status(report, "LOT_NUMBER") == "MISSING"
    assert report.verdict == "BLOCKED"


def test_removed_ce_caption_is_missing_in_project_artwork(ds: Dataset) -> None:
    lab = make(ds, "EU", "fr")
    pdf = M.remove_element(lab.pdf, lab.rendered.layout, "CE_MARK")
    report = run(ds, lab, pdf, **supplied(lab))
    assert status(report, "CE_MARK") == "MISSING" and report.verdict == "BLOCKED"


# ---- outside artwork ----

A5 = (420.0, 298.0)


def outside_label(lab: Label, lines: list[str], hri: str) -> bytes:
    """A label laid out by someone else: other page size, order, fonts and line breaks."""
    doc = pymupdf.open()
    page = doc.new_page(width=A5[0], height=A5[1])
    y = 30.0
    for line in lines:
        page.insert_text((150, y), line, fontname="helv", fontsize=11)
        y += 16
    png = render_gs1_datamatrix(hri, px_per_module=6).png
    page.insert_image(pymupdf.Rect(20, 30, 120, 130), stream=png)
    page.insert_text((20, 150), hri, fontname="helv", fontsize=8)
    out = io.BytesIO()
    doc.save(out)
    doc.close()
    return out.getvalue()


def us_lines(lab: Label, *, rx: bool = True) -> list[str]:
    text = {s.element_key: s.text for s in lab.plan.slots}
    name, address = text["MANUFACTURER_NAME"], text["MANUFACTURER_ADDRESS"]
    head, _, tail = address.partition(", Kerala")
    lines = [
        "Instructions: see IFU",
        *([text["RX_STATEMENT"]] if rx else []),
        name,
        head + ",",  # the address wraps over two lines
        "Kerala" + tail,
        text["DEVICE_IDENTIFICATION"],
    ]
    return lines


OUTSIDE_HRI = "(01){gtin}(17)270630(10)B2026-77"


def test_outside_artwork_text_found_symbols_unknown(ds: Dataset) -> None:
    """FR-45: position-independent; symbols it cannot read are UNKNOWN (review), never a pass."""
    lab = make(ds)
    gtin = lab.compiled.obligations["UDI_DI"].required_value
    pdf = outside_label(lab, us_lines(lab), OUTSIDE_HRI.format(gtin=gtin))
    report = run(ds, lab, pdf)
    for key in ("RX_STATEMENT", "MANUFACTURER_NAME", "MANUFACTURER_ADDRESS", "UDI_DI"):
        assert status(report, key) == "FOUND", (key, [f.as_dict() for f in report.findings])
    assert report.symbol_mode == "outside"
    assert status(report, "MR_UNSAFE_SYMBOL") == "UNKNOWN"
    assert report.verdict == "REVIEW_REQUIRED"
    assert report.production_basis == "barcode"
    matched = run(ds, lab, pdf, lot="B2026-77", expiry=date(2027, 6, 30))
    assert "UDI_PI_MISMATCH" not in codes(matched)


def test_outside_artwork_missing_statement_blocks(ds: Dataset) -> None:
    lab = make(ds)
    gtin = lab.compiled.obligations["UDI_DI"].required_value
    pdf = outside_label(lab, us_lines(lab, rx=False), OUTSIDE_HRI.format(gtin=gtin))
    report = run(ds, lab, pdf)
    assert status(report, "RX_STATEMENT") == "MISSING" and report.verdict == "BLOCKED"


def test_outside_artwork_without_printed_udi_text_blocks(ds: Dataset) -> None:
    """The UDI must be printed in plain text as well as in the barcode."""
    lab = make(ds)
    gtin = lab.compiled.obligations["UDI_DI"].required_value
    doc = pymupdf.open(stream=outside_label(lab, us_lines(lab), OUTSIDE_HRI.format(gtin=gtin)))
    page = doc[0]
    for rect in page.search_for("(01)"):
        page.add_redact_annot(pymupdf.Rect(rect.x0, rect.y0, A5[0], rect.y1))
    page.apply_redactions(images=pymupdf.PDF_REDACT_IMAGE_NONE)
    pdf = doc.tobytes()
    report = run(ds, lab, pdf)
    assert "HRI_NOT_FOUND" in codes(report, "UDI_DI") and report.verdict == "BLOCKED"


# ---- files the checker cannot read ----


def image_only(pdf: bytes) -> bytes:
    """A 'scan': the label as a picture inside a PDF, with no text layer."""
    with pymupdf.open(stream=pdf) as src:
        page = src[0]
        png = page.get_pixmap(dpi=300).tobytes("png")
        rect = page.rect
    doc = pymupdf.open()
    doc.new_page(width=rect.width, height=rect.height).insert_image(rect, stream=png)
    return doc.tobytes()


def test_image_only_pdf_without_ocr_is_unknown_never_a_pass(ds: Dataset) -> None:
    lab = make(ds)
    report = run(ds, lab, image_only(lab.pdf), ocr=False, **supplied(lab))
    assert not report.text_layer and "NO_TEXT_LAYER" in codes(report)
    assert report.text_source == "none" and report.verdict == "REVIEW_REQUIRED"
    assert status(report, "RX_STATEMENT") == "UNKNOWN"
    # The barcode is read from pixels, so it is still checked.
    assert report.decoded is not None and report.decoded["elements"]["10"] == DEMO_PRODUCTION.lot
    assert not {"UDI_NOT_DECODED", "UDI_DI_MISMATCH"} & codes(report)


def test_ocr_confirms_text_on_a_scan_but_the_scan_still_goes_to_review(ds: Dataset) -> None:
    """FR-45 (fix 4): OCR reads a scan; what it confirms is FOUND, the page stays in review."""
    lab = make(ds)
    report = run(ds, lab, image_only(lab.pdf), **supplied(lab))
    assert report.text_source == "ocr" and report.as_dict()["text_source"] == "ocr"
    assert status(report, "RX_STATEMENT") == "FOUND"
    assert status(report, "MANUFACTURER_NAME") == "FOUND"
    assert report.verdict == "REVIEW_REQUIRED"  # never PASS from a scan


def test_ocr_never_passes_a_missing_element_and_never_blocks(ds: Dataset) -> None:
    """Fail-safe: text removed from a scan is UNKNOWN for review, not FOUND and not BLOCKED."""
    lab = make(ds)
    pdf = M.remove_element(lab.pdf, lab.rendered.layout, "RX_STATEMENT")
    report = run(ds, lab, image_only(pdf), **supplied(lab))
    assert report.text_source == "ocr"
    assert status(report, "RX_STATEMENT") == "UNKNOWN"
    assert "TEXT_UNKNOWN" in codes(report, "RX_STATEMENT")
    assert not {"TEXT_MISSING", "TEXT_MISMATCH"} & codes(report)
    assert report.verdict == "REVIEW_REQUIRED"


def test_a_text_layer_is_used_as_is_without_ocr(ds: Dataset) -> None:
    lab = make(ds)
    assert run(ds, lab, lab.pdf, **supplied(lab)).text_source == "text_layer"


def test_extra_pages_are_reported(ds: Dataset) -> None:
    lab = make(ds)
    doc = pymupdf.open(stream=lab.pdf)
    doc.new_page()
    report = run(ds, lab, doc.tobytes(), **supplied(lab))
    assert "MULTI_PAGE" in codes(report) and report.verdict == "REVIEW_REQUIRED"
    assert report.pages == 2


def test_unreadable_files_are_refused(ds: Dataset) -> None:
    lab = make(ds)
    doc = pymupdf.open(stream=lab.pdf)
    encrypted = doc.tobytes(
        encryption=pymupdf.PDF_ENCRYPT_AES_256, owner_pw="owner", user_pw="user"
    )
    for bad in (b"", b"not a pdf at all", b"%PDF-1.7\n garbage", encrypted):
        with pytest.raises(UploadError):
            run(ds, lab, bad)


# ---- the text matcher ----


def test_matcher_is_word_bounded_and_tolerates_line_breaks() -> None:
    assert locate("CE", ["DEVICE CODE"]).kind == "ABSENT"
    assert locate("CE", ["marked CE 0123"]).kind == "FOUND"
    assert locate("Do not re-use.", ["Single use only. Do not re- use."]).kind == "FOUND"
    assert locate("Single use only.", ["Single use", "x"]).kind == "ABSENT"
    assert locate("Single use only.", ["Single use only. x"]).kind == "FOUND"
    assert locate("Rx only", ["RX ONLY"]).kind == "CASE"
    near = locate("Sterilized using ethylene oxide", ["Sterilised using ethylene oxide gas"])
    assert near.kind == "NEAR" and near.actual == "Sterilised using ethylene oxide"
    assert locate("Rx only", ["Keep dry"]).kind == "ABSENT"
    assert locate("Stérilisé à l’oxyde", ["Stérilisé à l'oxyde d'éthylène"]).kind == "FOUND"
