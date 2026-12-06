"""Phase 5 exit tests: harness self-test on a tiny dev split, oracle freeze and discrepancy log,
and the second scenario (Demo B) acceptance test against its frozen key (benchmark.md §2, §5-§7)."""

import csv
import dataclasses
import json
from pathlib import Path
from typing import Any

import pytest
import yaml

from labeltwin.authoring.render import render_label
from labeltwin.authoring.slots import resolve_slots
from labeltwin.compiler.changes import apply_change, parse_change
from labeltwin.compiler.model import RuleSet, VariantContext
from labeltwin.compiler.simulate import baseline_label_states, compile_variant, simulate_change
from labeltwin.evaluation.baselines import where_used
from labeltwin.evaluation.oracle import compare, load_oracle
from labeltwin.evaluation.run import RunConfig, run, stable_hashes
from labeltwin.evaluation.stats import rate, wilson
from labeltwin.rules.loader import DATA_DIR, Dataset, load_dataset
from tests.integration.conftest import Env
from tests.integration.test_governance_api import (
    reasons,
    release,
    to_approved,
)

ON = "2026-11-25"
DEMO_B = DATA_DIR / "oracle_manifests" / "scenario_demo_b.yaml"


@pytest.fixture(scope="module")
def ds() -> Dataset:
    return load_dataset()


# ---------------------------------------------------------------- harness self-test


@pytest.fixture(scope="module")
def two_runs(ds: Dataset, tmp_path_factory: pytest.TempPathFactory) -> tuple[Path, Path]:
    root = tmp_path_factory.mktemp("eval")
    cfg = RunConfig(split="dev", seed=7, t1_limit=4)
    a, b = root / "a", root / "b"
    run(ds, cfg, a, {"run_id": "self-test-a"})
    run(ds, cfg, b, {"run_id": "self-test-b"})
    return a, b


