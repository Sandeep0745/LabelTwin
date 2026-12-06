"""FR-46 (ADR-030): compare an APPROVED and a REVISED label PDF.

Written before the comparer. Every difference must be found from the two files alone and reported
in its category (text, layout, barcode, graphic); what cannot be compared (no text layer, a
different page size) is said, never silently treated as "no difference".
"""

import io
from collections.abc import Sequence

import pymupdf
import pytest
from PIL import Image

from labeltwin.authoring.barcode import render_gs1_datamatrix
from labeltwin.authoring.render import pdf_to_png
from labeltwin.evaluation import mutations as M
from labeltwin.rules.loader import Dataset, load_dataset
from labeltwin.verification.artwork_compare import (
    ArtworkChange,
    ComparisonReport,
    compare_artwork,
)
from labeltwin.verification.upload_check import UploadError
from tests.unit.test_upload_check import Label, make

HRI = "(01)00614141702015(17)281130(10)DEMO-LOT-001"
MM = 72 / 25.4


@pytest.fixture(scope="module")
def ds() -> Dataset:
    return load_dataset()


@pytest.fixture(scope="module")
def lab(ds: Dataset) -> Label:
    return make(ds)


def page(
    items: Sequence[tuple[str, float, float]],
    size: tuple[float, float] = (300, 200),
    hri: str | None = None,
    barcode_at: tuple[float, float] = (210, 110),
    pages: int = 1,
) -> bytes:
    """A small 'outside' artwork: text runs at (x, baseline y) in points, optional GS1 barcode."""
    doc = pymupdf.open()
    for n in range(pages):
        p = doc.new_page(width=size[0], height=size[1])
        if n:
            continue
        for text, x, y in items:
            p.insert_text((x, y), text, fontsize=10, fontname="helv")
        if hri:
            x, y = barcode_at
            p.insert_image(
                pymupdf.Rect(x, y, x + 60, y + 60), stream=render_gs1_datamatrix(hri).png
            )
    data: bytes = doc.tobytes()
    doc.close()
    return data


BASE = [("Sterile EO", 20, 30), ("Single use only", 20, 60), ("Rx only", 20, 90)]


def codes(report: ComparisonReport) -> list[str]:
    return [c.code for c in report.changes]


def only(report: ComparisonReport, code: str) -> ArtworkChange:
    found = [c for c in report.changes if c.code == code]
    assert len(found) == 1, [c.as_dict() for c in report.changes]
    return found[0]


# ---- no differences ----


def test_identical_files_have_no_differences(lab: Label) -> None:
    report = compare_artwork(lab.pdf, lab.pdf)
    assert report.verdict == "NO_DIFFERENCES_FOUND"
    assert report.changes == () and report.notes == ()
    assert report.text_compared and report.layout_compared


def test_same_content_in_a_different_file_has_no_differences(lab: Label) -> None:
    """Re-saved through another tool: different bytes (hash), same artwork."""
    with pymupdf.open(stream=lab.pdf, filetype="pdf") as doc:
        resaved = doc.tobytes(garbage=4, deflate=True)
    assert resaved != lab.pdf
    report = compare_artwork(lab.pdf, resaved)
    assert report.approved_sha256 != report.revised_sha256
    assert report.verdict == "NO_DIFFERENCES_FOUND", [c.as_dict() for c in report.changes]


def test_a_shift_within_tolerance_is_not_a_change() -> None:
    nudged = [(t, x + 0.3 * MM, y) for t, x, y in BASE]
    report = compare_artwork(page(BASE), page(nudged))
    assert report.verdict == "NO_DIFFERENCES_FOUND", [c.as_dict() for c in report.changes]


# ---- text changes ----


def test_changed_text_shows_both_versions(lab: Label) -> None:
    revised = M.replace_text(lab.pdf, lab.rendered.layout, "RX_STATEMENT", "Rx 0nly")
    report = compare_artwork(lab.pdf, revised)
    assert report.verdict == "DIFFERENCES_FOUND"
    c = only(report, "TEXT_CHANGED")
    assert c.category == "text" and "only" in (c.approved or "") and "0nly" in (c.revised or "")
    assert c.approved_box is not None and c.revised_box is not None
    assert not {x.category for x in report.changes} & {"barcode"}


