"""Scorecard phase 5 (ADR-055): impact analysis on a cloned family stays exact."""

import sys
from datetime import date

from labeltwin.compiler.changes import parse_change
from labeltwin.compiler.simulate import simulate_change
from labeltwin.rules.loader import load_dataset
from labeltwin_api.config import REPO_ROOT

sys.path.insert(0, str(REPO_ROOT / "scripts"))
import scale_benchmark as sb  # noqa: E402

DS = load_dataset()
DEMO_A = parse_change({"type": "facts", "skus": "all", "set": {"mri_safety": "MR Conditional"}})


def test_clones_are_new_skus_with_new_valid_gtins() -> None:
    big = sb.scaled(DS, 3)
    gtins = [p.gtin for s in big.family.skus for p in s.pack_levels]
    assert len(big.family.skus) == 12 and len(set(gtins)) == len(gtins)
    assert len(big.family.variant_contexts()) == 3 * len(DS.family.variant_contexts())


def test_affected_labels_grow_exactly_with_the_family() -> None:
    one = len(simulate_change(DS, DEMO_A, date(2026, 11, 25)).as_dict()["affected"])
    three = simulate_change(sb.scaled(DS, 3), DEMO_A, date(2026, 11, 25)).as_dict()["affected"]
    assert len(three) == 3 * one
    assert {v["variant_id"].split(":", 1)[1] for v in three} == {
        v["variant_id"].split(":", 1)[1]
        for v in simulate_change(DS, DEMO_A, date(2026, 11, 25)).as_dict()["affected"]
    }


def test_lookups_use_the_index_not_a_scan() -> None:
    family = sb.scaled(DS, 2).family
    first = family.skus[5]
    assert family.sku(first.id) is first
    assert family._sku_index is not None and len(family._sku_index) == len(family.skus)
