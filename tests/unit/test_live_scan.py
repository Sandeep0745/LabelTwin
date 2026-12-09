"""Live label scanner: simulated camera pictures of real artwork, correct and with known faults."""

import io
from dataclasses import replace
from datetime import date

import pytest
from PIL import Image

from labeltwin.authoring import render
from labeltwin.authoring.render import RenderedLabel, pdf_to_png, render_label
from labeltwin.authoring.slots import SlotPlan, plan_variant
from labeltwin.compiler.model import RuleSet, VariantContext
from labeltwin.compiler.simulate import compile_variant
from labeltwin.evaluation import mutations as M
from labeltwin.evaluation.photo import Pose, print_sheet, take
from labeltwin.rules.loader import Dataset, load_dataset
from labeltwin.verification import live_scan as L

POSES = [
    Pose(seed=1),
    Pose(920, yaw=18, pitch=-8, roll=-6, seed=2),
    Pose(880, yaw=-15, pitch=12, roll=9, seed=3),
    Pose(900, roll=180, seed=4),  # upside down
]


@pytest.fixture(scope="module")
def ds() -> Dataset:
    return load_dataset()


def _label(ds: Dataset, market: str, language: str) -> tuple[SlotPlan, RenderedLabel]:
    ctx = VariantContext("CVC-7020-15-3L", "unit", market, language)
    rev = ds.baseline.revision
    compiled = compile_variant(ds.family, rev, ctx, RuleSet.active(ds.rules), date(2026, 12, 8))
    plan = plan_variant(ds, ds.family, compiled, ds.family.fact_view(ctx.sku, rev, ctx.pack_level))
    return plan, render_label(plan, ds.templates[ctx.pack_level])


@pytest.fixture(scope="module")
def german(ds: Dataset) -> tuple[SlotPlan, RenderedLabel, L.Reference]:
    plan, label = _label(ds, "EU", "de")
    return plan, label, L.prepare(label.png, label.layout)


def _scan(png: bytes, pose: Pose, ref: L.Reference) -> L.Scan:
    return L.scan(L.read_frame(take(png, pose)[0]), ref)


def _states(s: L.Scan) -> dict[str, str]:
    return {e.key: e.state for e in s.elements}


@pytest.mark.parametrize("pose", POSES)
def test_correct_label_is_never_marked_wrong_and_is_in_place(
    german: tuple[SlotPlan, RenderedLabel, L.Reference], pose: Pose
) -> None:
    _, label, ref = german
    frame, corners = take(label.png, pose)
    s = L.scan(L.read_frame(frame), ref)
    assert s.step == "CHECKED" and s.codes == ref.codes and s.code_differences == ()
    states = list(_states(s).values())
    assert "DIFFERENT" not in states
    # A strongly tilted view may leave one part unclear (look again); a straight one may not.
    assert states.count("UNCLEAR") <= (1 if pose.yaw else 0)
    off = max(
        max(abs(a - b) for a, b in zip(seen, real, strict=True))
        for seen, real in zip(s.outline, corners.tolist(), strict=True)
    )
    assert off < 6  # pixels, in a picture 1280 pixels wide


@pytest.mark.parametrize("pose", POSES)
def test_missing_text_wrong_symbol_and_one_wrong_digit_are_marked(
    german: tuple[SlotPlan, RenderedLabel, L.Reference],
    ds: Dataset,
    pose: Pose,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    plan, label, ref = german
    missing = pdf_to_png(M.remove_element(label.pdf, label.layout, "SINGLE_USE_STATEMENT"))
    symbol = pdf_to_png(
        M.wrong_symbol_image(label.pdf, label.layout, "STERILE_INDICATION", "STERILE_R")
    )
    # One digit of the readable line differs; font, place and barcode are exactly the same.
    code = next(s for s in plan.slots if s.kind == "barcode")
    assert code.text and "LOT-001" in code.text
    other = replace(code, text=code.text.replace("LOT-001", "LOT-004"))
    slots = tuple(other if s is code else s for s in plan.slots)
    draw = render.render_gs1_datamatrix
    monkeypatch.setattr(render, "render_gs1_datamatrix", lambda _, **k: draw(code.text, **k))
    digit = render_label(replace(plan, slots=slots), ds.templates["unit"]).png
    for png, key in (
        (missing, "SINGLE_USE_STATEMENT"),
        (symbol, "STERILE_INDICATION"),
        (digit, L.PRINTED_CODE),
    ):
        s = _scan(png, pose, ref)
        assert s.step == "CHECKED" and s.code_differences == ()
        assert [k for k, v in _states(s).items() if v == "DIFFERENT"] == [key]


@pytest.mark.parametrize(("market", "language"), [("EU", "fr"), ("US", "en")])
def test_label_of_another_market_with_the_same_barcode_is_refused(
    german: tuple[SlotPlan, RenderedLabel, L.Reference], ds: Dataset, market: str, language: str
) -> None:
    """The barcode alone cannot tell them apart: both carry the same product number."""
    _, label = _label(ds, market, language)
    for pose in POSES:
        s = _scan(label.png, pose, german[2])
        assert s.code_differences == ()
        assert s.step == "OTHER_LABEL" or "DIFFERENT" in _states(s).values()


def test_a_poor_picture_is_unclear_and_never_a_pass(
    german: tuple[SlotPlan, RenderedLabel, L.Reference],
) -> None:
    _, label, ref = german
    soft = _states(_scan(label.png, Pose(640, blur=1.9, seed=5), ref))
    assert "DIFFERENT" not in soft.values() and soft.get(L.PRINTED_CODE) != "OK"
    # Half of the label is outside the picture: the parts that are cut off are not judged.
    whole = Image.open(io.BytesIO(take(label.png, Pose(seed=6))[0]))
    cut = L.scan(whole.crop((0, 0, 640, 720)), ref)
    assert _states(cut)["DEVICE_IDENTIFICATION"] == "UNCLEAR"
    assert "DIFFERENT" not in _states(cut).values()
    empty = L.scan(Image.new("L", (1280, 720), 90), ref)
    assert empty.step == "SEARCHING" and empty.elements == ()


def test_unusable_uploads_are_refused() -> None:
    for data in (b"not a picture", b"%PDF-1.7"):
        with pytest.raises(L.FrameError):
            L.read_frame(data)
    big = io.BytesIO()
    Image.new("L", (L.MAX_SIDE + 1, 10)).save(big, format="PNG")
    with pytest.raises(L.FrameError, match="larger"):
        L.read_frame(big.getvalue())


def test_print_sheet_keeps_the_real_size(
    german: tuple[SlotPlan, RenderedLabel, L.Reference],
) -> None:
    import pymupdf

    _, label, ref = german
    pdf = print_sheet([("Correct label", label.pdf)] * 4, "name")
    with pymupdf.open(stream=pdf, filetype="pdf") as doc:
        assert len(doc) == 2
        page = doc[0]
        frame = next(d["rect"] for d in page.get_drawings())
        assert frame.width == pytest.approx(label.layout.width - 2, abs=1)
        png = page.get_pixmap(dpi=300, clip=frame + (-1, -1, 1, 1)).tobytes("png")
    assert set(_states(_scan(png, POSES[0], ref)).values()) == {"OK"}
