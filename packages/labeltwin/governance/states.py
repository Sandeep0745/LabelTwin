"""Change and label-revision state machines (PROJECT.md §3.7; system_design.md §3.6; FR-50).

One vocabulary, two carriers:
  * a change request moves DRAFT -> SIMULATED -> IMPACT_CONFIRMED -> AUTHORING -> RELEASED;
  * each label revision it produces moves AUTHORING -> VALIDATING -> PENDING_RA -> PENDING_QA
    -> APPROVED -> RELEASED (-> SUPERSEDED).
Any transition not listed here is illegal; the API maps IllegalTransition to 409.
"""

from enum import StrEnum


class State(StrEnum):
    DRAFT = "DRAFT"
    SIMULATED = "SIMULATED"
    IMPACT_CONFIRMED = "IMPACT_CONFIRMED"
    AUTHORING = "AUTHORING"
    VALIDATING = "VALIDATING"
    PENDING_RA = "PENDING_RA"
    PENDING_QA = "PENDING_QA"
    APPROVED = "APPROVED"
    RELEASED = "RELEASED"
    NEEDS_CORRECTION = "NEEDS_CORRECTION"
    REJECTED = "REJECTED"
    ABSTAINED = "ABSTAINED"
    SUPERSEDED = "SUPERSEDED"


S = State
_CLOSE = {S.REJECTED, S.ABSTAINED}

CHANGE_TRANSITIONS: dict[State, frozenset[State]] = {
    S.DRAFT: frozenset({S.SIMULATED} | _CLOSE),
    S.SIMULATED: frozenset({S.IMPACT_CONFIRMED} | _CLOSE),
    S.IMPACT_CONFIRMED: frozenset({S.AUTHORING} | _CLOSE),
    S.AUTHORING: frozenset({S.RELEASED} | _CLOSE),
}

# NEEDS_CORRECTION is "back to AUTHORING": the revision can be re-verified once inputs are fixed,
# or replaced by a new draft. RELEASED revisions are never edited, only superseded.
REVISION_TRANSITIONS: dict[State, frozenset[State]] = {
    S.AUTHORING: frozenset({S.VALIDATING, S.NEEDS_CORRECTION} | _CLOSE),
    S.VALIDATING: frozenset({S.PENDING_RA, S.NEEDS_CORRECTION}),
    S.PENDING_RA: frozenset({S.PENDING_QA, S.VALIDATING, S.NEEDS_CORRECTION} | _CLOSE),
    S.PENDING_QA: frozenset({S.APPROVED, S.NEEDS_CORRECTION} | _CLOSE),
    S.APPROVED: frozenset({S.RELEASED, S.NEEDS_CORRECTION} | _CLOSE),
    S.NEEDS_CORRECTION: frozenset({S.VALIDATING} | _CLOSE),
    S.RELEASED: frozenset({S.SUPERSEDED}),
}

TERMINAL = frozenset({S.REJECTED, S.ABSTAINED, S.SUPERSEDED})


class IllegalTransition(ValueError):
    def __init__(self, kind: str, current: str, target: str) -> None:
        super().__init__(f"illegal {kind} transition {current} -> {target}")
        self.current, self.target = current, target


def _check(table: dict[State, frozenset[State]], kind: str, current: str, target: str) -> State:
    try:
        cur, tgt = State(current), State(target)
    except ValueError as exc:
        raise IllegalTransition(kind, current, target) from exc
    if tgt not in table.get(cur, frozenset()):
        raise IllegalTransition(kind, current, target)
    return tgt


def change_transition(current: str, target: str) -> State:
    return _check(CHANGE_TRANSITIONS, "change", current, target)


def revision_transition(current: str, target: str) -> State:
    return _check(REVISION_TRANSITIONS, "revision", current, target)
