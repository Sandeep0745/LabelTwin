"""Evaluation run: T1 + T2 (+ T5 determinism) for one split, written to a NEW directory
(benchmark.md §7). Never overwrites a run. Everything except run_info.json and timings.csv is a
pure function of the inputs, the code and the seed, so manifest.sha256 is stable across repeats.
"""

import csv
import io
import json
from collections import Counter, defaultdict
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from labeltwin.authoring.render import RENDERER_VERSION
from labeltwin.domain.hashing import bytes_hash, sha256_hex
from labeltwin.evaluation import t1_defects as t1
from labeltwin.evaluation.extras import cluster_intervals, representative_failures
from labeltwin.evaluation.oracle import load_oracle
from labeltwin.evaluation.stats import rate
from labeltwin.evaluation.t2_impact import T2Result, run_t2
from labeltwin.rules.loader import Dataset
from labeltwin.verification.verify import VERIFIER_VERSION

ORACLE_FILE = "oracle_manifests/change_events_v1.yaml"
STABLE_EXCLUDE = {"run_info.json", "timings.csv", "manifest.sha256"}


@dataclass(frozen=True)
class RunConfig:
    split: str  # "dev" or "heldout"
    seed: int
    t1_limit: int | None = None  # clean labels to use (None = all in the split)
    t2: bool = True


def _csv(rows: Iterable[Mapping[str, Any]], fields: list[str]) -> bytes:
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=fields, lineterminator="\n")
    w.writeheader()
    for r in rows:
        w.writerow({k: r.get(k, "") for k in fields})
    return buf.getvalue().encode("utf-8")


def _json(value: Any) -> bytes:
    return (json.dumps(value, indent=2, sort_keys=True, ensure_ascii=False) + "\n").encode()


def input_hashes(ds: Dataset) -> dict[str, str]:
    data = ds.root
    files = sorted(
        p
        for p in data.rglob("*")
        if p.is_file() and p.suffix in {".yaml", ".json"} and "oracle_manifests" not in p.parts
    )
    return {
        "data_files": "sha256:"
        + sha256_hex(
            "".join(
                f"{p.relative_to(data).as_posix()}={bytes_hash(p.read_bytes())}\n" for p in files
            )
        ),
        "oracle_change_events_v1": bytes_hash((data / ORACLE_FILE).read_bytes()),
    }


