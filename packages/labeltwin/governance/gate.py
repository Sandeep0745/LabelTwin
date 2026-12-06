"""Release gate: a pure function over immutable snapshots (PROJECT.md §3.7; FR-52, FR-53; I-5).

Release is allowed IF AND ONLY IF every condition below holds. Each failing condition produces
one reason with a stable code, so the UI can show exactly why a label is blocked and each code
has its own negative test (tests/unit/test_governance.py).
"""

from collections.abc import Sequence
from dataclasses import dataclass, field
from typing import Any

from labeltwin.governance.states import State


@dataclass(frozen=True)
class Hashes:
    artifact: str | None
    ruleset: str | None
    facts: str | None
    phrases: str | None


@dataclass(frozen=True)
class ApprovalSnapshot:
    """One signature manifestation, plus the signer's CURRENT account state."""

    role: str  # role recorded at signing
    actor_id: str
    decision: str  # APPROVE | REJECT | NEEDS_CORRECTION | ABSTAIN
    signed: Hashes
    verifier_version: str
    validation_run_id: str
    actor_role_now: str | None  # None if the account no longer exists
    actor_enabled_now: bool


@dataclass(frozen=True)
class GateSnapshot:
    state: str
    sandbox: bool
    current: Hashes  # re-derived now from the stored file and today's inputs
    validated: Hashes | None  # recorded by the latest validation run (None: never verified)
    revision_phrase_hash: str | None  # phrase library hash the artifact was authored with
    latest_validation_run_id: str | None
    verifier_version: str | None
    blocking_findings: int
    unresolved_unknown_or_conflict: int
    unresolved_judgment: int
    unapproved_phrases: int
    unmet_obligations: int
    value_drift: int
    orphan_unexcepted: int
    justification_drift_unreviewed: int
    authoring_issues: int
    approvals: Sequence[ApprovalSnapshot] = field(default_factory=tuple)
    impact_changed: bool = False  # the change's impact differs from what was confirmed


@dataclass(frozen=True)
class GateReason:
    code: str
    message: str

    def as_dict(self) -> dict[str, str]:
        return {"code": self.code, "message": self.message}


@dataclass(frozen=True)
class GateResult:
    allowed: bool
    reasons: tuple[GateReason, ...]

    def as_dict(self) -> dict[str, Any]:
        return {"allowed": self.allowed, "reasons": [r.as_dict() for r in self.reasons]}


def _latest(approvals: Sequence[ApprovalSnapshot], role: str) -> ApprovalSnapshot | None:
    mine = [a for a in approvals if a.role == role]
    return mine[-1] if mine else None


def release_allowed(s: GateSnapshot) -> GateResult:
    r: list[GateReason] = []

    def no(code: str, message: str) -> None:
        r.append(GateReason(code, message))

    if s.sandbox:
        no("SANDBOX_REVISION", "sandbox (judge-mode) revisions can never be released")
    if s.state != State.APPROVED:
        no("STATE_NOT_APPROVED", f"revision is {s.state}; release needs APPROVED")

    # The artifact and its inputs are exactly what was verified.
    v = s.validated
    if v is None or s.latest_validation_run_id is None:
        no("NOT_VERIFIED", "the artifact has no validation run")
    else:
        if s.current.artifact is None or s.current.artifact != v.artifact:
            no("STALE_ARTIFACT", "the stored file differs from the verified artifact")
        if s.current.ruleset != v.ruleset:
            no("STALE_RULESET", "active rules changed after verification")
        if s.current.facts != v.facts:
            no("STALE_FACTS", "product facts changed after verification")
    if s.current.phrases != s.revision_phrase_hash:
        no("STALE_PHRASES", "the phrase library changed after this label was authored")

    # Content conditions.
    counts = [
        (s.blocking_findings, "BLOCKING_FINDINGS", "blocking verification finding(s)"),
        (s.unresolved_unknown_or_conflict, "UNRESOLVED_UNKNOWN_OR_CONFLICT", "UNKNOWN/CONFLICT"),
        (s.unapproved_phrases, "UNAPPROVED_PHRASE", "phrase(s) not approved"),
        (s.unmet_obligations, "UNMET_OBLIGATION", "required element(s) missing"),
        (s.value_drift, "VALUE_DRIFT", "element value(s) differ from the requirement"),
        (s.orphan_unexcepted, "ORPHAN_NOT_EXCEPTED", "extra content not approved as exception"),
        (
            s.justification_drift_unreviewed,
            "JUSTIFICATION_DRIFT_UNREVIEWED",
            "element(s) justified by different rules than recorded",
        ),
        (s.authoring_issues, "COVERAGE_INCOMPLETE", "obligation(s) could not be authored"),
    ]
    for n, code, what in counts:
        if n:
            no(code, f"{n} {what}")

    # Signatures: RA then QA, distinct people, bound to the current hashes and validation run.
    ra, qa = _latest(s.approvals, "RA"), _latest(s.approvals, "QA")
    for role, a in (("RA", ra), ("QA", qa)):
        if a is None or a.decision != "APPROVE":
            no(f"MISSING_{role}_APPROVAL", f"no current {role} approval")
            continue
        if a.actor_role_now != role or not a.actor_enabled_now:
            no(f"{role}_NOT_AUTHORIZED", f"the {role} signer is no longer an enabled {role} user")
        if a.signed != s.current:
            no(f"STALE_{role}_APPROVAL", f"{role} signed different artifact/rules/facts/phrases")
        if a.validation_run_id != s.latest_validation_run_id or (
            a.verifier_version != s.verifier_version
        ):
            no(f"STALE_{role}_APPROVAL_RUN", f"{role} signed before the latest verification")
    if s.unresolved_judgment and (ra is None or ra.decision != "APPROVE"):
        no("JUDGMENT_NOT_REVIEWED", "judgment-required item(s) need an RA decision")
    if ra and qa and ra.decision == qa.decision == "APPROVE" and ra.actor_id == qa.actor_id:
        no("SAME_SIGNER", "RA and QA approvals must come from different people")
    if s.impact_changed:
        no("IMPACT_CHANGED", "the change's impact differs from the confirmed impact")
    return GateResult(not r, tuple(r))
