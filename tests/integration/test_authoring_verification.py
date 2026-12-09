"""Phase 3 exit tests: render -> verify, every fault detected (Demo C), layout never shrinks below
the minimum, deterministic artifacts (FR-30…FR-44)."""

from dataclasses import dataclass
from datetime import date
from typing import Any

import pytest

from labeltwin.authoring.render import LayoutBlocked, RenderedLabel, render_label
from labeltwin.authoring.slots import ProductionData, SlotPlan, resolve_slots
from labeltwin.compiler.changes import apply_change
from labeltwin.compiler.model import CompiledSet, RuleSet, VariantContext
from labeltwin.compiler.simulate import compile_variant
from labeltwin.domain.catalog import PhraseLibrary
from labeltwin.evaluation import mutations as M
from labeltwin.rules.loader import Dataset, load_dataset
from labeltwin.verification.verify import verify_label

ON = date(2026, 11, 25)
PROD = ProductionData()


@pytest.fixture(scope="module")
def ds() -> Dataset:
    return load_dataset()


def approved(library: PhraseLibrary) -> PhraseLibrary:
    """A copy of the library with every phrase approved: used ONLY to prove the clean path."""
    raw = library.model_dump(mode="json")
    for p in raw["phrases"]:
        for t in p["translations"].values():
            t.update(status="APPROVED_FOR_DEMO", reviewed_by="test fixture")
    return PhraseLibrary.model_validate(raw)


def drafted(library: PhraseLibrary) -> PhraseLibrary:
    """A copy with every phrase back in DRAFT: proves drafts are caught whatever the data says."""
    raw = library.model_dump(mode="json")
    for p in raw["phrases"]:
        for t in p["translations"].values():
            t.update(status="DRAFT_PENDING_REVIEW", reviewed_by=None, reviewer_kind="human")
    return PhraseLibrary.model_validate(raw)


@dataclass
class Case:
    ctx: VariantContext
    compiled: CompiledSet
    facts: dict[str, Any]
    plan: SlotPlan
    label: RenderedLabel


def make(
    ds: Dataset,
    sku: str,
    pack: str,
    market: str,
    lang: str,
    library: PhraseLibrary | None = None,
    family: Any = None,
) -> Case:
    fam = family or ds.family
    ctx = VariantContext(sku, pack, market, lang)
    compiled = compile_variant(fam, "C", ctx, RuleSet.active(ds.rules), ON)
    facts = fam.fact_view(sku, "C", pack)
    plan = resolve_slots(
        compiled,
        facts,
        library or ds.library,
        fam.sku(sku).catalog_no,
        ds.templates[pack].slot_order,
        PROD,
    )
    return Case(ctx, compiled, facts, plan, render_label(plan, ds.templates[pack]))


def verify(c: Case, pdf: bytes | None = None, expected_hash: str | None = None):  # type: ignore[no-untyped-def]
    return verify_label(
        pdf or c.label.pdf, c.plan, c.label.layout, c.compiled, c.facts, PROD, expected_hash
    )


VARIANTS = [
    ("CVC-7020-15-1L", "unit", "US", "en"),
    ("CVC-7020-20-3L", "shelf", "US", "en"),
    ("CVC-7020-15-3L", "unit", "EU", "de"),
    ("CVC-7020-20-1L", "shelf", "EU", "fr"),
]


@pytest.mark.parametrize("variant", VARIANTS, ids=lambda v: ":".join(v))
def test_clean_render_has_zero_blocking_findings_with_approved_phrases(
    ds: Dataset, variant: tuple[str, str, str, str]
) -> None:
    """Exit test: render -> verify on a clean variant, phrases approved -> no blocking finding."""
    c = make(ds, *variant, library=approved(ds.library))
    report = verify(c, expected_hash=c.label.artifact_hash)
    assert report.blocking() == [], [f.as_dict() for f in report.blocking()]
    assert report.verdict == "SELECTED_CHECKS_PASSED"  # never "compliant"
    assert report.decoded and report.decoded["elements"]["01"] == c.facts["approved_gtin"]


