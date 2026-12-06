"""The answer key is well-formed and unchanged since it was frozen (benchmark.md §2, ADR-015).

These tests never run the compiler: they only check the oracle's own structure and its freeze hash.
Changing the oracle requires a NEW version file and a new freeze record, never an in-place edit.
"""

import json
from typing import Any

import pytest
import yaml

from labeltwin.domain.hashing import bytes_hash
from labeltwin.rules.loader import DATA_DIR, Dataset, load_dataset

ORACLE = DATA_DIR / "oracle_manifests" / "change_events_v1.yaml"
FROZEN = DATA_DIR / "oracle_manifests" / "FROZEN.json"
CLASSES = {
    "UNMET",
    "ORPHAN_REVIEW",
    "VALUE_DRIFT",
    "JUSTIFICATION_DRIFT",
    "UNKNOWN",
    "JUDGMENT_REQUIRED",
    "CONFLICT",
}
DELTAS = {"created", "retired", "value_changed", "justification_changed"}


@pytest.fixture(scope="module")
def oracle() -> dict[str, Any]:
    with ORACLE.open(encoding="utf-8") as fh:
        data: dict[str, Any] = yaml.safe_load(fh)
    return data


@pytest.fixture(scope="module")
def ds() -> Dataset:
    return load_dataset()


def test_oracle_is_unchanged_since_freeze() -> None:
    frozen = json.loads(FROZEN.read_text(encoding="utf-8"))
    entry = frozen["change_events_v1.yaml"]
    assert bytes_hash(ORACLE.read_bytes()) == entry["sha256"], (
        "the frozen answer key was edited; create change_events_v2.yaml instead"
    )


def test_split_sizes_meet_p0_minimum(oracle: dict[str, Any]) -> None:
    """P0 needs >=20 change events with independent expected effects (benchmark.md §4)."""
    splits = [e["split"] for e in oracle["events"]]
    assert len(splits) >= 20 and splits.count("heldout") >= 20 - 2
    assert set(splits) <= {"demo", "dev", "heldout"}
    ids = [e["id"] for e in oracle["events"]]
    assert len(ids) == len(set(ids))


def test_every_reference_is_valid(oracle: dict[str, Any], ds: Dataset) -> None:
    element_keys = {o.element_key for r in ds.rules for o in r.obligations}
    element_keys |= {el.key for s in ds.baseline.label_sets for el in s.elements}
    rule_keys = {r.key for r in ds.rules}
    skus = {s.id for s in ds.family.skus}
    facts = set(ds.family.fact_vocabulary)
    problems = []
    for block in [
        *oracle["baseline_closure"],
        *[x for e in oracle["events"] for x in e["expected"]],
    ]:
        sel = block["select"]
        if sel["market"] not in {"US", "EU"} or not set(sel["pack_levels"]) <= {"unit", "shelf"}:
            problems.append(f"bad selector {sel}")
        if not set(sel.get("skus", [])) <= skus:
            problems.append(f"unknown sku in {sel}")
        closure = block.get("closure", block.get("closure_after", {}))
        for cls, keys in closure.items():
            if cls not in CLASSES:
                problems.append(f"unknown class {cls}")
            for k in keys:
                ok = (
                    k in rule_keys
                    if cls == "UNKNOWN"
                    else k in facts | element_keys
                    if cls == "CONFLICT"
                    else k in element_keys
                )
                if not ok:
                    problems.append(f"{cls}: unknown key {k}")
        for delta in DELTAS & set(block):
            problems += [
                f"{delta}: unknown element {k}" for k in block[delta] if k not in element_keys
            ]
    assert problems == []


def test_change_specs_reference_known_things(oracle: dict[str, Any], ds: Dataset) -> None:
    facts = set(ds.family.fact_vocabulary)
    rule_ids = {r.id for r in ds.rules}
    for e in oracle["events"]:
        c = e["change"]
        if c["type"] == "facts":
            assert set(c["set"]) <= facts, e["id"]
        elif c["type"] == "rule_version":
            assert c["rule_id"] in rule_ids, e["id"]
        elif c["type"] == "observations":
            assert c["field_key"] in facts, e["id"]
        else:
            assert c["type"] == "pack_gtin", e["id"]


DEMO_B = DATA_DIR / "oracle_manifests" / "scenario_demo_b.yaml"


def test_demo_b_key_is_unchanged_since_freeze() -> None:
    """Second scenario (Phase 5): frozen by hash and git commit before any run."""
    entry = json.loads(FROZEN.read_text(encoding="utf-8"))["scenario_demo_b.yaml"]
    assert bytes_hash(DEMO_B.read_bytes()) == entry["sha256"], (
        "the frozen Demo B key was edited; create a new version file instead"
    )


def test_phase7_preregistration_is_unchanged_since_freeze() -> None:
    """Phase 7: the plan (inputs, sizes, metrics, rules) was frozen before the held-out run."""
    pre = DATA_DIR / "oracle_manifests" / "PREREGISTRATION_phase7.json"
    entry = json.loads(FROZEN.read_text(encoding="utf-8"))["PREREGISTRATION_phase7.json"]
    assert bytes_hash(pre.read_bytes()) == entry["sha256"], "the pre-registration was edited"
