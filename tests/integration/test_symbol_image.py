"""A wrong or damaged symbol picture is caught from the pixels (review fix 2, ADR-022, ADR-038).

Each symbol is drawn with vector shapes, never text, and the verifier compares the rendered image
with the expected drawing (FR-40, FR-43 symbol part). The text beside a symbol cannot vouch for it.
"""

import pymupdf
import pytest

from labeltwin.authoring.symbols import drawable, glyph, outline, symbol_size
from labeltwin.compiler.model import VariantContext
from labeltwin.evaluation import mutations as M
from labeltwin.rules.loader import Dataset
from labeltwin.verification.symbol_image import read_symbol
from labeltwin.verification.verify import verify_label
from tests.integration.test_authoring_verification import PROD, Case, approved, ds, make

__all__ = ["ds"]  # shared module-scoped dataset fixture

US_UNIT = ("CVC-7020-15-1L", "unit", "US", "en")
EU_UNIT = ("CVC-7020-15-3L", "unit", "EU", "de")


def words(pdf: bytes) -> list[str]:
    with pymupdf.open(stream=pdf, filetype="pdf") as doc:
        return [w[4] for w in doc[0].get_text("words")]


def symbol_slots(c: Case) -> list[tuple[str, str]]:
    return [(s.element_key, s.symbol_key) for s in c.plan.slots if s.symbol_key]


def checks(c: Case, pdf: bytes, known: list[str]) -> dict[str, list[dict[str, object]]]:
    out: dict[str, list[dict[str, object]]] = {}
    report = verify_label(
        pdf, c.plan, c.label.layout, c.compiled, c.facts, PROD, known_symbols=known
    )
    for f in report.findings:
        out.setdefault(f.check_id, []).append(f.as_dict())
    return out


def test_every_library_symbol_has_a_drawing(ds: Dataset) -> None:
    """A library symbol without a drawing would block drafting, so none may be missing."""
    assert {s.key for s in ds.library.symbols} == set(drawable())


def test_ce_mark_is_at_least_5_mm_high(ds: Dataset) -> None:
    """MDR Annex V, point 3."""
    c = make(ds, *EU_UNIT)
    box = next(p.symbol_bbox for p in c.label.layout.placed if p.element_key == "CE_MARK")
    assert box is not None and box[3] - box[1] >= 5 * 72 / 25.4 - 1e-6


def test_symbols_are_pictures_not_text(ds: Dataset) -> None:
    """The text layer holds no symbol names, letters or placeholders in brackets."""
    printed = words(make(ds, *EU_UNIT).label.pdf)
    assert not {"CE", "MD", "LOT", "EC", "REP"} & set(printed)
    assert not any(w.startswith("[") for w in printed)


@pytest.mark.parametrize("symbol", sorted(k for k in drawable() if len(glyph(k).shapes) > 1))
def test_a_symbol_with_any_part_missing_is_rejected(symbol: str) -> None:
    """E.g. the bar of a prohibition sign, or one letter: not averaged away by the rest."""
    w, h = symbol_size(symbol)
    box = (5.3, 5.7, 5.3 + w, 5.7 + h)
    parts = list(outline(symbol, box))
    for left_out in [None, *range(len(parts))]:
        with pymupdf.open() as doc:
            page = doc.new_page(width=w + 20, height=h + 20)
            for i, s in enumerate(parts):
                if i == left_out:
                    continue
                shape = page.new_shape()
                shape.draw_polyline([pymupdf.Point(*p) for p in s.points])
                shape.finish(
                    color=(0, 0, 0) if s.stroke else None,
                    fill=None if s.stroke else (0, 0, 0),
                    width=s.stroke or 0,
                    closePath=s.closed,
                    lineCap=1,
                    lineJoin=1,
                )
                shape.commit()
            assert read_symbol(page, symbol, box).matches is (left_out is None), left_out


def test_every_clean_variant_reads_its_symbols_back(ds: Dataset) -> None:
    """No false alarm: all 32 variants, every symbol read back as drawn."""
    lib = approved(ds.library)
    seen = 0
    for v in ds.family.variant_contexts():
        ctx = VariantContext(**v)
        c = make(ds, ctx.sku, ctx.pack_level, ctx.market, ctx.language, library=lib)
        got = checks(c, c.label.pdf, [])
        assert "SYMBOL_IMAGE_MISMATCH" not in got, (ctx.variant_id, got["SYMBOL_IMAGE_MISMATCH"])
        seen += len(symbol_slots(c))
    assert seen > 0


@pytest.mark.parametrize("variant", [US_UNIT, EU_UNIT], ids=lambda v: ":".join(v))
def test_wrong_image_with_correct_caption_is_blocked(
    ds: Dataset, variant: tuple[str, str, str, str]
) -> None:
    """The caption stays exactly as approved; only the picture is another symbol's."""
    c = make(ds, *variant, library=approved(ds.library))
    slots = symbol_slots(c)
    assert slots
    others = [s.key for s in ds.library.symbols]
    for element_key, right in slots:
        for wrong in others:
            if wrong == right:
                continue
            pdf = M.wrong_symbol_image(c.label.pdf, c.label.layout, element_key, wrong)
            assert words(pdf) == words(c.label.pdf)  # text layer untouched
            found = checks(c, pdf, others).get("SYMBOL_IMAGE_MISMATCH", [])
            assert [f["element_key"] for f in found] == [element_key], (element_key, wrong)
            assert found[0]["severity"] == "blocking"
            assert found[0]["expected"] == right and found[0]["actual"] == wrong


def test_blank_symbol_box_is_blocked(ds: Dataset) -> None:
    c = make(ds, *US_UNIT, library=approved(ds.library))
    element_key, right = symbol_slots(c)[0]
    pdf = M.wrong_symbol_image(c.label.pdf, c.label.layout, element_key, None)
    found = checks(c, pdf, [])["SYMBOL_IMAGE_MISMATCH"]
    assert found[0]["expected"] == right and found[0]["actual"] is None
