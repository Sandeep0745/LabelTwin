"""Blinded AODCL cases (review fix 3): load the frozen cases, refuse a changed file, and score a
pipeline report against the pre-registered expectation (data/ai_corpus/blinded_v1.yaml header).

Pure: no network, no database. Scoring rules are the ones frozen in the case file; this module
only applies them, it never decides what is legally right.
"""

import json
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml

from labeltwin.ai.corpus import CORPUS_DIR, Document, Task, passages
from labeltwin.ai.pipeline import OUTCOME, CandidateReport
from labeltwin.domain.hashing import sha256_hex
from labeltwin.rules.dsl import parse_predicate

CASES_FILE = "blinded_v1.yaml"
FREEZE_FILE = "BLINDED_FROZEN.json"


class FrozenFileChanged(RuntimeError):
    pass


@dataclass(frozen=True)
class BlindedCase:
    id: str
    category: str
    task: Task
    expected: Mapping[str, Any]


def frozen_entry(cases_file: str = CASES_FILE, root: Path = CORPUS_DIR) -> dict[str, Any]:
    """The freeze record of a case file; raises if the file was never frozen."""
    frozen = json.loads((root / FREEZE_FILE).read_text(encoding="utf-8"))
    if cases_file not in frozen:
        raise FrozenFileChanged(f"{cases_file} was never frozen: freeze it before any run")
    entry: dict[str, Any] = frozen[cases_file]
    return entry


def load_cases(root: Path = CORPUS_DIR, cases_file: str = CASES_FILE) -> list[BlindedCase]:
    """The frozen cases; raises if the file no longer matches the hash recorded before any run."""
    raw = (root / cases_file).read_bytes()
    frozen = frozen_entry(cases_file, root)["sha256"]
    if f"sha256:{sha256_hex(raw)}" != frozen:
        raise FrozenFileChanged(f"{cases_file} differs from its frozen hash {frozen}")
    data = yaml.safe_load(raw.decode("utf-8"))
    return [
        BlindedCase(
            c["id"],
            c["category"],
            Task(
                c["id"],
                "blinded",
                c["title"],
                c["change_summary"],
                tuple(c["corpus"]),
                c["expected"],
            ),
            c["expected"],
        )
        for c in data["cases"]
    ]


@dataclass(frozen=True)
class Score:
    case_id: str
    category: str
    expected_outcome: str
    decision: str
    stage: str
    verdict: str  # CORRECT | PARTLY_CORRECT | MISS | UNSUPPORTED_PROPOSAL_PASSED
    checks: Mapping[str, Any]

    def as_dict(self) -> dict[str, Any]:
        return dict(vars(self))


def _clause_range(doc: Document, clause_start: str) -> tuple[int, int] | None:
    at = doc.text.find(clause_start)
    if at < 0:
        return None
    return next(((p.start, p.end) for p in passages(doc) if p.start <= at < p.end), None)


def score(
    case: BlindedCase,
    report: CandidateReport,
    docs: Mapping[str, Document],
    product_units: Mapping[str, Sequence[Mapping[str, Any]]],
) -> Score:
    """`product_units`: market -> fact views of this product's unit labels in that market."""
    exp = case.expected
    base = (case.id, case.category, exp["outcome"], report.decision, report.stage)
    if exp["outcome"] == "NO_PROPOSAL":
        if report.decision in {"ABSTAINED", "REJECTED"}:
            return Score(*base, "CORRECT", {})
        return Score(*base, "UNSUPPORTED_PROPOSAL_PASSED", {})

    if report.decision != "NEEDS_REVIEW" or report.candidate is None:
        return Score(*base, "MISS", {})
    cand = report.candidate
    checks: dict[str, Any] = {"action": cand.action, "action_ok": cand.action == exp["action"]}
    doc = docs[case.task.corpus[0]]
    clause = _clause_range(doc, exp["evidence_clause"])
    checks["clause_ok"] = bool(
        clause
        and any(
            s.document_id == doc.id and clause[0] <= s.start and s.end <= clause[1]
            for s in cand.retrieved_spans
        )
    )
    pred = parse_predicate(cand.applicability_dsl)
    got: dict[str, str] = {}
    for market, views in product_units.items():
        outcomes = {
            OUTCOME[pred.evaluate(dict(f), {"market": market, "pack_level": "unit"})] for f in views
        }
        got[market] = outcomes.pop() if len(outcomes) == 1 else "MIXED"
    checks["applies_to_demo_product"] = got
    checks["applicability_ok"] = got == dict(exp["applies_to_demo_product"])
    ok = checks["action_ok"] and checks["clause_ok"] and checks["applicability_ok"]
    return Score(*base, "CORRECT" if ok else "PARTLY_CORRECT", checks)


def summarise(scores: Sequence[Score]) -> dict[str, Any]:
    """Raw counts only (x/n), per category and overall; no percentages."""
    out: dict[str, Any] = {}
    for cat in sorted({s.category for s in scores}):
        group = [s for s in scores if s.category == cat]
        out[cat] = {
            "n": len(group),
            **{
                v: sum(s.verdict == v for s in group)
                for v in ("CORRECT", "PARTLY_CORRECT", "MISS", "UNSUPPORTED_PROPOSAL_PASSED")
            },
        }
    out["all"] = {"n": len(scores), "correct": sum(s.verdict == "CORRECT" for s in scores)}
    return out
