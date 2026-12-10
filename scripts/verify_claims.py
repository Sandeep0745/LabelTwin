# ruff: noqa: E501  (report strings)
"""Re-check every headline number from the committed result files. No network, no AI, no database.

Usage:  uv run python scripts/verify_claims.py      # prints one line per claim; exit 1 if any differs

Each claim states its value as published (README, deck, docs/EVIDENCE.md), the file it comes from, and how
independent it is. The script reads the file and recomputes the value; it does not re-run the experiments
(their commands are listed in docs/EVIDENCE.md). A judge can run this in a fresh checkout in seconds.
"""

import csv
import hashlib
import json
import sys
from collections.abc import Callable
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
HELDOUT = ROOT / "artifacts/evaluation/20261122-ccbe61b-20261122-heldout"


def load(rel: str | Path) -> Any:
    return json.loads((ROOT / rel).read_text(encoding="utf-8"))


def frac(node: dict[str, Any]) -> str:
    return f"{node['x']}/{node['n']}"


def manifest_ok(folder: Path) -> str:
    """Every file listed in manifest.sha256 still has its recorded hash."""
    bad = []
    for line in (folder / "manifest.sha256").read_text(encoding="utf-8").splitlines():
        digest, name = line.split(maxsplit=1)
        actual = "sha256:" + hashlib.sha256((folder / name.strip()).read_bytes()).hexdigest()
        if actual != digest:
            bad.append(name.strip())
    return "intact" if not bad else f"CHANGED: {', '.join(bad)}"


def heldout(metric: str, table: str = "T2") -> Callable[[], str]:
    return lambda: frac(load(HELDOUT / "ci_summary.json")[table][metric])


def readers() -> str:
    r = load("docs/independent-test/results/20261209-081912/results.json")
    found = sum(int(t["counts"]["found"]) for t in r["testers"])
    total = sum(int(t["counts"]["mistakes"]) for t in r["testers"])
    return f"{found}/{total}"


def app_on_reader_set() -> str:
    a = load("docs/independent-test/results/20261209-081912/results.json")["app_counts"]
    return f"{a['found']}+{a['sent_to_review']}/{a['mistakes']}"


def latest(pattern: str) -> Path:
    return sorted(ROOT.glob(pattern))[-1]


def timing_v2() -> str:
    md = (ROOT / "docs/timing-study-v2/RESULTS-REPORT.md").read_text(encoding="utf-8")
    line = next(x for x in md.splitlines() if x.startswith("- **Time.**"))
    by_hand = line.split("Median ", 1)[1].split(" minutes per label by hand")[0]
    with_app = line.split("by hand and ", 1)[1].split(" with LabelTwin")[0]
    return f"{by_hand} vs {with_app} min/label"


def ra_review() -> str:
    text = (ROOT / "docs/reviews/2026-12-10-raghav-sharma-ra-review.md").read_text(encoding="utf-8")
    rows = [
        r
        for r in text.splitlines()
        if r.startswith("| ") and r.rstrip().endswith((" A |", " C |", " R |"))
    ]
    decisions = [r.rstrip(" |").split("|")[-1].strip() for r in rows]
    return f"{decisions.count('A')} accept / {decisions.count('C')} change / {decisions.count('R')} reject"


def udi() -> str:
    d = load(latest("artifacts/udi_di_impact/*/results.json"))
    return f"{d['matching']}/{d['events']}"


def ifu() -> str:
    d = load(latest("artifacts/ifu_impact/*/results.json"))
    return f"{d['meta']['correct']}/{d['meta']['events']}"


def symbols() -> str:
    runs = sorted(ROOT.glob("artifacts/symbol_detection/*/results.json"))
    new = load([r for r in runs if "NO-DESKEW" not in r.parent.name][-1])
    old = load([r for r in runs if "NO-DESKEW" in r.parent.name][-1])

    def cell(d: dict[str, Any], damage: str) -> str:
        r = {x["damage"]: x for x in d["rows"]}[damage]
        return f"{r['found']}/{r['truth']}"

    return (
        f"clean {cell(new, 'clean')}; turned 3 degrees {cell(old, 'turned 3 degrees')} -> {cell(new, 'turned 3 degrees')}; "
        f"turned 8 degrees {cell(old, 'turned 8 degrees')} -> {cell(new, 'turned 8 degrees')}; "
        f"all together {cell(old, 'all together')} -> {cell(new, 'all together')}"
    )


def e2e() -> str:
    d = load(latest("artifacts/e2e/*[0-9]/record.json"))
    b = d["barcode_experiment"]
    return (
        f"{d['impact']['affected_labels']} labels, UDI-DI {d['impact']['udi_di']['status']}, "
        f"{d['release']['status']} as {d['release']['change_order']}, "
        f"barcode-only fault -> {'+'.join(b['B_sandbox_corrupt_check_digit_blocking_findings'])}"
    )


