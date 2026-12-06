"""Contract tests over the real demo data under data/ (Phase 1 exit tests)."""

import json
import shutil
from pathlib import Path

import pytest

from labeltwin.domain.gs1 import is_valid_gtin14
from labeltwin.domain.hashing import content_hash
from labeltwin.rules.loader import DATA_DIR, Dataset, DatasetError, cross_validate, load_dataset
from labeltwin.rules.schema import Outcome, run_fixtures


@pytest.fixture(scope="module")
def ds() -> Dataset:
    return load_dataset()


def test_dataset_is_consistent(ds: Dataset) -> None:
    """FR-15: every cross-file reference resolves."""
    assert cross_validate(ds) == []


def test_ten_starter_rules_five_per_market(ds: Dataset) -> None:
    by_market = [r.jurisdiction.value for r in ds.rules]
    assert len(ds.rules) == 10 and by_market.count("US") == 5 and by_market.count("EU") == 5


def test_every_rule_fixture_passes(ds: Dataset) -> None:
    failures = [(r.key, f.name, a) for r in ds.rules for f, a in run_fixtures(r) if a != f.expected]
    assert failures == []


def test_no_rule_claims_approval_it_has_not_earned(ds: Dataset) -> None:
    for r in ds.rules:
        if r.review.approved_by:
            assert r.source.is_verified, r.key


def test_every_active_rule_points_at_saved_official_text(ds: Dataset) -> None:
    """G0: every verified citation is backed by a hashed local excerpt (keys checked on load)."""
    for r in ds.rules:
        assert r.source.is_verified and r.source.evidence_ref, r.key
        assert r.source.evidence_ref.startswith("data/sources/"), r.key


def test_provisional_reviews_are_tracked_in_the_backlog(ds: Dataset) -> None:
    """ADR-015: while any approval is AI-provisional, backlog item H-1 must stay OPEN; once every
    rule has a human sign-off, H-1 may be closed (and must not claim more than that)."""
    backlog = (DATA_DIR.parent / "docs" / "humanisation-backlog.md").read_text("utf-8")
    h1 = next(line for line in backlog.splitlines() if line.startswith("| H-1 |"))
    if any(r.provisional for r in ds.rules):
        assert h1.rstrip().endswith("| OPEN |")
    else:
        assert all(r.review.reviewer_kind == "human" and r.review.approved_by for r in ds.rules)


def test_source_snapshots_hash_their_excerpts() -> None:
    for name in ("ecfr-21-801.json", "eu-mdr-2017-745.json", "fda-mr-guidance-2023.json"):
        doc = json.loads((DATA_DIR / "sources" / name).read_text("utf-8"))
        assert content_hash(doc["excerpts"]) == doc["excerpts_sha256"], name
        assert doc["provenance"] == "PUBLIC_VERIFIED_SOURCE" and doc["retrieved_at"], name


def test_guidance_rules_are_marked_demo(ds: Dataset) -> None:
    for r in ds.rules:
        if r.source.basis.value == "guidance":
            assert r.demo_only and "DEMO" in r.id, r.key


def test_variant_count_is_computed(ds: Dataset) -> None:
    """PROJECT.md §2.3: never hard-code variant counts."""
    skus = len(ds.family.skus)
    packs = len({p.level for s in ds.family.skus for p in s.pack_levels})
    langs = sum(len(m.languages) for m in ds.family.markets)
    assert len(ds.family.variant_contexts()) == skus * packs * langs


def test_all_gtins_valid(ds: Dataset) -> None:
    for sku in ds.family.skus:
        for p in sku.pack_levels:
            assert is_valid_gtin14(p.gtin), p.gtin


def test_gudid_snapshot_hash_matches_its_records() -> None:
    """FR-03: the stored public sample is exactly what its hash says."""
    snap = json.loads((DATA_DIR / "gudid_public_snapshots/cvc_sample.json").read_text("utf-8"))
    assert snap["provenance"] == "PUBLIC_VERIFIED_SOURCE"
    assert content_hash(snap["records"]) == snap["records_sha256"]


def test_revision_c_observations_all_agree(ds: Dataset) -> None:
    for sku in ds.family.skus:
        for key, fact in ds.family.resolved_facts(sku.id, "C").items():
            assert fact.resolution.value == "RESOLVED", (sku.id, key)


def test_baseline_has_its_documented_deliberate_imperfections(ds: Dataset) -> None:
    """ADR-012: the pre-existing gap and the orphan candidate the oracle will rely on."""
    (eu_shelf,) = ds.baseline.set_for("EU", "shelf", "de")
    (us_unit,) = ds.baseline.set_for("US", "unit", "en")
    assert "LOT_NUMBER" not in {e.key for e in eu_shelf.elements}
    tagline = next(e for e in us_unit.elements if e.key == "MARKETING_TAGLINE")
    assert tagline.justified_by == []


def test_demo_a_rule_outcomes_flip(ds: Dataset) -> None:
    """Demo A input check (rules only; the compiler arrives in Phase 2): MR Unsafe -> MR
    Conditional changes which US MR rules apply."""
    ctx = {"sku": "CVC-7020-15-1L", "market": "US", "pack_level": "unit", "language": "en"}
    facts = ds.family.fact_view("CVC-7020-15-1L", "C", "unit")

    def required(f: dict[str, object]) -> set[str]:
        return {
            o.element_key
            for r in ds.rules
            if r.jurisdiction.value == "US"
            for o in r.evaluate(f, ctx).obligations
        }

    before, after = required(facts), required({**facts, "mri_safety": "MR Conditional"})
    assert after - before == {"MR_CONDITIONAL_SYMBOL", "MR_CONDITIONS_STATEMENT"}
    assert before - after == {"MR_UNSAFE_SYMBOL"}


def test_udi_exception_routes_to_judgment_not_silence(ds: Dataset) -> None:
    rule = ds.rule("US-UDI-LABEL")
    ctx = {"market": "US", "pack_level": "unit", "language": "en"}
    out = rule.evaluate({"udi_exception_claimed": True, "approved_gtin": "00614141702015"}, ctx)
    assert out.outcome == Outcome.JUDGMENT_REQUIRED and out.obligations


def test_broken_reference_fails_loudly(tmp_path: Path) -> None:
    copy = tmp_path / "data"
    shutil.copytree(DATA_DIR, copy)
    f = copy / "curated_rules/rules/us-rx-only.yaml"
    f.write_text(
        f.read_text("utf-8").replace("required_phrase: RX_ONLY", "required_phrase: RX_ONLY_TYPO"),
        "utf-8",
    )
    with pytest.raises(DatasetError, match="unknown phrase RX_ONLY_TYPO"):
        load_dataset(copy)


def test_uncovered_variant_fails_loudly(tmp_path: Path) -> None:
    copy = tmp_path / "data"
    shutil.copytree(DATA_DIR, copy)
    f = copy / "baseline_labels/revision_c.yaml"
    f.write_text(
        f.read_text("utf-8").replace("languages: [en, de, fr]", "languages: [en, de]", 1), "utf-8"
    )
    with pytest.raises(DatasetError, match="covered by 0 label sets"):
        load_dataset(copy)
