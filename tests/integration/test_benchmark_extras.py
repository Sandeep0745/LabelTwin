"""Benchmark extras added after the Phase 7 freeze (user decision, 22 Nov; POST-HOC):
B3 rules-on-present-fields baseline, cluster-aware intervals, and the representative_failures/ +
screenshots/ run folders (PROJECT.md §7; benchmark.md §3, §6, §7)."""

import json
from datetime import date
from pathlib import Path
from typing import Any

import pytest

from labeltwin.compiler import closure, compile, simulate
from labeltwin.compiler.changes import parse_change
from labeltwin.compiler.simulate import baseline_label_states, simulate_change
from labeltwin.evaluation.baselines import rules_on_present_fields, where_used
from labeltwin.evaluation.run import RunConfig, run
from labeltwin.evaluation.stats import cluster_bootstrap, wilson
from labeltwin.rules.loader import Dataset, load_dataset

ON = date(2026, 11, 25)
DEMO_A = parse_change({"type": "facts", "skus": "all", "set": {"mri_safety": "MR Conditional"}})


@pytest.fixture(scope="module")
def ds() -> Dataset:
    return load_dataset()


# ---- B3 ----


def test_b3_flags_existing_elements_whose_cited_rule_changes(ds: Dataset) -> None:
    """Demo A: MR_UNSAFE_SYMBOL (cited rule US-MR-UNSAFE-DEMO stops applying) is flagged on
    every US label; the new MR elements are never named; the uncited tagline is never flagged."""
    labels = baseline_label_states(ds)
    b3 = rules_on_present_fields(ds, labels, DEMO_A, ON)
    us = sorted(v for v in labels if ":US-" in v)
    assert us and set(b3.flagged) == set(us)
    for vid in us:
        assert "MR_UNSAFE_SYMBOL" in b3.flagged[vid]
        assert "MARKETING_TAGLINE" not in b3.flagged[vid]
    named = {k for keys in b3.flagged.values() for k in keys}
    assert not named & {"MR_CONDITIONAL_SYMBOL", "MR_CONDITIONS_STATEMENT"}
    assert named <= {k for label in labels.values() for k in label.elements}


def test_b3_never_compiles_or_runs_closure(ds: Dataset, monkeypatch: pytest.MonkeyPatch) -> None:
    """Input contract: B3 may evaluate only the rules existing elements cite; it may not use
    the compiler's full obligation set or closure."""

    def forbidden(*_: Any, **__: Any) -> Any:
        raise AssertionError("B3 used the compiler or closure")

    monkeypatch.setattr(compile, "compile_obligations", forbidden)
    monkeypatch.setattr(simulate, "compile_variant", forbidden)
    monkeypatch.setattr(closure, "closure_diff", forbidden)
    rules_on_present_fields(ds, baseline_label_states(ds), DEMO_A, ON)


def test_b3_sees_no_more_existing_elements_than_full_recompute(ds: Dataset) -> None:
    """Sanity: on Demo A every element B3 flags is also one F reports as retired, changed or
    re-justified (B3 is a subset of what the rules can know about present elements)."""
    labels = baseline_label_states(ds)
    report = simulate_change(ds, DEMO_A, ON, labels)
    f_existing = {
        (v.context.variant_id, k)
        for v in report.variants
        for k in (*v.retired, *v.value_changed, *v.justification_changed)
    }
    b3 = rules_on_present_fields(ds, labels, DEMO_A, ON)
    assert {(vid, k) for vid, keys in b3.flagged.items() for k in keys} <= f_existing
    assert set(where_used(labels, DEMO_A).flagged)  # B2 still runs alongside


# ---- cluster bootstrap ----


def test_cluster_bootstrap_is_seeded_and_reproducible() -> None:
    clusters = {f"c{i}": (i % 3, 3) for i in range(12)}
    assert cluster_bootstrap(clusters, 7) == cluster_bootstrap(clusters, 7)
    assert cluster_bootstrap(clusters, 7)["clusters"] == 12


def test_clustered_items_get_a_wider_interval_than_wilson() -> None:
    """PROJECT.md §7: 100 items in 10 all-or-nothing clusters are ~10 independent units."""
    clusters = {f"c{i}": (10 if i < 5 else 0, 10) for i in range(10)}
    out = cluster_bootstrap(clusters, 1)
    lo, hi = out["ci95"]
    w_lo, w_hi = wilson(50, 100) or (0.0, 0.0)
    assert out["rate"] == 0.5 and (hi - lo) > 1.8 * (w_hi - w_lo)