def conflict_watch() -> str:
    d = load(latest("artifacts/e2e/*-conflict-watch/record.json"))
    c, r, w = d["conflict"], d["resolution"], d["regulation_watch"]
    return (
        f"conflict: {c['labels_affected']} labels held ({c['revision_status']}), "
        f"after correction {len(r['labels_still_in_conflict'])} in conflict; "
        f"watch: {w['clauses'][0]} -> {len(w['rules'])} rules, {w['labels']} labels, "
        f"engineer {w['engineer_acknowledge']} / RA {w['ra_acknowledge']}"
    )


def proposed_rules() -> str:
    active = len(list((ROOT / "data/curated_rules/rules").glob("*.yaml")))
    proposed = len(list((ROOT / "data/curated_rules/proposed").glob("*.yaml")))
    return f"{active} active, {proposed} proposed"


def defect_confusion() -> str:
    t1 = load(HELDOUT / "ci_summary.json")["T1"]
    tp, n = t1["F_label_blocking_recall"]["x"], t1["F_label_blocking_recall"]["n"]
    fp, clean = t1["F_false_alarm_rate"]["x"], t1["F_false_alarm_rate"]["n"]
    fn, tn = n - tp, clean - fp
    f1 = 2 * tp / (2 * tp + fp + fn)
    return f"TP {tp} FN {fn} TN {tn} FP {fp}, F1 {f1:.3f}"


def scale() -> str:
    d = load(latest("artifacts/scale/*/results.json"))
    big = max(d["rows"], key=lambda r: r["skus"])
    exact = all(r["exact"] for r in d["rows"])
    return f"{big['skus']} SKUs, max {max(r['impact_s'] for r in d['rows'] if r['skus'] == big['skus'])} s, {'all exact' if exact else 'NOT exact'}"


def d2() -> str:
    d = load(ROOT / "artifacts/evaluation/20261210-001315-everyday-layouts-LIVE/result.json")
    return (
        f"{d['followed_by_ai']}/{d['total']} (first try {d['followed_by_ai_after_first_try']}, "
        f"standard {d['followed_by_standard_layout']}, fixed search {d['followed_by_fixed_search']}); "
        f"{d['accepted_ai_layouts']} accepted, {d['accepted_ai_layouts_that_fail_a_second_check']} fail a re-check"
    )


def where_used() -> str:
    with (HELDOUT / "predictions_where_used.csv").open(encoding="utf-8") as fh:
        return f"{sum(1 for _ in csv.DictReader(fh))} rows"


def evaluation(run: str, key: str = "correct", total: str = "total") -> Callable[[], str]:
    def read() -> str:
        d = load(next((ROOT / "artifacts/evaluation" / run).glob("*.json")))
        return f"{d[key]}/{d[total]}"

    return read


def timing_sessions() -> list[dict[str, Any]]:
    files = sorted((ROOT / "data/timing_study_v2/completed/results").glob("*.json"))
    result: list[dict[str, Any]] = load(files[-1])
    return result


def timing_totals() -> str:
    import statistics

    by: dict[str, list[dict[str, Any]]] = {}
    for s in timing_sessions():
        by.setdefault(s["method"], []).append(s)
    man = statistics.median(s["minutes"] for s in by["manual"])
    tool = statistics.median(s["minutes"] for s in by["labeltwin"])
    missed = (
        sum(s["labels_missed"] for s in by["manual"]),
        sum(s["labels_missed"] for s in by["labeltwin"]),
    )
    sus = (
        statistics.median(s["sus"] for s in by["manual"]),
        statistics.median(s["sus"] for s in by["labeltwin"]),
    )
    return (
        f"{man} -> {tool} min ({100 * (man - tool) / man:.1f}% less, {man / tool:.2f}x); "
        f"missed {missed[0]} -> {missed[1]}; SUS {sus[0]} -> {sus[1]}"
    )


def cost_base() -> str:
    d = load(latest("artifacts/cost_model/*/results.json"))
    base = next(x for x in d["scenarios"] if x["scenario"] == "base")
    c = base["people_cost_per_year"]
    return f"Rs {c['manual'] / 1e5:.2f} lakh -> Rs {c['tool'] / 1e5:.2f} lakh ({base['time_saved_pct']}%)"


def layouts_v3() -> str:
    d = load(ROOT / "artifacts/evaluation/20261208-120212-everyday-layouts-REPLAY/result.json")
    return f"{d['followed_by_ai']}/{d['total']} (standard {d['followed_by_standard_layout']}, fixed search {d['followed_by_fixed_search']})"


