"""Compare the public impact API with independently specified IDs and actual label artwork.

Known misses D-004 and D-005 are ordinary regression assertions. Their controls must pass.
All API calls use the integration suite's isolated database and test user.
"""

from collections.abc import Iterator
from dataclasses import replace
from datetime import date
from pathlib import Path

import pymupdf
import pytest

from labeltwin.authoring.render import RenderedLabel
from labeltwin.compiler.changes import FactsChange, apply_change
from labeltwin.compiler.model import RuleSet, VariantContext
from labeltwin.domain.catalog import BaselineLabels, ProductFamily
from labeltwin.rules.loader import Dataset, cross_validate, load_dataset, load_yaml
from labeltwin.verification.barcode import decode_gs1_datamatrix
from labeltwin_api.services.labels import author
from tests.integration.conftest import Env

ON = date(2026, 11, 25)
FIXTURE = Path(__file__).resolve().parents[1] / "fixtures" / "wr83_rename"
CATHETERS = ("CVC-7020-15-1L", "CVC-7020-15-3L", "CVC-7020-20-1L", "CVC-7020-20-3L")


def label_ids(*skus: str) -> set[str]:
    # Fixed expectation from the product matrix, independent of engine enumeration or output.
    return {
        f"{sku}:{pack}:{market_language}"
        for sku in skus
        for pack in ("unit", "shelf")
        for market_language in ("US-en", "EU-en", "EU-de", "EU-fr")
    }


@pytest.fixture(scope="module")
def base_ds(request: pytest.FixtureRequest) -> Dataset:
    ds = load_dataset()
    if request.param == "WR-83":
        ds = replace(
            ds,
            family=ProductFamily.model_validate(load_yaml(FIXTURE / "family.yaml")),
            baseline=BaselineLabels.model_validate(load_yaml(FIXTURE / "baseline.yaml")),
        )
        assert cross_validate(ds) == []
    assert ds.family.product_id == request.param
    return ds


def artwork_pairs(
    ds: Dataset, change: FactsChange, all_ids: set[str]
) -> Iterator[tuple[VariantContext, RenderedLabel, RenderedLabel]]:
    # Render every variant, including those the impact API might omit.
    family, rules = apply_change(ds.family, ds.rules, ds.baseline.revision, change)
    before_rules, after_rules = RuleSet.active(ds.rules), RuleSet.active(rules)
    contexts = [VariantContext(**item) for item in ds.family.variant_contexts()]
    assert {ctx.variant_id for ctx in contexts} == all_ids
    for ctx in contexts:
        before = author(ds, ds.family, before_rules, ctx, ON)
        after = author(ds, family, after_rules, ctx, ON)
        assert before.rendered is not None, (ctx.variant_id, before.blocked_reason)
        assert after.rendered is not None, (ctx.variant_id, after.blocked_reason)
        yield ctx, before.rendered, after.rendered


def pdf_text(label: RenderedLabel) -> str:
    with pymupdf.open(stream=label.pdf, filetype="pdf") as doc:
        return " ".join(doc[0].get_text().split())


def check_api(
    env: Env, ds: Dataset, change: FactsChange, expected: set[str], all_ids: set[str]
) -> None:
    env.as_user("engineer")
    response = env.c.post(
        "/api/v1/changes/simulate",
        json={
            "product_id": ds.family.product_id,
            "effective_at": f"{ON.isoformat()}T00:00:00Z",
            "change": change.model_dump(mode="json"),
        },
    )
    assert response.status_code == 201, response.text
    body = response.json()
    affected = [row["variant_id"] for row in body["affected"]]
    unaffected = body["unaffected_variant_ids"]
    assert sorted(affected + unaffected) == sorted(all_ids)
    assert set(affected) == expected, (
        f"Expected {len(expected)} affected, API flagged {len(affected)}. "
        f"Missing: {sorted(expected - set(affected))}. "
        f"Unexpected: {sorted(set(affected) - expected)}."
    )


@pytest.mark.parametrize("base_ds", ["CVC-7020"], indirect=True)
@pytest.mark.parametrize("expiry", [False, True], ids=["remove-expiry", "same-expiry"])
def test_printed_expiry_impact(env: Env, base_ds: Dataset, expiry: bool) -> None:
    all_ids = label_ids(*CATHETERS)
    expected = set() if expiry else all_ids
    change = FactsChange(type="facts", skus="all", set={"has_expiration_date": expiry})
    changed = set()
    for ctx, before, after in artwork_pairs(base_ds, change, all_ids):
        old = decode_gs1_datamatrix(before.png).elements
        new = decode_gs1_datamatrix(after.png).elements
        assert old is not None and old.get("17") == "281130", ctx.variant_id
        assert new == (old if expiry else {k: v for k, v in old.items() if k != "17"})
        assert "(17)281130" in pdf_text(before).replace(" ", ""), ctx.variant_id
        assert ("(17)281130" in pdf_text(after).replace(" ", "")) == expiry, ctx.variant_id
        if before.pdf != after.pdf:
            changed.add(ctx.variant_id)
    assert changed == expected
    check_api(env, base_ds, change, expected, all_ids)


@pytest.mark.parametrize("base_ds", ["WR-83"], indirect=True)
@pytest.mark.parametrize(
    "long_name", ["FieldScale Long Measure", "FieldScale Long Ruler"], ids=["rename", "same-name"]
)
def test_printed_ruler_name_impact(env: Env, base_ds: Dataset, long_name: str) -> None:
    all_ids = label_ids("WR-83-S", "WR-83-L")
    expected = set() if long_name == "FieldScale Long Ruler" else label_ids("WR-83-L")
    change = FactsChange(type="facts", skus=["WR-83-L"], set={"device_name": long_name})
    changed = set()
    for ctx, before, after in artwork_pairs(base_ds, change, all_ids):
        if ctx.sku == "WR-83-L":
            old_header = "FieldScale Long Ruler | REF WR83L"
            new_header = f"{long_name} | REF WR83L"
        else:
            old_header = new_header = "FieldScale Short Ruler | REF WR83S"
        assert pdf_text(before).startswith(old_header), ctx.variant_id
        assert pdf_text(after).startswith(new_header), ctx.variant_id
        if before.pdf != after.pdf:
            changed.add(ctx.variant_id)
    assert changed == expected
    check_api(env, base_ds, change, expected, all_ids)