def test_draft_phrases_are_listed_as_blocking(ds: Dataset) -> None:
    """Exit test: with a draft library, every draft phrase is reported."""
    c = make(ds, "CVC-7020-15-3L", "unit", "EU", "de", library=drafted(ds.library))
    drafts = {f.element_key for f in verify(c).findings if f.check_id == "UNAPPROVED_PHRASE"}
    assert drafts == {"SINGLE_USE_STATEMENT", "STERILE_INDICATION"}


def test_barcode_carries_production_identifier(ds: Dataset) -> None:
    """801.40(b) / MDR 27(1)(a): the rendered UDI includes lot and expiry."""
    c = make(ds, "CVC-7020-15-1L", "unit", "US", "en")
    assert verify(c).decoded["elements"] == {  # type: ignore[index]
        "01": "00614141702015",
        "17": "281130",
        "10": "DEMO-LOT-001",
    }


@pytest.mark.parametrize(
    "fault,expected_check",
    [
        ("REMOVE_ELEMENT", "TEXT_MISSING_OR_ALTERED"),
        ("CORRUPT_GTIN", "UDI_INVALID"),
        ("WRONG_DI", "UDI_DI_MISMATCH"),
        ("DROP_PI", "UDI_PI_MISSING"),
        ("PLAIN_DATAMATRIX", "UDI_NOT_GS1"),
    ],
)
def test_every_artwork_fault_is_caught_by_content_checks(
    ds: Dataset, fault: str, expected_check: str
) -> None:
    """Demo C: faults injected AFTER rendering are blocked by content checks alone (no hash)."""
    c = make(ds, "CVC-7020-15-1L", "unit", "US", "en", library=approved(ds.library))
    hri = next(s.text for s in c.plan.slots if s.kind == "barcode")
    pdf = {
        "REMOVE_ELEMENT": lambda: M.remove_element(c.label.pdf, c.label.layout, "RX_STATEMENT"),
        "CORRUPT_GTIN": lambda: M.corrupt_gtin(c.label.pdf, c.label.layout, hri),
        "WRONG_DI": lambda: M.wrong_di(c.label.pdf, c.label.layout, hri, "00614141702039"),
        "DROP_PI": lambda: M.drop_pi(c.label.pdf, c.label.layout, hri),
        "PLAIN_DATAMATRIX": lambda: M.plain_datamatrix(c.label.pdf, c.label.layout, hri),
    }[fault]()
    report = verify(c, pdf=pdf)
    assert report.verdict == "BLOCKED"
    assert expected_check in {f.check_id for f in report.blocking()}


def test_swapped_file_is_caught(ds: Dataset) -> None:
    c = make(ds, "CVC-7020-15-1L", "unit", "US", "en", library=approved(ds.library))
    other = make(ds, "CVC-7020-20-3L", "unit", "US", "en", library=approved(ds.library))
    checks = {
        f.check_id
        for f in verify(c, pdf=other.label.pdf, expected_hash=c.label.artifact_hash).blocking()
    }
    assert {"ARTIFACT_HASH_MISMATCH", "UDI_DI_MISMATCH"} <= checks


@pytest.mark.parametrize("fault", ["UNKNOWN_FACT", "CONFLICT_FACT"])
def test_input_faults_block(ds: Dataset, fault: str) -> None:
    """Wrong data (not wrong artwork) is blocked too: UNKNOWN and CONFLICT never pass."""
    sku = "CVC-7020-15-1L"
    change = M.unknown_fact("rx_device", sku) if fault == "UNKNOWN_FACT" else M.conflict_fact(sku)
    family, _ = apply_change(ds.family, list(ds.rules), "C", change)
    c = make(ds, sku, "unit", "US", "en", library=approved(ds.library), family=family)
    checks = {f.check_id for f in verify(c).blocking()}
    assert ("UNRESOLVED_UNKNOWN" if fault == "UNKNOWN_FACT" else "UNRESOLVED_CONFLICT") in checks


