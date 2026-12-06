"""FR-48 (ADR-032): re-check of a saved regulation snapshot against a newer saved version.

Clause-by-clause comparison, the rules that cite each changed clause, and the safety limits: a
damaged or mismatched snapshot is never compared, typography alone is not a change, and a
SIMULATED version is always flagged as not law."""

import json
from pathlib import Path
from typing import Any

import pytest

from labeltwin.domain.hashing import content_hash
from labeltwin.rules.loader import DATA_DIR, load_dataset
from labeltwin.rules.source_recheck import (
    Snapshot,
    SnapshotError,
    cited_clauses,
    diff_text,
    list_versions,
    load_snapshot,
    recheck,
    snapshot_from_doc,
)

RX = "21 CFR 801.109 (b) The label bears: (1) The symbol statement “Rx only”."


def doc(excerpts: dict[str, str], **extra: Any) -> dict[str, Any]:
    d: dict[str, Any] = {
        "source_id": "ECFR-21-801",
        "provenance": "PUBLIC_VERIFIED_SOURCE",
        "title": "test",
        "retrieved_at": "2026-11-21T16:09:08+00:00",
        "excerpts": excerpts,
        "excerpts_sha256": content_hash(excerpts),
    }
    d.update(extra)
    return d


def snap(excerpts: dict[str, str], name: str = "ecfr-21-801.json", **extra: Any) -> Snapshot:
    return snapshot_from_doc(name, doc(excerpts, **extra))


BASE = {"801.1": "Name and place of business.", "801.109": RX, "801.30": "Exceptions."}
CITING = {"801.109": ("US-RX-ONLY@1.0",), "801.1": ("US-MFR-NAME-PLACE@1.0",)}


def codes(report: Any) -> set[tuple[str, str | None]]:
    return {(f.code, f.clause) for f in report.findings}


def test_identical_versions_find_no_change() -> None:
    """FR-48: the same text twice is no change, and nothing goes to review."""
    report = recheck(snap(BASE), snap(BASE, "v2.json"), CITING)
    assert report.verdict == "NO_CITED_CHANGE"
    assert {c.status for c in report.changes} == {"UNCHANGED"}
    assert report.findings == ()


def test_changed_cited_clause_names_the_rules_and_the_words() -> None:
    """FR-48: a cited clause that changed goes to review with every rule that cites it."""
    new = dict(BASE, **{"801.109": RX.replace("“Rx only”.", "“Rx only” in bold.")})
    report = recheck(snap(BASE), snap(new, "v2.json"), CITING)
    assert report.verdict == "REVIEW_REQUIRED"
    assert codes(report) == {("CITED_CLAUSE_CHANGED", "801.109")}
    change = next(c for c in report.changes if c.clause == "801.109")
    assert change.status == "CHANGED" and change.cited_by == ("US-RX-ONLY@1.0",)
    added = "".join(s.text for s in change.segments if s.op == "added")
    removed = "".join(s.text for s in change.segments if s.op == "removed")
    assert "in bold" in added and "bold" not in removed
    finding = report.findings[0]
    assert finding.severity == "REVIEW" and finding.rules == ("US-RX-ONLY@1.0",)


def test_typography_and_spacing_alone_are_not_a_change() -> None:
    """FR-48: a re-fetch that only changes quotes, dashes or spaces is reported, not reviewed."""
    new = dict(BASE, **{"801.109": RX.replace("“Rx only”", '"Rx  only"')})
    report = recheck(snap(BASE), snap(new, "v2.json"), CITING)
    assert report.verdict == "NO_CITED_CHANGE"
    assert codes(report) == {("FORMAT_ONLY_CHANGE", "801.109")}
    assert next(c for c in report.changes if c.clause == "801.109").status == "FORMAT_ONLY"


def test_removed_cited_clause_goes_to_review() -> None:
    new = {k: v for k, v in BASE.items() if k != "801.1"}
    report = recheck(snap(BASE), snap(new, "v2.json"), CITING)
    assert report.verdict == "REVIEW_REQUIRED"
    assert codes(report) == {("CITED_CLAUSE_REMOVED", "801.1")}
    assert next(c for c in report.changes if c.clause == "801.1").status == "REMOVED"


def test_uncited_and_added_clauses_are_information_only() -> None:
    new = dict(BASE, **{"801.30": "Exceptions, amended.", "801.45": "Direct marking."})
    report = recheck(snap(BASE), snap(new, "v2.json"), CITING)
    assert report.verdict == "NO_CITED_CHANGE"
    assert codes(report) == {("UNCITED_CLAUSE_CHANGED", "801.30"), ("CLAUSE_ADDED", "801.45")}
    assert all(f.severity == "INFO" for f in report.findings)


def test_rule_citing_a_clause_the_snapshot_lacks_is_flagged() -> None:
    citing = dict(CITING, **{"801.999": ("US-GHOST@1.0",)})
    report = recheck(snap(BASE), snap(BASE, "v2.json"), citing)
    assert report.verdict == "REVIEW_REQUIRED"
    assert codes(report) == {("CITATION_ANCHOR_MISSING", "801.999")}