def test_removed_text_is_reported_where_it_was(lab: Label) -> None:
    revised = M.remove_element(lab.pdf, lab.rendered.layout, "RX_STATEMENT")
    report = compare_artwork(lab.pdf, revised)
    c = only(report, "TEXT_REMOVED")
    assert c.approved == "Rx only" and c.revised is None
    assert c.approved_box is not None and c.revised_box is None
    rx = next(p for p in lab.rendered.layout.placed if p.element_key == "RX_STATEMENT")
    assert _overlaps(c.approved_box, rx.bbox)


def test_added_text_is_reported_where_it_is(lab: Label) -> None:
    approved = M.remove_element(lab.pdf, lab.rendered.layout, "RX_STATEMENT")
    report = compare_artwork(approved, lab.pdf)
    c = only(report, "TEXT_ADDED")
    assert c.revised == "Rx only" and c.approved is None and c.revised_box is not None


def test_capitalisation_only_change_says_so() -> None:
    revised = [(t.upper() if t == "Rx only" else t, x, y) for t, x, y in BASE]
    report = compare_artwork(page(BASE), page(revised))
    c = only(report, "TEXT_CHANGED")
    assert c.approved == "Rx only" and c.revised == "RX ONLY"
    assert "capitalisation" in c.message


# ---- layout shifts ----


def test_moved_text_reports_the_shift_in_mm() -> None:
    moved = [(t, x, y + 5 * MM) if t == "Rx only" else (t, x, y) for t, x, y in BASE]
    report = compare_artwork(page(BASE), page(moved))
    c = only(report, "TEXT_MOVED")
    assert c.category == "layout" and c.approved == c.revised == "Rx only"
    assert c.shift_mm == pytest.approx(5.0, abs=0.05)
    assert codes(report) == ["TEXT_MOVED"]


def test_a_line_moved_and_reset_in_another_font_is_one_move() -> None:
    """Found in the browser check: each word of a re-typeset line shifts by a different amount;
    the line must still be one move, not one per word."""
    doc = pymupdf.open()
    p = doc.new_page(width=300, height=200)
    p.insert_text((20, 30), "Sterile EO", fontsize=10, fontname="helv")
    p.insert_text(
        (20, 150), "Prototype - synthetic data - not for clinical use", fontsize=8, fontname="helv"
    )
    approved = doc.tobytes()
    doc = pymupdf.open()
    p = doc.new_page(width=300, height=200)
    p.insert_text((20, 30), "Sterile EO", fontsize=10, fontname="helv")
    p.insert_text(
        (20, 150 - 2 * MM),
        "Prototype - synthetic data - not for clinical use",
        fontsize=8,
        fontname="tiro",
    )
    report = compare_artwork(approved, doc.tobytes())
    c = only(report, "TEXT_MOVED")
    assert c.approved == "Prototype - synthetic data - not for clinical use"
    assert c.shift_mm == pytest.approx(2.0, abs=0.6)


def test_block_moved_elsewhere_in_reading_order_is_one_move_not_delete_and_add() -> None:
    moved = [("Sterile EO", 20, 30), ("Rx only", 20, 60), ("Single use only", 20, 90)]
    report = compare_artwork(page(BASE), page(moved))
    assert set(codes(report)) == {"TEXT_MOVED"}, [c.as_dict() for c in report.changes]
    assert {c.approved for c in report.changes} == {"Single use only", "Rx only"}


# ---- barcode changes ----


def test_barcode_change_names_the_application_identifier(lab: Label) -> None:
    gtin = lab.compiled.obligations["UDI_DI"].required_value
    other = "00614141702015"
    assert gtin != other
    revised = M.wrong_di(lab.pdf, lab.rendered.layout, lab.hri, other)
    report = compare_artwork(lab.pdf, revised)
    c = only(report, "BARCODE_CHANGED")
    assert c.category == "barcode" and c.ai == "01"
    assert c.approved == gtin and c.revised == other
    assert "graphic" not in {x.category for x in report.changes}  # not reported twice


def test_dropped_production_identifiers_are_reported(lab: Label) -> None:
    revised = M.drop_pi(lab.pdf, lab.rendered.layout, lab.hri)
    report = compare_artwork(lab.pdf, revised)
    changed = {c.ai: (c.approved, c.revised) for c in report.changes if c.code == "BARCODE_CHANGED"}
    assert set(changed) == {"10", "17"}
    assert all(new is None for _, new in changed.values())


