"""Run extras added after the Phase 7 freeze (user decision, 22 Nov; POST-HOC):
cluster-aware intervals (`cluster_ci.json`) and the `representative_failures/` + `screenshots/`
folders of benchmark.md §7. Pure functions of the run's rows, so reruns reproduce them byte for
byte.
"""

import json
import re
from collections import defaultdict
from collections.abc import Iterable, Mapping
from typing import Any

from labeltwin.authoring.render import pdf_to_png
from labeltwin.evaluation import t1_defects as t1
from labeltwin.evaluation.stats import cluster_bootstrap
from labeltwin.evaluation.t2_impact import BASELINE_METRICS, T2Result

SCREENSHOT_DPI = 100  # previews for a reader, not for decoding


def _json(value: Any) -> bytes:
    return (json.dumps(value, indent=2, sort_keys=True, ensure_ascii=False) + "\n").encode()


def base_label(case_id: str) -> str:
    """T1 cluster: the clean label a fault was injected into (`<context>:<variant>`)."""
    return case_id.split("#", 1)[0]


def _t1_clusters(rows: Iterable[t1.T1Row], positive: bool, hit: str) -> dict[str, tuple[int, int]]:
    acc: dict[str, list[int]] = defaultdict(lambda: [0, 0])
    for r in rows:
        if r.case.expected_block != positive:
            continue
        cell = acc[base_label(r.case.id)]
        cell[0] += int(getattr(r, hit))
        cell[1] += 1
    return {k: (v[0], v[1]) for k, v in acc.items()}


def cluster_intervals(rows: list[t1.T1Row], t2: T2Result | None, seed: int) -> dict[str, Any]:
    out: dict[str, Any] = {
        "note": "POST-HOC (added 22 Nov, after the Phase 7 freeze). Clusters: T1 = the clean base "
        "label each fault was injected into; T2 = the change event. Compare with the Wilson "
        "intervals in ci_summary.json, which assume independent items.",
        "T1": {
            "F_label_blocking_recall": cluster_bootstrap(_t1_clusters(rows, True, "f_block"), seed),
            "F_false_alarm_rate": cluster_bootstrap(_t1_clusters(rows, False, "f_block"), seed),
            "B1_flag_recall": cluster_bootstrap(_t1_clusters(rows, True, "b1_flag"), seed),
        },
    }
    if t2 is not None:
        t2_out: dict[str, Any] = {}
        for metric in BASELINE_METRICS:
            for source in ("F", "B2", "B3"):
                per_event = t2.by_event.get(f"{source}:{metric}", {})
                clusters = {ev: (c.tp, c.tp + c.fn) for ev, c in per_event.items()}
                t2_out[f"{metric}_recall_{source}"] = cluster_bootstrap(clusters, seed)
        out["T2"] = t2_out
    return out


def _slug(case_id: str) -> str:
    return re.sub(r"[^A-Za-z0-9._-]", "_", case_id)


def _pick(rows: list[t1.T1Row]) -> list[tuple[t1.T1Row, str]]:
    """Every F error, then one F-detected example per fault class, then one B1-missed example
    per fault class. Deterministic: rows are taken in case-id order."""
    ordered = sorted(rows, key=lambda r: r.case.id)
    chosen: dict[str, tuple[t1.T1Row, str]] = {}
    for r in ordered:
        c = r.case
        if c.expected_block and not r.f_block:
            chosen.setdefault(c.id, (r, "F MISSED this fault"))
        elif c.expected_block and not r.right_reason:
            chosen.setdefault(c.id, (r, "F blocked for a different reason than expected"))
        elif not c.expected_block and r.f_block:
            chosen.setdefault(c.id, (r, "F FALSE ALARM on a clean label"))
    for why, test in (
        ("F detected (example for this fault class)", lambda r: r.f_block and r.right_reason),
        ("B1 artwork diff missed this fault (example)", lambda r: not r.b1_flag),
    ):
        seen: set[str] = set()
        for r in ordered:
            cls = r.case.fault_class
            if r.case.expected_block and cls not in seen and test(r):
                seen.add(cls)
                chosen.setdefault(r.case.id, (r, why))
    return [chosen[k] for k in sorted(chosen)]


def representative_failures(rows: list[t1.T1Row], t2: T2Result | None) -> dict[str, bytes]:
    files: dict[str, bytes] = {}
    index = []
    for r, why in _pick(rows):
        c, slug = r.case, _slug(r.case.id)
        files[f"screenshots/{slug}.png"] = pdf_to_png(c.pdf, dpi=SCREENSHOT_DPI)
        files[f"representative_failures/{slug}.json"] = _json(
            {
                "case": c.id,
                "why_selected": why,
                "fault_class": c.fault_class,
                "detail": c.detail,
                "expected_block": c.expected_block,
                "expected_checks": sorted(c.expected_checks),
                "F": {
                    "verdict": r.report.verdict,
                    "blocking_checks": r.blocking,
                    "findings": [f.as_dict() for f in r.report.findings],
                },
                "B1": {"flagged": r.b1_flag, "reason": r.b1_reason},
                "screenshot": f"../screenshots/{slug}.png",
            }
        )
        index.append(f"| `{c.id}` | {c.fault_class} | {why} |")
    readme = [
        "# Representative failures (T1, and T2 baseline misses)",
        "",
        "POST-HOC addition (22 Nov). Selection is mechanical, in case-id order: every F miss, "
        "wrong-reason block and false alarm; then the first F-detected case of each fault "
        "class; then the first case of each class that the B1 artwork diff missed. Each JSON "
        "holds the expected outcome, F's verdict and findings, and B1's flag. Screenshots are "
        "renders of the artwork under test (`../screenshots/`), not captures of the app's UI.",
        "",
        "| Case | Fault class | Why selected |",
        "|---|---|---|",
        *index,
    ]
    if t2 is not None:
        files["representative_failures/t2_baseline_misses.md"] = _t2_misses(t2).encode()
        readme += ["", "T2: see `t2_baseline_misses.md` (what each method missed, per event)."]
    files["representative_failures/README.md"] = ("\n".join(readme) + "\n").encode()
    files["screenshots/README.md"] = (
        b"# Screenshots\n\nPNG renders (100 dpi) of the label artwork in each representative T1 "
        b"case, from the exact PDF the verifier checked. They are artifact renders, not captures "
        b"of the app's user interface (no browser automation is installed).\n"
    )
    return files


def _t2_misses(t2: T2Result) -> str:
    def pairs(rows: Iterable[Mapping[str, Any]], metric: str) -> set[tuple[str, str, str]]:
        return {(r["event"], r["variant"], r["key"]) for r in rows if r["class"] == metric}

    lines = [
        "# T2: what each method missed, against the frozen answer key",
        "",
        "F = LabelTwin, B2 = where-used, B3 = rules on present fields (POST-HOC baseline). "
        "Newly unmet pairs are structurally impossible for B2 and B3 (no element to start from).",
    ]
    for metric in BASELINE_METRICS:
        expected = pairs(t2.oracle_rows, metric)
        lines += ["", f"## {metric} ({len(expected)} expected)", ""]
        for name, rows in (
            ("F", t2.full_rows),
            ("B2", t2.where_used_rows),
            ("B3", t2.rules_present_rows),
        ):
            missed = sorted(expected - pairs(rows, metric))
            by_event: dict[str, int] = defaultdict(int)
            for ev, _, _ in missed:
                by_event[ev] += 1
            detail = ", ".join(f"{ev}: {n}" for ev, n in sorted(by_event.items())) or "none"
            lines.append(f"- **{name}** missed {len(missed)}: {detail}")
    return "\n".join(lines) + "\n"
