"""Change impact at portfolio scale (scorecard phase 5, ADR-055).

Usage:  uv run python scripts/scale_benchmark.py [--copies 1,10,25,50] [--out artifacts/scale]

The 4-SKU family is cloned N times (new SKU ids, new valid GTIN-14s, same facts, same
observations), so a family of 4N SKUs and 8N x 4 labels. Each frozen change event in EVENTS is
simulated on it in the core (no database, no network, no AI), timed, and checked: the number of
affected labels must be exactly N times the 1-copy result, because every clone is the same product.
Drafting time is not re-measured: the cycle-time run (scripts/cycle_time.py) gives seconds per
drafted label through the real API, and the report projects with it.
"""

import argparse
import dataclasses
import json
import sys
import time
import tracemalloc
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Any

from labeltwin.compiler.changes import parse_change
from labeltwin.compiler.simulate import simulate_change
from labeltwin.domain.catalog import ProductFamily
from labeltwin.domain.gs1 import gtin_check_digit
from labeltwin.rules.loader import DATA_DIR, Dataset, load_dataset, load_yaml

EVENTS = ("CE-01", "CE-08", "CE-12", "CE-21")  # facts, wording, address, rule change
ON = date(2026, 11, 25)
OUT = DATA_DIR.parent / "artifacts" / "scale"
CYCLE = DATA_DIR.parent / "artifacts" / "cycle_time"


def scaled(ds: Dataset, copies: int) -> Dataset:
    """The family with every SKU cloned `copies` times (copy 0 is the original)."""
    raw = ds.family.model_dump(mode="json")
    skus, observations, serial = [], [], 0
    for k in range(copies):
        rename = {s["id"]: s["id"] if k == 0 else f"{s['id']}-X{k:03d}" for s in raw["skus"]}
        for s in raw["skus"]:
            clone = json.loads(json.dumps(s))
            clone["id"] = rename[s["id"]]
            if k:
                clone["catalog_no"] = f"{s['catalog_no']}-X{k:03d}"
                for pack in clone["pack_levels"]:
                    serial += 1
                    body = f"00614141{90000 + serial:05d}"  # GS1 example prefix only
                    pack["gtin"] = body + str(gtin_check_digit(body))
            skus.append(clone)
        observations += [{**o, "sku": rename[o["sku"]]} for o in raw["observations"]]
    raw["skus"], raw["observations"] = skus, observations
    return dataclasses.replace(ds, family=ProductFamily.model_validate(raw))


def seconds_per_label() -> tuple[float | None, str | None]:
    runs = sorted(p for p in CYCLE.glob("*/results.json")) if CYCLE.exists() else []
    if not runs:
        return None, None
    d = json.loads(runs[-1].read_text(encoding="utf-8"))
    return d["meta"]["totals"]["seconds_per_label"], runs[-1].parent.name


def run(copies: list[int]) -> dict[str, Any]:
    ds = load_dataset()
    events = {
        e["id"]: e
        for e in load_yaml(DATA_DIR / "oracle_manifests" / "change_events_v1.yaml")["events"]
    }
    base: dict[str, int] = {}
    rows = []
    for n in copies:
        big = scaled(ds, n)
        labels = len(big.family.variant_contexts())
        for event in EVENTS:
            change = parse_change(events[event]["change"])
            # Timed without memory tracing, which slows Python in proportion to what it allocates;
            # the peak memory comes from a second, untimed pass.
            started = time.perf_counter()
            report = simulate_change(big, change, ON)
            seconds = time.perf_counter() - started
            tracemalloc.start()
            simulate_change(big, change, ON)
            peak = tracemalloc.get_traced_memory()[1]
            tracemalloc.stop()
            affected = len(report.as_dict()["affected"])
            base.setdefault(event, affected)
            rows.append(
                {
                    "copies": n,
                    "skus": len(big.family.skus),
                    "labels": labels,
                    "event": event,
                    "affected_labels": affected,
                    "expected_affected": base[event] * n,
                    "exact": affected == base[event] * n,
                    "impact_s": round(seconds, 3),
                    "ms_per_label": round(seconds * 1000 / labels, 2),
                    "peak_mb": round(peak / 2**20, 1),
                }
            )
            print(f"x{n} {event}: {affected} of {labels} labels in {seconds:.2f} s", flush=True)
    per_label, cycle_run = seconds_per_label()
    return {
        "meta": {
            "run_at_utc": datetime.now(UTC).isoformat(timespec="seconds"),
            "python": sys.version.split()[0],
            "events": list(EVENTS),
            "copies": copies,
            "all_exact": all(r["exact"] for r in rows),
            "drafting_s_per_label": per_label,
            "drafting_measured_in": cycle_run,
        },
        "rows": rows,
    }


def markdown(d: dict[str, Any]) -> str:
    m = d["meta"]
    exact = "all exact" if m["all_exact"] else "NOT exact"
    out = [
        "# Change impact at portfolio scale",
        "",
        f"Run {m['run_at_utc']}, Python {m['python']}, one process on the developer's laptop. "
        "The 4-SKU family cloned N times; every clone is the same product, so the affected labels "
        f"must be exactly N times the 1-copy count: **{exact}**.",
        "",
        "| Copies | SKUs | Labels | Event | Affected | Exact | Impact (s) | ms/label | Peak MB |",
        "|---|---|---|---|---|---|---|---|---|",
        *(
            f"| {r['copies']} | {r['skus']} | {r['labels']} | {r['event']} | "
            f"{r['affected_labels']} | {'yes' if r['exact'] else 'NO'} | {r['impact_s']} | "
            f"{r['ms_per_label']} | {r['peak_mb']} |"
            for r in d["rows"]
        ),
    ]
    if m["drafting_s_per_label"]:
        biggest = max(d["rows"], key=lambda r: (r["copies"], r["affected_labels"]))
        hours = biggest["affected_labels"] * m["drafting_s_per_label"] / 3600
        out += [
            "",
            f"Drafting, drawing and checking take {m['drafting_s_per_label']} s per label through "
            f"the API (cycle-time run {m['drafting_measured_in']}). At that rate the largest "
            "change "
            f"above ({biggest['event']}, {biggest['affected_labels']} labels) takes about "
            f"{hours:.1f} h of machine time in one process; it is not parallelised here.",
        ]
    out += [
        "",
        "Not shown: a real portfolio's variety (different facts per SKU), the database and the "
        "browser at this size, and parallel drafting.",
    ]
    return "\n".join(out) + "\n"


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")  # type: ignore[union-attr]
    ap = argparse.ArgumentParser()
    ap.add_argument("--copies", default="1,10,25,50")
    ap.add_argument("--out", type=Path, default=OUT)
    args = ap.parse_args()
    d = run([int(x) for x in args.copies.split(",")])
    folder = args.out / datetime.now(UTC).strftime("%Y%m%d-%H%M%S")
    folder.mkdir(parents=True, exist_ok=False)
    (folder / "results.json").write_text(json.dumps(d, indent=2), "utf-8")
    (folder / "results.md").write_text(markdown(d), "utf-8")
    print(f"wrote {folder}")
    return 0 if d["meta"]["all_exact"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