# (claim, published value, how independent, reader)
CLAIMS: list[tuple[str, str, str, Callable[[], str]]] = [
    (
        "Held-out run files unchanged since 22 Nov",
        "intact",
        "file hashes",
        lambda: manifest_ok(HELDOUT),
    ),
    (
        "Affected labels found (held-out, 20 events)",
        "262/262",
        "same-author key",
        heldout("variant_recall_F"),
    ),
    (
        "Where-used search on the same events",
        "226/262",
        "same-author key",
        heldout("variant_recall_B2"),
    ),
    (
        "New required elements named",
        "4/4",
        "same-author key",
        heldout("primary_newly_unmet_recall_F"),
    ),
    ("Existing elements found", "352/352", "same-author key", heldout("existing_element_recall_F")),
    (
        "Seeded label defects blocked",
        "191/192",
        "same-author fault injector",
        heldout("F_label_blocking_recall", "T1"),
    ),
    (
        "Correct labels wrongly blocked",
        "0/54",
        "same-author fault injector",
        heldout("F_false_alarm_rate", "T1"),
    ),
    ("Faults found by 4 outside readers", "23/32", "outside people, our faults", readers),
    (
        "App on the readers' set (found + to review)",
        "7+1/8",
        "outside set, our faults",
        app_on_reader_set,
    ),
    (
        "Timing Study v2 (median, 4 sessions per method)",
        "1.6 vs 0.6 min/label",
        "outside testers, compiled by the author",
        timing_v2,
    ),
    (
        "Outside RA review of 18 rules",
        "5 accept / 13 change / 0 reject",
        "outside reviewer (independence not stated)",
        ra_review,
    ),
    ("New UDI-DI check vs hand key", "22/22", "same-author key", udi),
    ("IFU twin vs hand key", "22/22", "same-author key", ifu),
    (
        "Symbol finder on damaged pictures",
        "clean 26/26; turned 3 degrees 17/26 -> 26/26; turned 8 degrees 11/26 -> 26/26; all together 20/26 -> 26/26",
        "simulated damage",
        symbols,
    ),
    (
        "One recorded end-to-end run (radiation change)",
        "24 labels, UDI-DI REVIEW_REQUIRED, RELEASED as eco-20261210-abb736a1, barcode-only fault -> UDI_INVALID",
        "test accounts, not a human review",
        e2e,
    ),
    (
        "PLM/ERP conflict and regulation watch (recorded run)",
        "conflict: 8 labels held (NEEDS_CORRECTION), after correction 0 in conflict; watch: Annex I 23.2 -> 13 rules, 24 labels, engineer 403 / RA 200",
        "test accounts; simulated ERP correction",
        conflict_watch,
    ),
    ("Rules in the repository", "10 active, 14 proposed", "rule files", proposed_rules),
    (
        "Defect benchmark confusion counts",
        "TP 191 FN 1 TN 54 FP 0, F1 0.997",
        "team key",
        defect_confusion,
    ),
    ("Change impact at scale", "1000 SKUs, max 13.294 s, all exact", "synthetic clones", scale),
    (
        "D2 AI layout wishes, completed (prompt v4, live Gemini, 10 Dec)",
        "7/10 (first try 2, standard 4, fixed search 2); 10 accepted, 0 fail a re-check",
        "wishes by an outside student",
        d2,
    ),
    (
        "AI layout wishes, last completed run (prompt v3)",
        "7/10 (standard 4, fixed search 2)",
        "wishes by an outside student",
        layouts_v3,
    ),
    (
        "Plain-language label requests (live Gemini)",
        "20/20",
        "sentences by an outside student",
        evaluation("20261208-074046-everyday-LIVE"),
    ),
    (
        "Plain-language change sentences (live Gemini)",
        "10/10",
        "sentences by an outside student",
        evaluation("20261208-084903-everyday-changes-LIVE"),
    ),
    (
        "Timing Study v2 totals",
        "38.5 -> 14.5 min (62.3% less, 2.66x); missed 26 -> 1; SUS 42.5 -> 81.25",
        "outside testers, compiled by the author",
        timing_totals,
    ),
    (
        "Cost model, base case (assumption-driven)",
        "Rs 3.35 lakh -> Rs 0.80 lakh (76.1%)",
        "assumption-driven model",
        cost_base,
    ),
]


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")  # type: ignore[union-attr]
    failed = 0
    for claim, published, independence, read in CLAIMS:
        try:
            got = read()
        except (OSError, KeyError, StopIteration, ValueError) as exc:
            got = f"ERROR {type(exc).__name__}: {exc}"
        ok = got == published
        failed += not ok
        print(
            f"[{'OK ' if ok else 'DIFF'}] {claim}: published {published}; file says {got}  ({independence})"
        )
    print(f"\n{len(CLAIMS) - failed} of {len(CLAIMS)} claims match their files.")
    return 0 if not failed else 1


if __name__ == "__main__":
    raise SystemExit(main())