def test_long_text_fits_at_or_above_minimum_or_blocks(ds: Dataset) -> None:
    """FR-31: never shrink below min_font_pt; too much text blocks instead."""
    raw = approved(ds.library).model_dump(mode="json")
    single = next(p for p in raw["phrases"] if p["key"] == "SINGLE_USE")
    template = ds.templates["unit"]

    single["translations"]["de"]["text"] = " ".join(["Nur zum Einmalgebrauch."] * 12)
    fits = make(ds, "CVC-7020-15-1L", "unit", "EU", "de", PhraseLibrary.model_validate(raw))
    assert template.min_font_pt <= fits.label.layout.font_size < template.max_font_pt
    assert verify(fits).blocking() == []

    single["translations"]["de"]["text"] = " ".join(["Nur zum Einmalgebrauch."] * 60)
    with pytest.raises(LayoutBlocked, match="minimum"):
        make(ds, "CVC-7020-15-1L", "unit", "EU", "de", PhraseLibrary.model_validate(raw))


def test_artifacts_are_deterministic(ds: Dataset) -> None:
    """I-8: identical inputs -> byte-identical PDF and preview (ReportLab invariant mode)."""
    a = make(ds, "CVC-7020-20-1L", "shelf", "EU", "fr")
    b = make(ds, "CVC-7020-20-1L", "shelf", "EU", "fr")
    assert a.label.artifact_hash == b.label.artifact_hash
    assert a.label.preview_hash == b.label.preview_hash


def test_german_and_french_glyphs_survive_readback(ds: Dataset) -> None:
    """The embedded font carries DE/FR characters, and the text layer reads them back exactly."""
    c = make(ds, "CVC-7020-20-1L", "shelf", "EU", "fr", library=approved(ds.library))
    import pymupdf

    with pymupdf.open(stream=c.label.pdf, filetype="pdf") as doc:
        text = doc[0].get_text()
    assert "Stérilisé à l'oxyde d'éthylène" in text and "À usage unique" in text


def test_symbol_captions_are_language_neutral(ds: Dataset) -> None:
    """Regression: English symbol meanings must not be printed on DE/FR labels. Since ADR-038 a
    symbol has text beside it only when that text is its value (here the lot)."""
    c = make(ds, "CVC-7020-15-1L", "unit", "EU", "fr")
    captions = {
        s.element_key: s.text for s in c.plan.slots if s.kind == "symbol" and not s.phrase_key
    }
    assert captions == {
        "CE_MARK": "",
        "DO_NOT_REUSE_SYMBOL": "",
        "LOT_NUMBER": "DEMO-LOT-001",
    }


def test_text_inside_another_element_never_stands_in_for_a_missing_one(ds: Dataset) -> None:
    """D-003 regression (Phase 7 held-out miss): removing LOT_NUMBER must BLOCK, even though the
    lot code is still printed inside the barcode's human-readable line."""
    c = make(ds, "CVC-7020-20-1L", "shelf", "EU", "fr", library=approved(ds.library))
    pdf = M.remove_element(c.label.pdf, c.label.layout, "LOT_NUMBER")
    report = verify(c, pdf=pdf)
    assert ("TEXT_MISSING_OR_ALTERED", "LOT_NUMBER") in {
        (f.check_id, f.element_key) for f in report.blocking()
    }
    assert report.verdict == "BLOCKED"


def test_text_moved_to_free_space_is_reported_as_misplaced(ds: Dataset) -> None:
    """The MISPLACED path still exists: the text printed outside every element's box."""
    import pymupdf

    c = make(ds, "CVC-7020-15-1L", "unit", "US", "en", library=approved(ds.library))
    slot = next(s for s in c.plan.slots if s.element_key == "RX_STATEMENT")
    pdf = M.remove_element(c.label.pdf, c.label.layout, "RX_STATEMENT")
    with pymupdf.open(stream=pdf, filetype="pdf") as doc:
        doc[0].insert_text((1.5, 4.0), slot.text, fontsize=3, fontname="helv")
        moved = doc.tobytes(garbage=3, deflate=True, no_new_id=True)
    findings = {(f.check_id, f.element_key, f.severity) for f in verify(c, pdf=moved).findings}
    assert ("TEXT_MISPLACED", "RX_STATEMENT", "review") in findings
