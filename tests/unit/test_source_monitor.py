"""FR-48 / ADR-032: source monitoring intake. Candidates are validated, de-duplicated by excerpts
hash, compared clause by clause, and only ever queued for a human: rules never change."""

import copy
import hashlib
import json
import shutil
from datetime import date
from pathlib import Path
from typing import Any

import pytest

from labeltwin.domain.hashing import content_hash
from labeltwin.rules.loader import Dataset, load_dataset
from labeltwin.rules.source_monitor import MonitoredSource, due, intake

SRC = Path(__file__).resolve().parents[2] / "data" / "sources"
STEM = "ecfr-21-801"


@pytest.fixture(scope="module")
def ds() -> Dataset:
    return load_dataset()


@pytest.fixture
def sources(tmp_path: Path) -> Path:
    out = tmp_path / "sources"
    shutil.copytree(SRC, out)
    return out


def _refs(ds: Dataset) -> list[tuple[str, str | None]]:
    return [(r.key, r.source.evidence_ref) for r in ds.rules]


def _cited() -> dict[str, Any]:
    doc: dict[str, Any] = json.loads((SRC / f"{STEM}.json").read_text("utf-8"))
    return doc


def _rules_digest() -> str:
    h = hashlib.sha256()
    files = sorted((SRC.parent / "curated_rules").rglob("*.yaml"))
    assert files
    for p in files:
        h.update(p.read_bytes())
    return h.hexdigest()


def _edited(clause: str, extra: str) -> dict[str, Any]:
    doc = copy.deepcopy(_cited())
    doc["excerpts"][clause] = doc["excerpts"][clause] + extra
    doc["excerpts_sha256"] = content_hash(dict(doc["excerpts"]))
    doc["as_of"] = "2027-01-15"
    return doc


def test_schedule_lists_due_sources() -> None:
    srcs = [MonitoredSource("a", 30), MonitoredSource("b", 7), MonitoredSource("c")]
    today = date(2026, 12, 7)
    last = {"a": date(2026, 11, 20), "b": date(2026, 11, 30)}
    assert due(srcs, last, today) == ["b", "c"]


def test_identical_candidate_is_a_duplicate_and_not_saved(sources: Path, ds: Dataset) -> None:
    r = intake(sources, STEM, _cited(), _refs(ds), save=True)
    assert r.status == "DUPLICATE" and r.saved_as is None


def test_changed_cited_clause_is_queued_for_review_naming_rules(sources: Path, ds: Dataset) -> None:
    before = _rules_digest()
    clause = next(c for c, rules in _citing(ds).items() if rules)
    r = intake(sources, STEM, _edited(clause, " (amended)"), _refs(ds), save=True)
    assert r.status == "QUEUED_FOR_REVIEW", r.as_dict()
    assert any(clause in v for v in r.rules_to_review.values())
    assert r.as_dict()["rule_activation"].startswith("never automatic")
    assert (sources / "versions" / STEM / r.saved_as).is_file()  # type: ignore[operator]
    assert _rules_digest() == before  # no rule file touched
    again = intake(sources, STEM, _edited(clause, " (amended)"), _refs(ds), save=True)
    assert again.status == "DUPLICATE"


def test_a_new_uncited_clause_needs_no_rule_review(sources: Path, ds: Dataset) -> None:
    doc = copy.deepcopy(_cited())
    doc["excerpts"]["801.999-test"] = "A clause no rule cites."
    doc["excerpts_sha256"] = content_hash(dict(doc["excerpts"]))
    r = intake(sources, STEM, doc, _refs(ds))
    assert r.status == "NO_CITED_CHANGE", r.as_dict()
    assert r.rules_to_review == {}


def test_tampered_or_foreign_candidates_are_rejected(sources: Path, ds: Dataset) -> None:
    bad = _edited("801.109", " x")
    bad["excerpts_sha256"] = "sha256:" + "0" * 64
    assert intake(sources, STEM, bad, _refs(ds)).status == "REJECTED"
    other = _edited("801.109", " x")
    other["source_id"] = "SOMETHING-ELSE"
    assert intake(sources, STEM, other, _refs(ds)).status == "REJECTED"
    assert intake(sources, STEM, {"excerpts": {}}, _refs(ds)).status == "REJECTED"


def _citing(ds: Dataset) -> dict[str, tuple[str, ...]]:
    from labeltwin.rules.source_recheck import cited_clauses

    return cited_clauses(_refs(ds), f"{STEM}.json")
