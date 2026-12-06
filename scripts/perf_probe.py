"""Measure compiler, simulation, render and verify latency honestly (performance_review.md §1).

3 warm-up runs, then N timed runs; reports p50/p95/max with hardware and input hashes.
Usage: uv run python scripts/perf_probe.py [--runs 20]
"""

import argparse
import json
import os
import platform
import statistics
import sys
import time
from datetime import date

from labeltwin.authoring.render import render_label
from labeltwin.authoring.slots import ProductionData, resolve_slots
from labeltwin.compiler.changes import apply_change, parse_change
from labeltwin.compiler.model import RuleSet, VariantContext
from labeltwin.compiler.simulate import baseline_label_states, compile_variant, simulate_change
from labeltwin.domain.catalog import ProductFamily
from labeltwin.domain.gs1 import gtin_check_digit
from labeltwin.rules.loader import load_dataset
from labeltwin.verification.verify import verify_label

ON = date(2026, 11, 25)
DEMO_A = {"type": "facts", "skus": "all", "set": {"mri_safety": "MR Conditional"}}


def timed(fn, runs: int) -> list[float]:  # type: ignore[no-untyped-def]
    for _ in range(3):
        fn()
    out = []
    for _ in range(runs):
        t = time.perf_counter()
        fn()
        out.append((time.perf_counter() - t) * 1000)
    return out


def report(name: str, ms: list[float]) -> None:
    q = statistics.quantiles(ms, n=20)
    print(
        f"{name:42} n={len(ms):3}  p50={statistics.median(ms):8.2f} ms  "
        f"p95={q[18]:8.2f} ms  max={max(ms):8.2f} ms"
    )


def peak_memory_mb() -> float | None:
    """Peak resident memory of THIS process (Windows: peak working set; else ru_maxrss)."""
    if sys.platform == "win32":
        import ctypes
        from ctypes import wintypes

        class Counters(ctypes.Structure):
            _fields_ = [
                ("cb", wintypes.DWORD),
                ("PageFaultCount", wintypes.DWORD),
                ("PeakWorkingSetSize", ctypes.c_size_t),
                ("WorkingSetSize", ctypes.c_size_t),
                ("QuotaPeakPagedPoolUsage", ctypes.c_size_t),
                ("QuotaPagedPoolUsage", ctypes.c_size_t),
                ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t),
                ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
                ("PagefileUsage", ctypes.c_size_t),
                ("PeakPagefileUsage", ctypes.c_size_t),
            ]

        c = Counters()
        c.cb = ctypes.sizeof(c)
        k32 = ctypes.windll.kernel32
        k32.GetCurrentProcess.restype = wintypes.HANDLE  # else the handle is truncated to 32 bits
        get_info = ctypes.windll.psapi.GetProcessMemoryInfo
        get_info.argtypes = [wintypes.HANDLE, ctypes.POINTER(Counters), wintypes.DWORD]
        get_info.restype = wintypes.BOOL
        if get_info(k32.GetCurrentProcess(), ctypes.byref(c), c.cb):
            return c.PeakWorkingSetSize / 2**20
        return None
    import resource

    kb = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    return kb / 1024 if sys.platform != "darwin" else kb / 2**20


def scale_family(ds, n_skus: int):  # type: ignore[no-untyped-def]
    """A synthetic family with n_skus clones of the demo SKUs (new IDs, valid example GTINs)."""
    raw = ds.family.model_dump(mode="json")
    base = raw["skus"]
    skus = []
    for i in range(n_skus):
        s = json.loads(json.dumps(base[i % len(base)]))
        s["id"] = f"{s['id']}-S{i:04d}"
        s["catalog_no"] = f"{s['catalog_no']}-S{i:04d}"
        for j, pack in enumerate(s["pack_levels"]):
            body = f"{pack['gtin'][0]}0614141{(i * 4 + j) % 100000:05d}"
            pack["gtin"] = body + str(gtin_check_digit(body))
        skus.append(s)
    raw["skus"] = skus
    raw["observations"] = []
    return ProductFamily.model_validate(raw)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--runs", type=int, default=20)
    ap.add_argument("--scale", type=int, default=0, help="also compile N synthetic SKUs x 8")
    args = ap.parse_args()
    runs = args.runs
    ds = load_dataset()
    labels = baseline_label_states(ds)
    rules = RuleSet.active(ds.rules)
    ctx = VariantContext(sku="CVC-7020-15-1L", pack_level="unit", market="US", language="en")
    change = parse_change(DEMO_A)
    print(
        f"machine: {platform.platform()} | {platform.processor()} | "
        f"{os.cpu_count()} logical CPUs | Python {platform.python_version()}"
    )
    print(
        f"inputs: ruleset {rules.hash[:19]}…, {len(ds.family.variant_contexts())} variants, "
        f"warm (3 warm-ups), wall clock via perf_counter"
    )
    report(
        "compile_obligations, one variant",
        timed(lambda: compile_variant(ds.family, "C", ctx, rules, ON), runs),
    )
    report(
        "simulate_change Demo A, full portfolio",
        timed(lambda: simulate_change(ds, change, ON, labels), runs),
    )
    compiled = compile_variant(ds.family, "C", ctx, rules, ON)
    facts = ds.family.fact_view(ctx.sku, "C", ctx.pack_level)
    template = ds.templates[ctx.pack_level]
    prod = ProductionData()
    plan = resolve_slots(
        compiled,
        facts,
        ds.library,
        ds.family.sku(ctx.sku).catalog_no,
        list(template.slot_order),
        prod,
    )
    label = render_label(plan, template)
    report(
        "render_label (PDF + 300 dpi PNG), one",
        timed(lambda: render_label(plan, template), runs),
    )
    report(
        "verify_label (text + barcode decode), one",
        timed(lambda: verify_label(label.pdf, plan, label.layout, compiled, facts, prod), runs),
    )
    if args.scale:
        fam = scale_family(ds, args.scale)
        ctxs = [VariantContext(**c) for c in fam.variant_contexts()]
        after, _ = apply_change(fam, list(ds.rules), "C", change)
        started = time.perf_counter()
        for f in (fam, after):  # full recompute before and after the change, every variant
            for c in ctxs:
                compile_variant(f, "C", c, rules, ON)
        secs = time.perf_counter() - started
        print(
            f"scale: {len(ctxs)} variants, full recompute before+after Demo A (compile only, "
            f"closure vs labels excluded): {secs:.2f} s (single run, informational)"
        )
    mem = peak_memory_mb()
    print(
        f"peak resident memory of this probe process: {mem:.0f} MB" if mem else "peak memory: n/a"
    )


if __name__ == "__main__":
    main()
