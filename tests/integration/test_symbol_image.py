"""Wrong symbol image under the correct caption is caught from the pixels (review fix 2, ADR-022).

Before ADR-022 every symbol was drawn with the same placeholder mark, so only the caption could be
checked. Each symbol now has its own schematic pattern (vector shapes, no text) and the verifier
reads the pattern back from the rendered image (FR-40, FR-43 symbol part).
"""

import itertools

import pymupdf
import pytest

from labeltwin.authoring.symbols import symbol_pattern
from labeltwin.compiler.model import VariantContext
from labeltwin.evaluation import mutations as M
from labeltwin.rules.loader import Dataset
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


def test_library_symbols_have_distinct_patterns(ds: Dataset) -> None:
    """Any two library symbols differ in at least 3 of the 16 cells."""
    keys = [s.key for s in ds.library.symbols]
    assert all(symbol_pattern(k) for k in keys)
    for a, b in itertools.combinations(keys, 2):
        assert len(symbol_pattern(a) ^ symbol_pattern(b)) >= 3, (a, b)


def test_every_clean_variant_reads_its_symbols_back(ds: Dataset) -> None:
    """No false alarm: all 32 variants, every symbol pattern read back as drawn."""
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