def run(
    ds: Dataset,
    cfg: RunConfig,
    out_dir: Path,
    run_info: Mapping[str, Any],
    extra_summary: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    """extra_summary: results computed outside the core (e.g. T4 from the API test suite)."""
    if out_dir.exists():
        raise FileExistsError(f"{out_dir} exists: runs are never overwritten")
    files: dict[str, bytes] = {}
    timings: list[dict[str, Any]] = []
    summary: dict[str, Any] = {"split": cfg.split, "seed": cfg.seed}
    errors: list[str] = []

    # ---- T1 defects ----
    clean = t1.build_clean(ds, {cfg.split}, cfg.t1_limit)
    rows = [t1.evaluate(c) for c in t1.build_cases(ds, clean, cfg.seed)]
    oracle_t1, pred_f, pred_b1, abl = [], [], [], []
    for r in rows:
        c = r.case
        base = {"case": c.id, "split": c.split, "context": c.context, "variant": c.variant_id}
        oracle_t1.append(
            {
                **base,
                "fault_class": c.fault_class,
                "detail": c.detail,
                "expected_block": int(c.expected_block),
                "expected_checks": " ".join(sorted(c.expected_checks)),
            }
        )
        pred_f.append(
            {
                **base,
                "verdict": r.report.verdict,
                "blocked": int(r.f_block),
                "blocking_checks": " ".join(r.blocking),
                "right_reason": int(r.right_reason),
            }
        )
        pred_b1.append({**base, "flagged": int(r.b1_flag), "reason": r.b1_reason})
        abl.append({**base, "ablation": "minus_barcode_decode", "blocked": int(r.ablated_block)})
        timings.append({"suite": "T1", "item": c.id, "verify_ms": round(r.verify_ms, 1)})
        if c.expected_block and not r.f_block:
            errors.append(f"T1 MISS {c.id} ({c.detail}): verdict {r.report.verdict}")
        elif c.expected_block and not r.right_reason:
            errors.append(
                f"T1 WRONG-REASON {c.id}: blocked by {r.blocking}, "
                f"expected {sorted(c.expected_checks)}"
            )
        if not c.expected_block and r.f_block:
            errors.append(f"T1 FALSE ALARM {c.id}: blocked by {r.blocking}")

    by_class: dict[str, list[t1.T1Row]] = defaultdict(list)
    for r in rows:
        by_class[r.case.fault_class].append(r)
    confusion = []
    for cls in ["CLEAN", *t1.EXPECTED]:
        rs = by_class.get(cls, [])
        n = len(rs)
        positive = cls != "CLEAN"
        f_x = sum(r.f_block for r in rs)
        confusion.append(
            {
                "fault_class": cls,
                "spec_class": t1.SPEC_CLASS.get(cls, "clean"),
                "n": n,
                "f_blocked": f_x,
                "f_right_reason": sum(r.right_reason for r in rs) if positive else "",
                "b1_flagged": sum(r.b1_flag for r in rs),
                "ablation_minus_barcode_blocked": sum(r.ablated_block for r in rs),
                "f_rate_ci95": json.dumps(rate(f_x, n)["ci95"]),
            }
        )
    faults = [r for r in rows if r.case.expected_block]
    cleans = [r for r in rows if not r.case.expected_block]
    clean_by_ctx = Counter(r.case.context for r in cleans)
    summary["T1"] = {
        "clean_labels": len(cleans),
        "fault_instances": len(faults),
        "fault_classes": len({r.case.fault_class for r in faults}),
        "artifacts": len(rows),
        "F_label_blocking_recall": rate(sum(r.f_block for r in faults), len(faults)),
        "F_right_reason": rate(sum(r.right_reason for r in faults), len(faults)),
        "F_false_alarm_rate": rate(sum(r.f_block for r in cleans), len(cleans)),
        "B1_flag_recall": rate(sum(r.b1_flag for r in faults), len(faults)),
        "B1_flags_on_clean": rate(sum(r.b1_flag for r in cleans), len(cleans)),
        "B1_flags_on_clean_by_context": {
            ctx: rate(sum(r.b1_flag for r in cleans if r.case.context == ctx), n)
            for ctx, n in sorted(clean_by_ctx.items())
        },
        "ablation_minus_barcode_decode_recall": rate(
            sum(r.ablated_block for r in faults), len(faults)
        ),
        "note": "Clean labels are LabelTwin's own renders: T1 measures the verifier, not "
        "authoring. Expected outcomes come from the fault injector. F uses content checks only.",
    }
    files["oracle_t1.csv"] = _csv(
        oracle_t1,
        [
            "case",
            "split",
            "context",
            "variant",
            "fault_class",
            "detail",
            "expected_block",
            "expected_checks",
        ],
    )
    files["predictions_full_t1.csv"] = _csv(
        pred_f,
        [
            "case",
            "split",
            "context",
            "variant",
            "verdict",
            "blocked",
            "blocking_checks",
            "right_reason",
        ],
    )
    files["predictions_artwork_diff.csv"] = _csv(
        pred_b1, ["case", "split", "context", "variant", "flagged", "reason"]
    )
    files["ablation_predictions.csv"] = _csv(
        abl, ["case", "split", "context", "variant", "ablation", "blocked"]
    )
    files["confusion_by_fault_class.csv"] = _csv(confusion, list(confusion[0]))

    # ---- T5 determinism: each clean label re-rendered from the same inputs ----
    same = sum(
        t1.author(ds, c.a.family, c.a.ctx, ds.library).label.artifact_hash
        == c.a.label.artifact_hash
        for c in clean
    )
    summary["T5"] = {"render_repeat_identical": rate(same, len(clean))}

    # ---- T2 change impact ----
    t2_res: T2Result | None = None
    if cfg.t2:
        events = load_oracle(ds, ds.root / ORACLE_FILE, {cfg.split})
        res = t2_res = run_t2(ds, events)
        files["oracle_t2.csv"] = _csv(
            res.oracle_rows, ["source", "event", "variant", "class", "key"]
        )
        files["predictions_full_t2.csv"] = _csv(
            res.full_rows, ["source", "event", "variant", "class", "key"]
        )
        files["predictions_where_used.csv"] = _csv(
            res.where_used_rows, ["source", "event", "variant", "class", "key"]
        )
        files["predictions_rules_present.csv"] = _csv(
            res.rules_present_rows, ["source", "event", "variant", "class", "key"]
        )
        impact = []
        for m, cnt in res.full.items():
            b2 = res.where_used.get(m)
            impact.append(
                {
                    "metric": m,
                    "f_tp": cnt.tp,
                    "f_fp": cnt.fp,
                    "f_fn": cnt.fn,
                    "b2_tp": b2.tp if b2 else "",
                    "b2_fp": b2.fp if b2 else "",
                    "b2_fn": b2.fn if b2 else "",
                }
            )
        files["change_impact_by_class.csv"] = _csv(impact, list(impact[0]))
        nu, wnu = res.full["newly_unmet"], res.where_used["newly_unmet"]
        summary["T2"] = {
            "events": [e.id for e in events],
            "primary_newly_unmet_recall_F": rate(nu.tp, nu.tp + nu.fn),
            "primary_newly_unmet_recall_B2": rate(wnu.tp, wnu.tp + wnu.fn),
            "variant_recall_F": _recall(res.full["variants_impacted"]),
            "variant_recall_B2": _recall(res.where_used["variants_impacted"]),
            "variant_precision_F": _precision(res.full["variants_impacted"]),
            "variant_precision_B2": _precision(res.where_used["variants_impacted"]),
            "existing_element_recall_F": _recall(res.full["existing_elements"]),
            "existing_element_recall_B2": _recall(res.where_used["existing_elements"]),
            "disagreements_with_answer_key": len(res.disagreements),
            # B3 rules on present fields: POST-HOC baseline (added 22 Nov, after the freeze)
            "primary_newly_unmet_recall_B3": _recall(res.rules_present["newly_unmet"]),
            "variant_recall_B3": _recall(res.rules_present["variants_impacted"]),
            "variant_precision_B3": _precision(res.rules_present["variants_impacted"]),
            "existing_element_recall_B3": _recall(res.rules_present["existing_elements"]),
            "existing_element_precision_B3": _precision(res.rules_present["existing_elements"]),
            "ablations": {
                name: {
                    "variant_recall": _recall(c["variants_impacted"]),
                    "newly_unmet_recall": _recall(c["newly_unmet"]),
                    "existing_element_recall": _recall(c["existing_elements"]),
                }
                for name, c in res.ablations.items()
            },
        }
        summary["T5"]["impact_hash_repeat_identical"] = rate(
            sum(len(set(h)) == 1 for h in res.impact_hashes.values()), len(res.impact_hashes)
        )
        errors += [f"T2 {d}" for d in res.disagreements]
        timings += [
            {"suite": "T2", "item": e, "verify_ms": round(ms, 1)}
            for e, ms in res.timings_ms.items()
        ]

    # ---- POST-HOC extras (22 Nov): cluster-aware intervals and representative failures ----
    files["cluster_ci.json"] = _json(cluster_intervals(rows, t2_res, cfg.seed))
    files.update(representative_failures(rows, t2_res))

    summary.update(dict(extra_summary or {}))
    files["ci_summary.json"] = _json(summary)
    files["error_analysis.md"] = _error_analysis(cfg, summary, errors).encode()
    files["frozen_manifest.json"] = _json(
        {
            "split": cfg.split,
            "seed": cfg.seed,
            "t1_limit": cfg.t1_limit,
            "inputs": input_hashes(ds),
            "renderer": RENDERER_VERSION,
            "verifier": VERIFIER_VERSION,
            "t1_contexts": t1.CONTEXTS,
            "t1_dev_skus": sorted(t1.DEV_SKUS),
            "faults_per_label": t1.FAULTS_PER_LABEL,
        }
    )
    files["run_info.json"] = _json(dict(run_info))
    files["timings.csv"] = _csv(timings, ["suite", "item", "verify_ms"])
    files["manifest.sha256"] = "".join(
        f"{bytes_hash(data)}  {name}\n" for name, data in sorted(files.items())
    ).encode()
    out_dir.mkdir(parents=True)
    for name, data in files.items():
        (out_dir / name).parent.mkdir(parents=True, exist_ok=True)
        (out_dir / name).write_bytes(data)
    return summary


def _recall(c: Any) -> dict[str, Any]:
    return rate(c.tp, c.tp + c.fn)


def _precision(c: Any) -> dict[str, Any]:
    return rate(c.tp, c.tp + c.fp)


def stable_hashes(out_dir: Path) -> dict[str, str]:
    """Hashes of the deterministic outputs (everything but run_info, timings and the manifest)."""
    return {
        p.relative_to(out_dir).as_posix(): bytes_hash(p.read_bytes())
        for p in sorted(out_dir.rglob("*"))
        if p.is_file() and p.name not in STABLE_EXCLUDE
    }


def _error_analysis(cfg: RunConfig, summary: Mapping[str, Any], errors: list[str]) -> str:
    lines = [
        f"# Error analysis: split `{cfg.split}`, seed {cfg.seed}",
        "",
        "Every miss, wrong-reason block, false alarm and answer-key disagreement is listed. "
        "Nothing is filtered.",
        "",
        f"T1: {summary['T1']['fault_instances']} fault instances, "
        f"{summary['T1']['clean_labels']} clean labels.",
        "",
    ]
    lines += [f"- {e}" for e in errors] if errors else ["- none"]
    return "\n".join(lines) + "\n"
