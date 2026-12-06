"""Regression for the FieldScale WR-83 proof review (23 Nov 2026, ADR-026).

Reviewers held both German unit-pouch proofs of a short wound ruler: the header printed the
catheter template ('None Fr', 'None cm', 'None-lumen') and proof Y also showed the do-not-reuse
picture beside the lot code. LabelTwin passed the header (SELECTED_CHECKS_PASSED). The family
below is a SYNTHETIC test-only stand-in for WR-83 (the real files are not in the repository).
"""

import dataclasses

import pytest

from labeltwin.authoring.render import render_label
from labeltwin.authoring.slots import DEFAULT_HEADER, ProductionData, resolve_slots
from labeltwin.compiler.model import RuleSet, VariantContext
from labeltwin.compiler.simulate import compile_variant
from labeltwin.domain.catalog import ProductFamily
from labeltwin.evaluation import mutations as M
from labeltwin.rules.loader import Dataset, load_dataset
from labeltwin.verification.verify import verify_label
from tests.integration.test_authoring_verification import ON, approved

PROD = ProductionData()
SKU = "CVC-7020-15-1L"  # reused SKU id; facts below make it a ruler
CTX = VariantContext(SKU, "unit", "EU", "de")
RULER_HEADER = "{device_name} · {length_cm} cm · REF {catalog_no}"


@pytest.fixture(scope="module")
def ds() -> Dataset:
    return load_dataset()


def ruler(ds: Dataset, header: str | None) -> ProductFamily:
    raw = ds.family.model_dump(mode="json")
    raw["product_id"], raw["family"] = "WR-83", "FieldScale WR-83 short wound ruler (TEST ONLY)"
    raw["family_facts"]["device_name"] = "FieldScale WR-83 ruler"
    raw["family_facts"].pop("french_size")
    raw["observations"] = [o for o in raw["observations"] if o["field_key"] != "lumen_count"]
    if header is not None:
        raw["label_header"] = header
    return ProductFamily.model_validate(raw)


def plan_for(ds: Dataset, fam: ProductFamily, template: str):  # type: ignore[no-untyped-def]
    compiled = compile_variant(fam, "C", CTX, RuleSet.active(ds.rules), ON)
    facts = fam.fact_view(SKU, "C", "unit")
    plan = resolve_slots(
        compiled,
        facts,
        approved(ds.library),
        fam.sku(SKU).catalog_no,
        ds.templates["unit"].slot_order,
        PROD,
        header_template=template,
    )
    return compiled, facts, plan


def blocking(ds: Dataset, compiled, facts, plan, pdf: bytes | None = None) -> set[str]:  # type: ignore[no-untyped-def]
    label = render_label(plan, ds.templates["unit"])
    report = verify_label(
        pdf or label.pdf,
        plan,
        label.layout,
        compiled,
        facts,
        PROD,
        None,
        known_symbols=[s.key for s in ds.library.symbols],
    )
    return {f.check_id for f in report.blocking()}


def test_catheter_header_is_refused_for_a_ruler(ds: Dataset) -> None:
    """Drafting never prints 'None': a header field without a value blocks authoring."""
    fam = ruler(ds, header=None)
    _, _, plan = plan_for(ds, fam, fam.header_template)
    assert fam.header_template == DEFAULT_HEADER
    keys = [k for k, _ in plan.issues]
    assert "DEVICE_IDENTIFICATION" in keys
    assert any("french_size" in m and "lumen_count" in m for k, m in plan.issues)


def test_proofs_x_and_y_are_held(ds: Dataset) -> None:
    """Proof X: header with missing values. Proof Y: same header + do-not-reuse picture at LOT."""
    fam = ruler(ds, header=RULER_HEADER)
    compiled, facts, good = plan_for(ds, fam, fam.header_template)
    bad_header = "FieldScale WR-83 ruler · None Fr · None cm · None-lumen · REF CVC7020-15-1L"
    proof_plan = dataclasses.replace(
        good,
        slots=tuple(
            dataclasses.replace(s, text=bad_header)
            if s.element_key == "DEVICE_IDENTIFICATION"
            else s
            for s in good.slots
        ),
    )
    proof_x = render_label(proof_plan, ds.templates["unit"])
    x = blocking(ds, compiled, facts, good, proof_x.pdf)
    assert "HEADER_MISSING_VALUE" in x, x
    proof_y = M.wrong_symbol_image(proof_x.pdf, proof_x.layout, "LOT_NUMBER", "DO_NOT_REUSE")
    y = blocking(ds, compiled, facts, good, proof_y)
    assert {"HEADER_MISSING_VALUE", "SYMBOL_IMAGE_MISMATCH"} <= y, y


def test_ruler_with_its_own_header_passes(ds: Dataset) -> None:
    fam = ruler(ds, header=RULER_HEADER)
    compiled, facts, plan = plan_for(ds, fam, fam.header_template)
    assert plan.issues == ()
    header = next(s.text for s in plan.slots if s.element_key == "DEVICE_IDENTIFICATION")
    assert header == "FieldScale WR-83 ruler · 15 cm · REF CVC7020-15-1L"
    assert blocking(ds, compiled, facts, plan) == set()


def test_catheter_header_unchanged(ds: Dataset) -> None:
    """The CVC family keeps today's header, so its artwork (and the benchmark) do not change."""
    assert ds.family.header_template == DEFAULT_HEADER
    compiled, facts, plan = plan_for(ds, ds.family, ds.family.header_template)
    header = next(s.text for s in plan.slots if s.element_key == "DEVICE_IDENTIFICATION")
    assert header == "CentraLine Demo CVC · 7 Fr · 15 cm · 1-lumen · REF CVC7020-15-1L"


def test_header_template_names_only_known_facts(ds: Dataset) -> None:
    with pytest.raises(ValueError, match="label_header"):
        ruler(ds, header="{device_name} · {colour}")
