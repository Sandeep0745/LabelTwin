"""T4 governance core: state machine, release gate (one negative test per condition), ledger,
evidence pack (FR-50…FR-55; I-5)."""

import dataclasses
import io
import json
import zipfile
from typing import Any

import pytest

from labeltwin.evidence.pack import build_pack, verify_pack
from labeltwin.governance.gate import ApprovalSnapshot, GateSnapshot, Hashes, release_allowed
from labeltwin.governance.ledger import (
    GENESIS,
    Anchor,
    LedgerEvent,
    chain_hash,
    check_anchors,
    verify_chain,
)
from labeltwin.governance.states import (
    IllegalTransition,
    change_transition,
    revision_transition,
)

H = Hashes("sha256:" + "a" * 64, "sha256:rules", "sha256:facts", "sha256:phrases")


def approval(role: str, actor: str, **kw: Any) -> ApprovalSnapshot:
    base: dict[str, Any] = dict(
        role=role,
        actor_id=actor,
        decision="APPROVE",
        signed=H,
        verifier_version="verify-0.1.0",
        validation_run_id="val-1",
        actor_role_now=role,
        actor_enabled_now=True,
    )
    base.update(kw)
    return ApprovalSnapshot(**base)


GOOD = GateSnapshot(
    state="APPROVED",
    sandbox=False,
    current=H,
    validated=H,
    revision_phrase_hash=H.phrases,
    latest_validation_run_id="val-1",
    verifier_version="verify-0.1.0",
    blocking_findings=0,
    unresolved_unknown_or_conflict=0,
    unresolved_judgment=0,
    unapproved_phrases=0,
    unmet_obligations=0,
    value_drift=0,
    orphan_unexcepted=0,
    justification_drift_unreviewed=0,
    authoring_issues=0,
    approvals=(approval("RA", "ra"), approval("QA", "qa")),
)


def codes(s: GateSnapshot) -> set[str]:
    return {r.code for r in release_allowed(s).reasons}


def test_gate_allows_the_complete_case() -> None:
    """FR-53: every condition met -> release allowed, no reasons."""
    assert release_allowed(GOOD).allowed and codes(GOOD) == set()


