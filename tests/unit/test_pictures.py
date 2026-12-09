"""FR-79 (ADR-049): pictures (PNG, JPEG, photos) in the upload check and the artwork comparison.

Every case is a real label with one known change, saved as a picture or photographed at an angle by
the simulated camera. A picture may confirm or show a difference; it never passes by itself.
"""

import io
from collections.abc import Callable
from datetime import date

import pytest
from PIL import Image, ImageDraw

from labeltwin.authoring.render import RenderedLabel, pdf_to_png, render_label
from labeltwin.authoring.slots import SlotPlan, plan_variant
from labeltwin.compiler.model import CompiledSet, RuleSet, VariantContext
from labeltwin.compiler.simulate import compile_variant
from labeltwin.evaluation import mutations as M
from labeltwin.evaluation.photo import Pose, take
from labeltwin.rules.loader import Dataset, load_dataset
from labeltwin.verification.artwork_compare import ComparisonReport, compare_artwork
from labeltwin.verification.picture import open_picture
from labeltwin.verification.picture_check import Shown, check_picture
from labeltwin.verification.picture_compare import compare_files
from labeltwin.verification.upload_check import UploadError, UploadReport

Label = tuple[SlotPlan, CompiledSet, dict[str, object], RenderedLabel]


def _jpeg(png: bytes, width: int | None = None) -> bytes:
    image = Image.open(io.BytesIO(png)).convert("RGB")
    if width:
        image = image.resize((width, image.height * width // image.width))
    buf = io.BytesIO()
    image.save(buf, format="JPEG", quality=80)
    return buf.getvalue()


def _png(image: Image.Image) -> bytes:
    buf = io.BytesIO()
    image.save(buf, format="PNG")
    return buf.getvalue()


def _tilted(png: bytes) -> bytes:
    return take(png, Pose(1060, yaw=12, pitch=-7, roll=-6, seed=2), (1600, 900))[0]


def _sideways(png: bytes) -> bytes:
    return take(png, Pose(1300, yaw=4, roll=91, seed=2), (1600, 1600))[0]


FORMS: list[Callable[[bytes], bytes]] = [
    lambda p: p,
    lambda p: _jpeg(p, 591),  # 150 dpi
    _tilted,
    _sideways,
]


@pytest.fixture(scope="module")
def ds() -> Dataset:
    return load_dataset()


def _make(ds: Dataset, market: str, language: str) -> Label:
    ctx = VariantContext("CVC-7020-15-3L", "unit", market, language)
    rev = ds.baseline.revision
    compiled = compile_variant(ds.family, rev, ctx, RuleSet.active(ds.rules), date(2026, 12, 8))
    facts = dict(ds.family.fact_view(ctx.sku, rev, ctx.pack_level))
    plan = plan_variant(ds, ds.family, compiled, facts)
    return plan, compiled, facts, render_label(plan, ds.templates["unit"])


@pytest.fixture(scope="module")
def german(ds: Dataset) -> Label:
    return _make(ds, "EU", "de")


@pytest.fixture(scope="module")
def english(ds: Dataset) -> Label:
    return _make(ds, "US", "en")


def _hri(label: Label) -> str:
    return next(s.text for s in label[0].slots if s.kind == "barcode")


def _check(ds: Dataset, label: Label, data: bytes) -> tuple[UploadReport, Shown]:
    plan, compiled, facts, art = label
    return check_picture(data, plan, compiled, facts, lambda lot, expires: art, library=ds.library)


def _bad(report: UploadReport) -> dict[str, str]:
    return {e.element_key: e.status for e in report.elements if e.status != "FOUND"}


# ---- upload check ----


@pytest.mark.parametrize("form", FORMS)
@pytest.mark.parametrize("name", ["german", "english"])
def test_correct_label_is_confirmed_part_by_part_but_never_passes(
    ds: Dataset, request: pytest.FixtureRequest, name: str, form: Callable[[bytes], bytes]
) -> None:
    label: Label = request.getfixturevalue(name)
    report, shown = _check(ds, label, form(label[3].png))
    assert _bad(report) == {}
    assert report.verdict == "REVIEW_REQUIRED"  # a person confirms a picture
    assert "PICTURE_UPLOADED" in {f.check_id for f in report.findings}
    assert {m.element_key for m in shown.marks} == {e.element_key for e in report.elements}
    page = Image.open(io.BytesIO(shown.page_png))
    assert page.width / page.height == pytest.approx(
        label[3].layout.width / label[3].layout.height, rel=0.01
    )


@pytest.mark.parametrize("form", FORMS)
def test_each_fault_is_named_and_nothing_else(
    ds: Dataset, german: Label, form: Callable[[bytes], bytes]
) -> None:
    art, hri = german[3], _hri(german)
    cases = {
        "CE_NOTIFIED_BODY_ID": M.remove_element(art.pdf, art.layout, "CE_NOTIFIED_BODY_ID"),
        "STERILE_INDICATION": M.wrong_symbol_image(
            art.pdf, art.layout, "STERILE_INDICATION", "STERILE_R"
        ),
        "UDI_DI": M.alter_hri(art.pdf, art.layout, hri, "DEMO-LOT-004"),
    }
    for key, pdf in cases.items():
        report, _ = _check(ds, german, form(pdf_to_png(pdf)))
        bad = _bad(report)
        assert bad.pop(key) == "MISMATCH", key
        assert "MISMATCH" not in bad.values() and "MISSING" not in bad.values()
        assert report.verdict == "REVIEW_REQUIRED"  # print in a picture never blocks


def test_wrong_product_number_blocks_also_in_a_photo(ds: Dataset, english: Label) -> None:
    art = english[3]
    other = M.wrong_di(art.pdf, art.layout, _hri(english), "10614141702050")
    report, _ = _check(ds, english, _tilted(pdf_to_png(other)))
    assert report.verdict == "BLOCKED" and _bad(report) == {"UDI_DI": "MISMATCH"}


def test_other_layout_is_only_read_never_called_different(
    ds: Dataset, german: Label, english: Label
) -> None:
    """The English label checked as the German one: same barcode, other text."""
    report, _ = _check(ds, german, english[3].png)
    assert "PICTURE_DIFFERS" not in {f.check_id for f in report.findings}
    assert _bad(report)["STERILE_INDICATION"] == "UNKNOWN"


def test_photo_of_another_layout_is_shown_as_it_is(
    ds: Dataset, german: Label, english: Label
) -> None:
    """Never bent to fit a label it does not show; no marks at meaningless places."""
    photo = _tilted(german[3].png)
    _, shown = _check(ds, english, photo)
    assert shown.marks == ()
    assert Image.open(io.BytesIO(shown.page_png)).width > 1.7 * 720  # still the whole 16:9 photo
    report = compare_files(english[3].pdf, photo)
    assert "NOT_ALIGNED" in {n.code for n in report.notes} and not report.layout_compared


def test_unusable_pictures_are_refused(ds: Dataset, english: Label) -> None:
    tiny = _png(Image.new("RGB", (100, 100), "white"))
    for data in (b"\x89PNG\r\n\x1a\nbroken", b"\xff\xd8\xffbroken", tiny):
        with pytest.raises(UploadError):
            _check(ds, english, data)
        with pytest.raises(UploadError):
            compare_files(english[3].pdf, data)


def test_phone_orientation_and_transparency() -> None:
    image = Image.new("RGB", (400, 300), "white")
    exif = Image.Exif()
    exif[0x0112] = 6  # the phone was held upright
    buf = io.BytesIO()
    image.save(buf, format="JPEG", exif=exif)
    assert open_picture(buf.getvalue()).size == (300, 400)
    clear = open_picture(_png(Image.new("RGBA", (300, 300), (0, 0, 0, 0))))
    assert clear.getpixel((10, 10)) == (255, 255, 255)


# ---- comparison ----


def _seen(report: ComparisonReport) -> list[tuple[str, str | None, str | None]]:
    return [(c.code, c.approved, c.revised) for c in report.changes]


@pytest.mark.parametrize("form", FORMS)
@pytest.mark.parametrize("name", ["german", "english"])
def test_unchanged_label_has_no_differences_but_is_incomplete(
    request: pytest.FixtureRequest, name: str, form: Callable[[bytes], bytes]
) -> None:
    label: Label = request.getfixturevalue(name)
    report = compare_files(label[3].pdf, form(label[3].png))
    assert _seen(report) == []
    assert report.verdict == "INCOMPLETE" and report.notes[0].code == "PICTURE_COMPARED"
    assert report.approved_page_mm == report.revised_page_mm


@pytest.mark.parametrize("form", FORMS)
def test_each_change_is_one_entry(german: Label, form: Callable[[bytes], bytes]) -> None:
    art, hri = german[3], _hri(german)

    def changes(pdf: bytes) -> list[tuple[str, str | None, str | None]]:
        return _seen(compare_files(art.pdf, form(pdf_to_png(pdf))))

    assert changes(M.remove_element(art.pdf, art.layout, "CE_NOTIFIED_BODY_ID")) == [
        ("TEXT_REMOVED", "NB-DEMO-0000", None)
    ]
    assert changes(M.alter_hri(art.pdf, art.layout, hri, "DEMO-LOT-004")) == [
        ("TEXT_CHANGED", "(10)DEMO-LOT-001", "(10)DEMO-LOT-004")
    ]
    symbol = M.wrong_symbol_image(art.pdf, art.layout, "STERILE_INDICATION", "STERILE_R")
    assert changes(symbol) == [("GRAPHIC_CHANGED", None, None)]
    product = M.wrong_di(art.pdf, art.layout, hri, "10614141702050")
    assert [c[0] for c in changes(product)] == ["BARCODE_CHANGED"]


def test_moved_text_in_a_picture(english: Label) -> None:
    art = english[3]
    image = Image.open(io.BytesIO(art.png)).convert("RGB")
    place = next(p for p in art.layout.placed if p.element_key == "MANUFACTURER_NAME").bbox
    box = tuple(int(v * 300 / 72) for v in place)
    assert len(box) == 4
    piece = image.crop(box)
    ImageDraw.Draw(image).rectangle(box, fill="white")
    image.paste(piece, (box[0] + 47, box[1]))  # 4 mm
    report = compare_files(art.pdf, _jpeg(_png(image)))
    assert [c.code for c in report.changes] == ["TEXT_MOVED"]
    assert report.changes[0].shift_mm == pytest.approx(4.0, abs=0.3)


def test_approved_side_can_be_the_picture(english: Label) -> None:
    art = english[3]
    other = M.alter_hri(art.pdf, art.layout, _hri(english), "DEMO-LOT-004")
    assert _seen(compare_files(_tilted(art.png), other)) == [
        ("TEXT_CHANGED", "(10)DEMO-LOT-001", "(10)DEMO-LOT-004")
    ]
    assert _seen(compare_files(art.png, art.png)) == []


def test_pages_that_cannot_be_laid_together_say_so(english: Label) -> None:
    report = compare_files(english[3].pdf, _png(Image.new("RGB", (900, 900), "white")))
    assert "NOT_ALIGNED" in {n.code for n in report.notes} and not report.text_compared
    assert [c.code for c in report.changes] == ["BARCODE_UNREADABLE"]


def test_two_pdfs_are_compared_exactly_as_before(english: Label) -> None:
    art = english[3]
    other = M.remove_element(art.pdf, art.layout, "RX_STATEMENT")
    assert compare_files(art.pdf, other) == compare_artwork(art.pdf, other)