def test_damaged_snapshot_is_never_compared() -> None:
    """FR-48: excerpts that no longer match their recorded hash cannot be trusted either way."""
    bad = snapshot_from_doc("v2.json", dict(doc(BASE), excerpts_sha256="sha256:" + "0" * 64))
    report = recheck(snap(BASE), bad, CITING)
    assert report.verdict == "CANNOT_COMPARE"
    assert codes(report) == {("SNAPSHOT_INTEGRITY_FAILED", None)}
    assert report.changes == ()


def test_versions_of_another_document_are_not_compared() -> None:
    other = snap(BASE, "v2.json", source_id="EU-MDR-2017-745")
    report = recheck(snap(BASE), other, CITING)
    assert report.verdict == "CANNOT_COMPARE"
    assert codes(report) == {("SOURCE_MISMATCH", None)}


def test_simulated_version_is_always_flagged() -> None:
    """Honesty rule: demo text must say it is not law, whatever the comparison finds."""
    report = recheck(snap(BASE), snap(BASE, "v2.json", provenance="SIMULATED"), CITING)
    assert codes(report) == {("SIMULATED_VERSION", None)}
    assert report.verdict == "NO_CITED_CHANGE"
    assert report.as_dict()["compared"]["provenance"] == "SIMULATED"


def test_diff_segments_rebuild_both_texts_exactly() -> None:
    old = "The label shall bear the  UDI. (b) Lot number."
    new = "The label must bear the UDI in plain text. (b) Lot number."
    segs = diff_text(old, new)
    assert "".join(s.text for s in segs if s.op != "added") == old
    assert "".join(s.text for s in segs if s.op != "removed") == new
    assert {s.op for s in segs} == {"same", "added", "removed"}


def test_diff_marks_only_the_inserted_words_not_neighbouring_punctuation() -> None:
    """Found in the browser check: an insertion after a closing quote marked the quoted word as
    removed and re-added. Punctuation is its own token, so only the new words are marked."""
    old = "The statement “℞ only” or the caution. [81 FR 38930, 2016]"
    new = (
        "The statement “℞ only”, placed on the panel, or the caution. "
        "[81 FR 38930, 2016; SIMULATED]"
    )
    segs = diff_text(old, new)
    assert not [s for s in segs if s.op == "removed"]
    assert [s.text for s in segs if s.op == "added"] == [", placed on the panel,", "; SIMULATED"]


def test_cited_clauses_reads_evidence_refs_for_one_file_only() -> None:
    refs = [
        ("US-UDI-LABEL@1.0", "data/sources/ecfr-21-801.json#801.20,801.40,801.30"),
        ("US-RX-ONLY@1.0", "data/sources/ecfr-21-801.json#801.109"),
        ("EU-LOT-NUMBER@1.0", "data/sources/eu-mdr-2017-745.json#Annex I 23.2"),
        ("NO-REF@1.0", None),
    ]
    assert cited_clauses(refs, "ecfr-21-801.json") == {
        "801.109": ("US-RX-ONLY@1.0",),
        "801.20": ("US-UDI-LABEL@1.0",),
        "801.30": ("US-UDI-LABEL@1.0",),
        "801.40": ("US-UDI-LABEL@1.0",),
    }


def test_load_snapshot_rejects_a_malformed_file(tmp_path: Path) -> None:
    path = tmp_path / "x.json"
    path.write_text(json.dumps({"source_id": "X"}), "utf-8")
    with pytest.raises(SnapshotError):
        load_snapshot(path)
    path.write_text("not json", "utf-8")
    with pytest.raises(SnapshotError):
        load_snapshot(path)


def test_list_versions_is_ordered_and_skips_other_files(tmp_path: Path) -> None:
    folder = tmp_path / "versions" / "ecfr-21-801"
    folder.mkdir(parents=True)
    for name, as_of in (("b.json", "2026-12-05"), ("a.json", "2026-12-01")):
        (folder / name).write_text(json.dumps(doc(BASE, as_of=as_of)), "utf-8")
    (folder / "notes.txt").write_text("x", "utf-8")
    versions = list_versions(tmp_path, "ecfr-21-801")
    assert [v.name for v in versions] == ["a.json", "b.json"]
    assert list_versions(tmp_path, "eu-mdr-2017-745") == []


def test_saved_demo_version_changes_only_the_rx_clause() -> None:
    """FR-48 on the real data: the SIMULATED eCFR version differs from the cited snapshot in
    801.109 only, and the active rule citing 801.109 is the Rx-only rule."""
    sources = DATA_DIR / "sources"
    cited = load_snapshot(sources / "ecfr-21-801.json")
    versions = list_versions(sources, "ecfr-21-801")
    assert versions and all(v.integrity_ok for v in versions)
    demo = versions[-1]
    assert demo.provenance == "SIMULATED" and demo.note and "not law" in demo.note.lower()
    refs = [(r.key, r.source.evidence_ref) for r in load_dataset().rules]
    report = recheck(cited, demo, cited_clauses(refs, "ecfr-21-801.json"))
    assert report.verdict == "REVIEW_REQUIRED"
    assert codes(report) == {("CITED_CLAUSE_CHANGED", "801.109"), ("SIMULATED_VERSION", None)}
    assert report.findings[0].rules == ("US-RX-ONLY@1.0",)