R = dataclasses.replace
OTHER = "sha256:" + "b" * 64
NEGATIVE = {
    "sandbox": (R(GOOD, sandbox=True), "SANDBOX_REVISION"),
    "not approved state": (R(GOOD, state="PENDING_QA"), "STATE_NOT_APPROVED"),
    "never verified": (R(GOOD, validated=None, latest_validation_run_id=None), "NOT_VERIFIED"),
    "stale artifact": (R(GOOD, current=R(H, artifact=OTHER)), "STALE_ARTIFACT"),
    "missing artifact": (R(GOOD, current=R(H, artifact=None)), "STALE_ARTIFACT"),
    "stale rules": (R(GOOD, current=R(H, ruleset="sha256:new")), "STALE_RULESET"),
    "stale facts": (R(GOOD, current=R(H, facts="sha256:new")), "STALE_FACTS"),
    "stale phrases": (R(GOOD, current=R(H, phrases="sha256:new")), "STALE_PHRASES"),
    "blocking finding": (R(GOOD, blocking_findings=1), "BLOCKING_FINDINGS"),
    "unknown/conflict": (
        R(GOOD, unresolved_unknown_or_conflict=1),
        "UNRESOLVED_UNKNOWN_OR_CONFLICT",
    ),
    "unapproved phrase": (R(GOOD, unapproved_phrases=1), "UNAPPROVED_PHRASE"),
    "unmet obligation": (R(GOOD, unmet_obligations=1), "UNMET_OBLIGATION"),
    "value drift": (R(GOOD, value_drift=1), "VALUE_DRIFT"),
    "orphan": (R(GOOD, orphan_unexcepted=1), "ORPHAN_NOT_EXCEPTED"),
    "justification drift": (
        R(GOOD, justification_drift_unreviewed=1),
        "JUSTIFICATION_DRIFT_UNREVIEWED",
    ),
    "coverage": (R(GOOD, authoring_issues=1), "COVERAGE_INCOMPLETE"),
    "no RA": (R(GOOD, approvals=(approval("QA", "qa"),)), "MISSING_RA_APPROVAL"),
    "no QA": (R(GOOD, approvals=(approval("RA", "ra"),)), "MISSING_QA_APPROVAL"),
    "RA rejected last": (
        R(GOOD, approvals=(approval("RA", "ra"), approval("RA", "ra", decision="REJECT"))),
        "MISSING_RA_APPROVAL",
    ),
    "RA lost role": (
        R(GOOD, approvals=(approval("RA", "ra", actor_role_now="ENGINEER"), approval("QA", "qa"))),
        "RA_NOT_AUTHORIZED",
    ),
    "QA disabled": (
        R(GOOD, approvals=(approval("RA", "ra"), approval("QA", "qa", actor_enabled_now=False))),
        "QA_NOT_AUTHORIZED",
    ),
    "RA signed other artifact": (
        R(
            GOOD,
            approvals=(approval("RA", "ra", signed=R(H, artifact=OTHER)), approval("QA", "qa")),
        ),
        "STALE_RA_APPROVAL",
    ),
    "QA signed old phrases": (
        R(GOOD, approvals=(approval("RA", "ra"), approval("QA", "qa", signed=R(H, phrases="x")))),
        "STALE_QA_APPROVAL",
    ),
    "QA signed before re-verify": (
        R(GOOD, approvals=(approval("RA", "ra"), approval("QA", "qa", validation_run_id="val-0"))),
        "STALE_QA_APPROVAL_RUN",
    ),
    "same signer": (R(GOOD, approvals=(approval("RA", "x"), approval("QA", "x"))), "SAME_SIGNER"),
    "judgment without RA": (
        R(GOOD, unresolved_judgment=1, approvals=(approval("QA", "qa"),)),
        "JUDGMENT_NOT_REVIEWED",
    ),
    "impact changed": (R(GOOD, impact_changed=True), "IMPACT_CHANGED"),
}


@pytest.mark.parametrize("case", NEGATIVE, ids=list(NEGATIVE))
def test_each_gate_condition_blocks_on_its_own(case: str) -> None:
    """FR-53: one negative test per condition; each fails safely with its own reason code."""
    snap, code = NEGATIVE[case]
    result = release_allowed(snap)
    assert not result.allowed and code in codes(snap)


def test_change_and_revision_state_machines() -> None:
    """FR-50: the legal path works; anything else raises IllegalTransition."""
    path = ["DRAFT", "SIMULATED", "IMPACT_CONFIRMED", "AUTHORING", "RELEASED"]
    for a, b in zip(path, path[1:], strict=False):
        assert change_transition(a, b) == b
    rpath = ["AUTHORING", "VALIDATING", "PENDING_RA", "PENDING_QA", "APPROVED", "RELEASED"]
    for a, b in zip(rpath, rpath[1:], strict=False):
        assert revision_transition(a, b) == b
    assert revision_transition("RELEASED", "SUPERSEDED") == "SUPERSEDED"
    for a, b in [
        ("PENDING_RA", "APPROVED"),  # skipping QA
        ("AUTHORING", "RELEASED"),
        ("RELEASED", "AUTHORING"),  # released labels are never edited
        ("REJECTED", "PENDING_RA"),
        ("PENDING_QA", "VALIDATING"),  # re-verify after RA signed would void the signature
        ("APPROVED", "NO_SUCH_STATE"),
    ]:
        with pytest.raises(IllegalTransition):
            revision_transition(a, b)
    with pytest.raises(IllegalTransition):
        change_transition("SIMULATED", "AUTHORING")  # drafting needs a committed impact