def test_barcode_that_no_longer_decodes(lab: Label) -> None:
    revised = M.damage_barcode(lab.pdf, lab.rendered.layout)
    report = compare_artwork(lab.pdf, revised)
    assert "BARCODE_UNREADABLE" in codes(report)
    assert "graphic" not in {x.category for x in report.changes}


def test_barcode_no_longer_gs1(lab: Label) -> None:
    revised = M.plain_datamatrix(lab.pdf, lab.rendered.layout, lab.hri)
    report = compare_artwork(lab.pdf, revised)
    c = next(c for c in report.changes if c.code == "BARCODE_CHANGED" and c.ai is None)
    assert "GS1" in c.message


def test_barcode_added_and_moved() -> None:
    added = compare_artwork(page(BASE), page(BASE, hri=HRI))
    assert "BARCODE_ADDED" in codes(added)
    moved = compare_artwork(page(BASE, hri=HRI), page(BASE, hri=HRI, barcode_at=(210, 100)))
    c = only(moved, "BARCODE_MOVED")
    assert c.category == "layout" and c.shift_mm == pytest.approx(10 / MM, abs=0.3)


# ---- graphic changes ----


def test_swapped_symbol_picture_is_a_graphic_change(lab: Label) -> None:
    sym = next(p for p in lab.rendered.layout.placed if p.kind == "symbol")
    revised = M.wrong_symbol_image(lab.pdf, lab.rendered.layout, sym.element_key, None)
    report = compare_artwork(lab.pdf, revised)
    assert {c.category for c in report.changes} == {"graphic"}, [
        c.as_dict() for c in report.changes
    ]
    assert any(_overlaps(c.revised_box, sym.bbox) for c in report.changes)


# ---- what cannot be compared ----


def test_different_page_size_compares_text_and_barcode_only() -> None:
    report = compare_artwork(page(BASE), page(BASE, size=(320, 200)))
    assert not report.layout_compared and report.text_compared
    assert [n.code for n in report.notes] == ["PAGE_SIZE_DIFFERS"]
    assert report.verdict == "INCOMPLETE"
    assert report.changes == ()
    changed = compare_artwork(page(BASE), page(BASE[:2], size=(320, 200)))
    assert codes(changed) == ["TEXT_REMOVED"] and changed.verdict == "DIFFERENCES_FOUND"


def test_no_text_layer_is_said_never_a_silent_pass(lab: Label) -> None:
    scan = pymupdf.open()
    r = pymupdf.open(stream=lab.pdf, filetype="pdf")[0].rect
    scan.new_page(width=r.width, height=r.height).insert_image(r, stream=pdf_to_png(lab.pdf))
    report = compare_artwork(lab.pdf, scan.tobytes())
    assert not report.text_compared
    assert "NO_TEXT_LAYER" in [n.code for n in report.notes]
    assert report.verdict != "NO_DIFFERENCES_FOUND"


def test_only_page_one_is_compared() -> None:
    report = compare_artwork(page(BASE), page(BASE, pages=2))
    assert [n.code for n in report.notes] == ["MULTI_PAGE"]


def test_not_a_pdf_is_refused() -> None:
    with pytest.raises(UploadError):
        compare_artwork(b"not a pdf", page(BASE))


# ---- output ----


def test_overlays_are_pngs_of_each_page_and_report_is_deterministic(lab: Label) -> None:
    revised = M.replace_text(lab.pdf, lab.rendered.layout, "RX_STATEMENT", "Rx 0nly")
    a, b = compare_artwork(lab.pdf, revised), compare_artwork(lab.pdf, revised)
    assert a.as_dict() == b.as_dict()
    for png in (a.approved_overlay_png, a.revised_overlay_png):
        img = Image.open(io.BytesIO(png))
        assert img.format == "PNG" and img.width > 100
    d = a.as_dict()
    assert d["verdict"] == "DIFFERENCES_FOUND" and d["counts"]["text"] >= 1
    assert d["comparer_version"].startswith("artwork-compare-")
    assert "png" not in str(sorted(d))  # images travel separately from the report


def _overlaps(
    a: tuple[float, float, float, float] | None, b: tuple[float, float, float, float]
) -> bool:
    return a is not None and a[0] < b[2] and b[0] < a[2] and a[1] < b[3] and b[1] < a[3]
