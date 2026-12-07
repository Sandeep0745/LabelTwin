"""Scalability benchmark: full-recompute impact analysis as the portfolio grows (Phase 5, 7 Dec).

For each portfolio size, build a SYNTHETIC family by cloning the demo SKUs (perf_probe.scale_family:
new IDs, valid example GTINs), then time `simulate_change` for Demo A (MR Conditional, all SKUs):
every variant compiled before and after, closure and printed-content diff against a label state.

Label states for clones are the source SKU's seeded label (the clone's REF/GTIN differ), so the
printed diff also fires on clones: this measures cost, and the impacted counts are NOT accuracy.

Usage: uv run python scripts/scale_bench.py --tag <name> [--sizes 32,256,1024,4096,10000] [--runs 3]
       writes artifacts/evaluation/<date>-scale-<tag>/result.json; refuses to overwrite a run.
"""

import argparse
import gc
import importlib.util
import json
import os
import platform
import re
import statistics
import sys
import time
import tracemalloc
from dataclasses import replace
from datetime import UTC, date, datetime
from pathlib import Path

from labeltwin.compiler.changes import parse_change
from labeltwin.compiler.simulate import baseline_label_states, simulate_change
from labeltwin.rules.loader import load_dataset

ROOT = Path(__file__).resolve().parent.parent
ON = date(2026, 11, 25)
DEMO_A = {"type": "facts", "skus": "all", "set": {"mri_safety": "MR Conditional"}}
_CLONE = re.compile(r"-S\d{4}(?=:)")


def _scale_family():  # type: ignore[no-untyped-def]
    spec = importlib.util.spec_from_file_location("perf_probe", ROOT / "scripts" / "perf_probe.py")
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod.scale_family


def run_size(ds, base_labels, scale_family, variants: int, runs: int) -> dict:  # type: ignore[no-untyped-def]
    per_sku = len(ds.family.variant_contexts()) // len(ds.family.skus)
    n_skus = max(1, -(-variants // per_sku))
    fam = scale_family(ds, n_skus)
    big = replace(ds, family=fam)
    labels = {
        c_id: base_labels[_CLONE.sub("", c_id)]
        for c_id in (
            f"{c['sku']}:{c['pack_level']}:{c['market']}-{c['language']}"
            for c in fam.variant_contexts()
        )
    }
    change = parse_change(DEMO_A)
    secs, peaks, impacted = [], [], 0
    for _ in range(runs):
        gc.collect()
        tracemalloc.start()
        t = time.perf_counter()
        rep = simulate_change(big, change, ON, labels)
        secs.append(time.perf_counter() - t)
        peaks.append(tracemalloc.get_traced_memory()[1] / 2**20)
        tracemalloc.stop()
        impacted = len(rep.impacted)
    secs.sort()
    n = len(fam.variant_contexts())
    return {
        "variants": n,
        "skus": n_skus,
        "runs": runs,
        "seconds_median": round(statistics.median(secs), 3),
        "seconds_max": round(secs[-1], 3),
        "seconds_all": [round(s, 3) for s in secs],
        "ms_per_variant_median": round(statistics.median(secs) * 1000 / n, 3),
        "python_heap_peak_mb_max": round(max(peaks), 1),
        "impacted_variants_informational": impacted,
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--tag", required=True)
    ap.add_argument("--sizes", default="32,256,1024,4096,10000")
    ap.add_argument("--runs", type=int, default=3)
    a = ap.parse_args()
    out = ROOT / "artifacts/evaluation" / f"{date.today():%Y%m%d}-scale-{a.tag}"
    if out.exists():
        print(f"{out} exists: choose another --tag (earlier runs are never overwritten)")
        return 2
    ds = load_dataset()
    base_labels = baseline_label_states(ds)
    scale_family = _scale_family()
    rows = []
    for v in (int(x) for x in a.sizes.split(",")):
        row = run_size(ds, base_labels, scale_family, v, a.runs)
        print(json.dumps(row), flush=True)
        rows.append(row)
    result = {
        "kind": "DEV_PERFORMANCE_MEASUREMENT",
        "measured_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "machine": f"{platform.platform()} | {platform.processor()} | {os.cpu_count()} CPUs",
        "python": platform.python_version(),
        "operation": "simulate_change Demo A, full recompute (compile before+after, closure, "
        "printed diff), single process, no database, no rendering",
        "memory_note": "tracemalloc peak of Python allocations during the call, not process RSS; "
        "tracemalloc also slows the call, so seconds are an upper bound",
        "sizes": rows,
        "limits": "synthetic clones of 4 demo SKUs; one machine; seeded label states reused for "
        "clones; written and run by the developer",
    }
    out.mkdir(parents=True)
    (out / "result.json").write_text(json.dumps(result, indent=2) + "\n", "utf-8", newline="\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