def _chain(n: int) -> list[tuple[LedgerEvent, str, str]]:
    rows, prev = [], GENESIS
    for i in range(1, n + 1):
        e = LedgerEvent(i, f"revision:r{i}", "ra", "SIGNATURE", {"to": "PENDING_QA"}, f"t{i}")
        h = chain_hash(prev, e)
        rows.append((e, prev, h))
        prev = h
    return rows


def test_ledger_chain_verifies_and_detects_tampering() -> None:
    """FR-54: a mutated copy of a ledger event fails verification at that event."""
    rows = _chain(4)
    assert verify_chain(rows).ok
    e, prev, h = rows[2]
    tampered = rows[:2] + [(dataclasses.replace(e, payload={"to": "APPROVED"}), prev, h)] + rows[3:]
    report = verify_chain(tampered)
    assert not report.ok and report.first_bad_seq == 3
    relinked = rows[:2] + [(e, "f" * 64, h)] + rows[3:]
    assert verify_chain(relinked).first_bad_seq == 3
    assert not verify_chain(rows[:1] + rows[2:]).ok  # a deleted event breaks the sequence


def test_evidence_pack_manifest_verifies_and_detects_changes() -> None:
    """FR-55: the manifest hashes verify; any edited, missing or extra file is reported."""
    files = {"a.json": b'{"x": 1}\n', "artwork/label.pdf": b"%PDF-demo"}
    pack = build_pack(files, {"revision_id": "rev-1"})
    assert verify_pack(pack) == []
    assert build_pack(files, {"revision_id": "rev-1"}) == pack  # deterministic

    def rewrite(edit: dict[str, bytes | None]) -> bytes:
        src, buf = zipfile.ZipFile(io.BytesIO(pack)), io.BytesIO()
        with zipfile.ZipFile(buf, "w") as out:
            for name in src.namelist():
                data = edit.get(name, src.read(name))
                if data is not None:
                    out.writestr(name, data)
            for name, data in edit.items():
                if name not in src.namelist() and data is not None:
                    out.writestr(name, data)
        return buf.getvalue()

    assert verify_pack(rewrite({"a.json": b'{"x": 2}\n'})) == ["a.json: hash mismatch"]
    assert verify_pack(rewrite({"artwork/label.pdf": None})) == [
        "artwork/label.pdf: listed but missing"
    ]
    assert verify_pack(rewrite({"extra.txt": b"hi"})) == ["extra.txt: not listed in the manifest"]
    manifest = json.loads(zipfile.ZipFile(io.BytesIO(pack)).read("manifest.json"))
    manifest["files"]["a.json"]["sha256"] = "sha256:" + "0" * 64
    problems = verify_pack(rewrite({"manifest.json": json.dumps(manifest).encode()}))
    assert "manifest file list does not match its own content hash" in problems


def test_truncated_tail_passes_the_chain_but_fails_an_anchor() -> None:
    """FR-54 (fix 9, 7 Dec): deleting the LAST events leaves a self-consistent chain; only an
    anchor recorded outside the database (seq, hash) shows the truncation or a rewrite."""
    rows = _chain(4)
    hashes = {e.seq: h for e, _, h in rows}
    anchor = Anchor(4, hashes[4], "release:rev-x")
    truncated = rows[:3]
    chain_only = verify_chain(truncated)
    assert chain_only.ok  # the blind spot this fix closes
    cut = {e.seq: h for e, _, h in truncated}
    report = check_anchors(chain_only, cut, [anchor])
    assert not report.ok and report.first_bad_seq == 4 and "truncated" in (report.problem or "")
    rewritten = check_anchors(verify_chain(rows), {**hashes, 4: "f" * 64}, [anchor])
    assert not rewritten.ok and "rewritten" in (rewritten.problem or "")
    fine = check_anchors(verify_chain(rows), hashes, [anchor, Anchor(2, hashes[2])])
    assert fine.ok and fine.anchors_checked == 2