def test_too_few_clusters_report_effective_n_not_an_interval() -> None:
    """The T2 primary result (4 pairs, one event) must not get a made-up interval."""
    out = cluster_bootstrap({"CE-16": (4, 4), "CE-03": (0, 0)}, 1)
    assert out["ci95"] is None and out["clusters"] == 1 and out["largest_cluster_share"] == 1.0
    assert "effective independent n is 1" in out["note"]


# ---- run folders ----


@pytest.fixture(scope="module")
def dev_run(ds: Dataset, tmp_path_factory: pytest.TempPathFactory) -> Path:
    out = tmp_path_factory.mktemp("extras") / "run"
    run(ds, RunConfig(split="dev", seed=7, t1_limit=4), out, {"run_id": "extras-self-test"})
    return out


def test_run_writes_representative_failures_with_screenshots(dev_run: Path) -> None:
    reps = sorted((dev_run / "representative_failures").glob("*.json"))
    assert reps, "at least one representative case per run"
    classes = set()
    for p in reps:
        doc = json.loads(p.read_text(encoding="utf-8"))
        classes.add(doc["fault_class"])
        shot = (p.parent / doc["screenshot"]).resolve()
        assert shot.is_file() and shot.read_bytes().startswith(b"\x89PNG")
        assert doc["why_selected"] and "verdict" in doc["F"] and "flagged" in doc["B1"]
    assert len(classes) >= 2
    readme = (dev_run / "screenshots" / "README.md").read_text(encoding="utf-8")
    assert "not captures" in readme
    assert (dev_run / "representative_failures" / "t2_baseline_misses.md").is_file()


def test_run_writes_cluster_intervals_and_b3(dev_run: Path) -> None:
    ci = json.loads((dev_run / "cluster_ci.json").read_text(encoding="utf-8"))
    assert "POST-HOC" in ci["note"]
    assert {"F_label_blocking_recall", "F_false_alarm_rate", "B1_flag_recall"} <= set(ci["T1"])
    assert "newly_unmet_recall_B3" in ci["T2"] and "variants_impacted_recall_B2" in ci["T2"]
    summary = json.loads((dev_run / "ci_summary.json").read_text(encoding="utf-8"))
    assert summary["T2"]["primary_newly_unmet_recall_B3"]["x"] == 0  # structural, like B2
    assert (dev_run / "predictions_rules_present.csv").is_file()


def test_all_or_none_results_count_clusters_as_units() -> None:
    """64/64 in 18 clusters must not print [1.0, 1.0]: the interval is Wilson over 18 units."""
    clusters = {f"c{i}": (4 if i < 10 else 3, 4 if i < 10 else 3) for i in range(18)}
    out = cluster_bootstrap(clusters, 1)
    expected = wilson(18, 18) or (0.0, 0.0)
    assert out["ci95"] == [round(expected[0], 4), 1.0] and "18 clusters" in out["method"]
    zero = cluster_bootstrap({f"c{i}": (0, 3) for i in range(18)}, 1)
    assert zero["ci95"][0] == 0.0 and zero["ci95"][1] > 0.1


def test_one_rare_miss_never_gets_a_narrower_interval_than_a_perfect_score() -> None:
    """Regression (22 Nov): with the bootstrap alone, 191/192 in 54 clusters got 0.984-1.00,
    narrower than 192/192 (0.934-1.00) and than plain Wilson (0.971-0.999)."""
    perfect = {f"c{i}": (4 if i < 30 else 3, 4 if i < 30 else 3) for i in range(54)}
    one_miss = dict(perfect, c0=(3, 4))
    a, b = cluster_bootstrap(perfect, 20261122), cluster_bootstrap(one_miss, 20261122)
    plain = wilson(b["x"], b["n"]) or (0.0, 0.0)
    assert b["ci95"][0] <= a["ci95"][0] and b["ci95"][0] <= plain[0]
    assert b["ci95"][0] <= b["bootstrap_ci95"][0] and b["ci95"][0] <= b["clusters_as_units_ci95"][0]