def _read(p: Path) -> list[dict[str, str]]:
    with p.open(encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


def test_self_test_manifest_hashes_are_stable(two_runs: tuple[Path, Path]) -> None:
    """Same inputs, code and seed -> byte-identical outputs (timings and run info excluded)."""
    a, b = two_runs
    ha, hb = stable_hashes(a), stable_hashes(b)
    assert ha == hb and len(ha) >= 12
    listed = {line.split("  ")[1] for line in (a / "manifest.sha256").read_text().splitlines()}
    on_disk = {p.relative_to(a).as_posix() for p in a.rglob("*") if p.is_file()}
    assert listed == on_disk - {"manifest.sha256"}  # subfolders included (benchmark.md §7)


def test_self_test_counts_reconcile_and_cis_exist(two_runs: tuple[Path, Path]) -> None:
    a, _ = two_runs
    summary = json.loads((a / "ci_summary.json").read_text(encoding="utf-8"))
    t1 = summary["T1"]
    oracle = _read(a / "oracle_t1.csv")
    preds = _read(a / "predictions_full_t1.csv")
    b1 = _read(a / "predictions_artwork_diff.csv")
    confusion = _read(a / "confusion_by_fault_class.csv")
    assert len(oracle) == len(preds) == len(b1) == t1["artifacts"]
    assert t1["clean_labels"] + t1["fault_instances"] == t1["artifacts"]
    assert sum(int(r["n"]) for r in confusion) == t1["artifacts"]
    assert [r["case"] for r in oracle] == [r["case"] for r in preds]
    assert {r["split"] for r in oracle} == {"dev"}  # never a held-out item
    assert t1["F_label_blocking_recall"]["n"] == t1["fault_instances"]
    for key in ("F_label_blocking_recall", "F_false_alarm_rate", "B1_flag_recall"):
        assert t1[key]["ci95"] is not None
    t2 = summary["T2"]
    assert t2["events"] == ["CE-02"]  # dev split only
    rows = _read(a / "change_impact_by_class.csv")
    newly = next(r for r in rows if r["metric"] == "newly_unmet")
    assert int(newly["f_tp"]) + int(newly["f_fn"]) == t2["primary_newly_unmet_recall_F"]["n"]
    # pre-declared ablations exist; removing UNMET detection removes every newly-unmet hit
    assert set(t2["ablations"]) == {"minus_unmet", "minus_orphan", "minus_justification_drift"}
    assert t2["ablations"]["minus_unmet"]["newly_unmet_recall"]["x"] == 0
    assert (
        summary["T5"]["render_repeat_identical"]["x"]
        == summary["T5"]["render_repeat_identical"]["n"]
    )


def test_runs_are_never_overwritten(two_runs: tuple[Path, Path], ds: Dataset) -> None:
    with pytest.raises(FileExistsError):
        run(ds, RunConfig("dev", 7, 1), two_runs[0], {})


def test_fault_sample_does_not_depend_on_which_labels_are_generated(ds: Dataset) -> None:
    """Each label has its own seeded RNG: generating more labels never changes another's faults."""
    from labeltwin.evaluation import t1_defects as t1

    clean = t1.build_clean(ds, {"dev"}, limit=3)
    alone = [(c.id, c.detail) for c in t1.build_cases(ds, clean[2:], 11) if c.expected_block]
    together = [
        (c.id, c.detail)
        for c in t1.build_cases(ds, clean, 11)
        if c.expected_block and c.id.startswith(clean[2].id + "#")
    ]
    assert alone == together and len(alone) >= t1.FAULTS_PER_LABEL


def test_wilson_and_zero_event_bound() -> None:
    """benchmark.md §6: Wilson 95% CI; with 0 events report ~3/n, never '0%'."""
    lo, hi = wilson(5, 10) or (0, 0)
    assert round(lo, 4) == 0.2366 and round(hi, 4) == 0.7634
    r = rate(0, 30)
    assert r["ci95"][0] == 0.0 and r["upper_bound_3_over_n"] == 0.1
    assert wilson(0, 0) is None


# ---------------------------------------------------------------- oracle freeze + discrepancy log


def test_oracles_frozen_before_runs_and_discrepancy_log_exists() -> None:
    frozen = json.loads((DATA_DIR / "oracle_manifests" / "FROZEN.json").read_text(encoding="utf-8"))
    assert {"change_events_v1.yaml", "scenario_demo_b.yaml"} <= set(frozen)
    log = yaml.safe_load((DATA_DIR / "oracle_manifests" / "discrepancies.yaml").read_text("utf-8"))
    assert isinstance(log["entries"], list)
    for e in log["entries"]:
        assert {"id", "test_id", "expected", "actual", "root_cause", "adjudication"} <= set(e)


# ---------------------------------------------------------------- second scenario: Demo B


def test_demo_b_matches_its_frozen_key(ds: Dataset) -> None:
    """Second scenario: US-UDI-LABEL 1.0 -> 1.1, justification drift on every US variant,
    nothing created, EU untouched; 0 disagreements with the hand-written key."""
    (event,) = load_oracle(ds, DEMO_B, {"demo"})
    report = simulate_change(ds, parse_change(event.change), _on(), baseline_label_states(ds))
    assert compare(report, event) == []
    # The key's also_expected.impacted_variants says 16: an arithmetic error in the key (4 SKUs x
    # 2 packs x 1 language = 8), logged as D-002. Use the count implied by the key's selectors.
    listed = sum(e["listed"] for e in event.expected.values())
    assert len(report.impacted) == listed == 8
    assert all(v.context.market == "US" for v in report.impacted)
    assert not any(v.created for v in report.variants)


def test_demo_b_where_used_is_logged_as_discrepancy_d001(ds: Dataset) -> None:
    """The key says where-used flags 0; the Phase 2 baseline follows recorded rule links and
    flags UDI_DI on the 8 US variants. Logged as D-001; the user kept this generous B2."""
    change = parse_change({"type": "rule_version", "rule_id": "US-UDI-LABEL", "new_version": "1.1"})
    flagged = where_used(baseline_label_states(ds), change).flagged
    assert len(flagged) == 8 and set(flagged.values()) == {("UDI_DI",)}
    log = yaml.safe_load((DATA_DIR / "oracle_manifests" / "discrepancies.yaml").read_text("utf-8"))
    d001 = next(e for e in log["entries"] if e["id"] == "D-001")
    assert "Demo B" in d001["test_id"] and d001["status"] == "RESOLVED"


def test_demo_b_artwork_is_unchanged(ds: Dataset) -> None:
    """A rule version bump with the same obligation changes no printed content."""
    change = parse_change({"type": "rule_version", "rule_id": "US-UDI-LABEL", "new_version": "1.1"})
    _, rules_after = apply_change(ds.family, list(ds.rules), "C", change)
    for vid in ("CVC-7020-15-1L:unit:US-en", "CVC-7020-20-3L:shelf:US-en"):
        sku, pack, rest = vid.split(":")
        market, lang = rest.split("-")
        ctx = VariantContext(sku, pack, market, lang)
        hashes = []
        for rules in (list(ds.rules), rules_after):
            compiled = compile_variant(ds.family, "C", ctx, RuleSet.active(rules), _on())
            facts = ds.family.fact_view(sku, "C", pack)
            plan = resolve_slots(
                compiled,
                facts,
                ds.library,
                ds.family.sku(sku).catalog_no,
                list(ds.templates[pack].slot_order),
                _production(),
            )
            hashes.append(render_label(plan, ds.templates[pack]).artifact_hash)
        assert hashes[0] == hashes[1], vid


def test_demo_b_label_signed_under_v1_0_cannot_be_released(env: Env, base_ds: Dataset) -> None:
    """Governance side of Demo B: the rule changed after both signatures -> release blocked."""
    _, rid, _ = to_approved(env)
    change = parse_change({"type": "rule_version", "rule_id": "US-UDI-LABEL", "new_version": "1.1"})
    _, rules = apply_change(base_ds.family, list(base_ds.rules), "C", change)
    env.use(dataclasses.replace(base_ds, rules=rules))
    got = reasons(release(env, rid))
    assert {"STALE_RULESET", "STALE_RA_APPROVAL", "STALE_QA_APPROVAL"} <= got


def _on() -> Any:
    from datetime import date

    return date.fromisoformat(ON)


def _production() -> Any:
    from labeltwin.authoring.slots import ProductionData

    return ProductionData()
