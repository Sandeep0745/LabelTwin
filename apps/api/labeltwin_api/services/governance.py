"""Governance service: commit, signatures, release gate, demo reset (FR-50…FR-57; I-5, I-6).

Every action re-derives the current hashes from the stored file and today's inputs; nothing is
trusted from the client except which artifact hash the signer says they reviewed.
"""

import secrets
from collections.abc import Callable
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session
from sqlalchemy.orm.exc import StaleDataError

from labeltwin.compiler.changes import ChangeError
from labeltwin.compiler.closure import closure_diff
from labeltwin.compiler.model import (
    JUSTIFICATION_DRIFT,
    ORPHAN_REVIEW,
    UNMET,
    VALUE_DRIFT,
    LabelElement,
    LabelState,
    UnresolvedKind,
)
from labeltwin.domain.enums import Role
from labeltwin.domain.hashing import bytes_hash, content_hash
from labeltwin.governance.gate import (
    ApprovalSnapshot,
    GateResult,
    GateSnapshot,
    Hashes,
    release_allowed,
)
from labeltwin.governance.states import IllegalTransition
from labeltwin.rules.loader import Dataset
from labeltwin_api import signing
from labeltwin_api.auth import check_password
from labeltwin_api.db import models as m
from labeltwin_api.routes.errors import ApiError
from labeltwin_api.seed import SeedRefused, seed_demo
from labeltwin_api.services import labels as lsvc
from labeltwin_api.services import ledger
from labeltwin_api.services.base_state import OPEN, aware, committed_changes
from labeltwin_api.services.changes import check_in_sync, impact_now, missing_wording
from labeltwin_api.services.workflow import WorkflowError, move_change, move_revision
from labeltwin_api.storage import ArtifactNotFound, LocalArtifactStore

DECISIONS = {
    "APPROVE": None,  # role-dependent target
    "REJECT": "REJECTED",
    "NEEDS_CORRECTION": "NEEDS_CORRECTION",
    "ABSTAIN": "ABSTAINED",
}
MEANING = {
    "RA": "RA review: label content checked against the scoped, AI-provisional demo rules",
    "QA": "QA review: verified artifact and evidence reviewed for demo release",
}


def guard[T](fn: Callable[[], T]) -> T:
    """Map service errors to typed API errors (system_design §5)."""
    try:
        return fn()
    except WorkflowError as exc:
        raise ApiError(exc.status, exc.code, exc.message, exc.details) from exc
    except IllegalTransition as exc:
        raise ApiError(409, "ILLEGAL_TRANSITION", str(exc)) from exc
    except StaleDataError as exc:
        raise ApiError(409, "CONCURRENT_UPDATE", "another action changed this record") from exc
    except lsvc.LabelError as exc:
        status = 404 if "not found" in str(exc) else 422
        raise ApiError(status, "NOT_FOUND" if status == 404 else "LABEL_ERROR", str(exc)) from exc
    except ChangeError as exc:
        raise ApiError(422, "CHANGE_INVALID", str(exc)) from exc
    except ArtifactNotFound as exc:
        raise ApiError(404, "ARTIFACT_NOT_FOUND", str(exc)) from exc


# ---- commit ----


def _current_impact_hash(session: Session, ds: Dataset, cr: m.ChangeRequest) -> str:
    if cr.change_type == "pouch_design":
        return content_hash(cr.report_json)
    return impact_now(session, ds, cr).impact_hash


def _check_change_order(session: Session, cr: m.ChangeRequest) -> None:
    """ADR-021 (d), (e): one open change per product, and no commit dated before a prior one."""
    committed = [c for _, c in committed_changes(session, cr.product_id, None) if c.id != cr.id]
    in_flight = [c.id for c in committed if c.status in OPEN]
    if in_flight:
        raise WorkflowError(
            409,
            "CHANGE_IN_FLIGHT",
            "another change of this product is still open: release or finish it first",
            {"open_changes": in_flight},
        )
    later = [c.id for c in committed if aware(c.effective_at) > aware(cr.effective_at)]
    if later:
        raise WorkflowError(
            409,
            "EFFECTIVE_BEFORE_PRIOR_CHANGE",
            "a committed change takes effect after this one; dry-run replay is still allowed",
            {"later_changes": later},
        )


def commit_change(session: Session, ds: Dataset, user: m.User, change_id: str) -> dict[str, Any]:
    cr = session.get(m.ChangeRequest, change_id)
    if cr is None:
        raise lsvc.LabelError(f"change {change_id!r} not found")
    if problems := check_in_sync(session, ds):
        raise WorkflowError(409, "DATASET_OUT_OF_SYNC", "; ".join(problems[:5]))
    _check_change_order(session, cr)
    now_hash = _current_impact_hash(session, ds, cr)
    if now_hash != cr.impact_hash:
        raise WorkflowError(
            409,
            "IMPACT_CHANGED",
            "inputs changed since simulation: simulate again before committing",
            {"simulated": cr.impact_hash, "now": now_hash},
        )
    # Wording approved after the commit would change the confirmed impact, so it comes first.
    if cr.change_type != "pouch_design" and (
        missing := missing_wording(impact_now(session, ds, cr), ds)
    ):
        names = ", ".join(f"{w['phrase_key']} ({w['language']})" for w in missing)
        raise WorkflowError(
            409,
            "WORDING_MISSING",
            f"no text in the phrase library yet: {names}. Draft it in the Wording Assistant, have "
            "an RA approve it, then simulate again",
            {"missing_wording": missing},
        )
    move_change(session, cr, "IMPACT_CONFIRMED", user.id, "CHANGE_COMMITTED")
    eco = m.EcoRecord(
        id=f"eco-{change_id.removeprefix('chg-')}",
        change_request_id=change_id,
        expected_impact_hash=cr.impact_hash,
        status="OPEN",
        opened_by=user.id,
    )
    session.add(eco)
    ledger.append(
        session,
        f"change:{change_id}",
        user.id,
        "ECO_OPENED",
        {"eco_id": eco.id, "expected_impact_hash": cr.impact_hash},
    )
    session.commit()
    return {"change_id": change_id, "status": cr.status, "eco_id": eco.id, "impact_hash": now_hash}


# ---- gate ----


def _latest_run(session: Session, rev_id: str) -> m.ValidationRun | None:
    return session.scalars(
        select(m.ValidationRun)
        .where(m.ValidationRun.revision_id == rev_id)
        .order_by(m.ValidationRun.started_at.desc(), m.ValidationRun.id.desc())
    ).first()


def _approvals(session: Session, rev_id: str) -> list[m.Approval]:
    return list(
        session.scalars(
            select(m.Approval)
            .where(m.Approval.revision_id == rev_id)
            .order_by(m.Approval.signed_at, m.Approval.id)
        )
    )


def current_hashes(
    session: Session, ds: Dataset, store: LocalArtifactStore, rev: m.LabelRevision
) -> tuple[lsvc.Authored, Hashes]:
    family, rules, on = lsvc._inputs(ds, session, rev.change_request_id)
    ctx = lsvc._context(session, rev.variant_id)
    a = lsvc.author(ds, family, rules, ctx, on, lsvc.layout_of(rev))
    artifact = None
    if rev.artifact_hash:
        try:
            artifact = bytes_hash(store.get(rev.artifact_hash, "pdf"))
        except ArtifactNotFound:
            artifact = None
    return a, Hashes(artifact, a.compiled.ruleset_hash, a.compiled.facts_hash, lsvc.phrase_hash(ds))


def gate_snapshot(
    session: Session, ds: Dataset, store: LocalArtifactStore, rev: m.LabelRevision
) -> GateSnapshot:
    a, now = current_hashes(session, ds, store, rev)
    run = _latest_run(session, rev.id)
    label = LabelState(
        variant=a.ctx,
        revision=rev.revision,
        elements={
            e.stable_key: LabelElement(
                e.stable_key, e.element_type, e.value_json, frozenset(e.justification_json)
            )
            for e in rev.elements
        },
        reviewed_exceptions=frozenset(
            e.stable_key for e in rev.elements if e.approved_exception_id
        ),
    )
    closure = closure_diff(a.compiled, label).issues
    kinds = [u.kind for u in a.compiled.unresolved]
    approvals = []
    for ap in _approvals(session, rev.id):
        signer = session.get(m.User, ap.actor_id)
        approvals.append(
            ApprovalSnapshot(
                role=ap.role,
                actor_id=ap.actor_id,
                decision=ap.decision,
                signed=Hashes(
                    ap.signed_artifact_hash,
                    ap.signed_ruleset_hash,
                    ap.signed_facts_hash,
                    ap.signed_phrase_hash,
                ),
                verifier_version=ap.verifier_version,
                validation_run_id=ap.validation_run_id,
                actor_role_now=signer.role.value if signer else None,
                actor_enabled_now=bool(signer and signer.disabled_at is None),
            )
        )
    impact_changed = False
    if rev.change_request_id:
        eco = session.scalars(
            select(m.EcoRecord).where(m.EcoRecord.change_request_id == rev.change_request_id)
        ).first()
        cr = session.get(m.ChangeRequest, rev.change_request_id)
        impact_changed = (
            eco is None
            or cr is None
            or _current_impact_hash(session, ds, cr) != eco.expected_impact_hash
        )
        if cr and cr.change_type == "pouch_design":
            approved_pdf = cr.report_json["decision"]["accepted_hashes"].get(rev.variant_id)
            impact_changed |= (
                not a.rendered
                or a.rendered.artifact_hash != approved_pdf
                or now.artifact != approved_pdf
            )
    # A standalone draft of the same pouch cannot release around the active design decision.
    open_designs = session.scalars(
        select(m.ChangeRequest).where(
            m.ChangeRequest.product_id == ds.family.product_id,
            m.ChangeRequest.change_type == "pouch_design",
            m.ChangeRequest.status.in_(OPEN),
        )
    )
    impact_changed |= any(
        change.id != rev.change_request_id
        and rev.variant_id in change.report_json["decision"]["accepted_hashes"]
        for change in open_designs
    )
    return GateSnapshot(
        state=rev.status,
        sandbox=rev.sandbox,
        current=now,
        validated=None
        if run is None
        else Hashes(run.artifact_hash, run.ruleset_hash, run.facts_hash, rev.phrase_hash),
        revision_phrase_hash=rev.phrase_hash,
        latest_validation_run_id=run.id if run else None,
        verifier_version=run.verifier_version if run else None,
        blocking_findings=sum(f.severity == "blocking" for f in run.findings) if run else 0,
        unresolved_unknown_or_conflict=sum(
            k in {UnresolvedKind.UNKNOWN, UnresolvedKind.CONFLICT} for k in kinds
        ),
        unresolved_judgment=sum(k == UnresolvedKind.JUDGMENT_REQUIRED for k in kinds),
        unapproved_phrases=sum(
            bool(s.phrase_key) and s.phrase_status != "APPROVED_FOR_DEMO" for s in a.plan.slots
        ),
        unmet_obligations=len(closure[UNMET]),
        value_drift=len(closure[VALUE_DRIFT]),
        orphan_unexcepted=len(closure[ORPHAN_REVIEW]),
        justification_drift_unreviewed=len(closure[JUSTIFICATION_DRIFT]),
        authoring_issues=len(a.plan.issues)
        + int(a.rendered is None or a.rendered.template_hash != rev.template_hash),
        approvals=tuple(approvals),
        impact_changed=impact_changed,
    )


def gate(
    session: Session, ds: Dataset, store: LocalArtifactStore, rev_id: str
) -> tuple[GateSnapshot, GateResult]:
    rev = lsvc._revision(session, rev_id)
    snap = gate_snapshot(session, ds, store, rev)
    return snap, release_allowed(snap)


def gate_view(
    session: Session, ds: Dataset, store: LocalArtifactStore, rev_id: str
) -> dict[str, Any]:
    snap, result = gate(session, ds, store, rev_id)
    return {
        "revision_id": rev_id,
        "state": snap.state,
        **result.as_dict(),
        "current_hashes": vars(snap.current),
        "validated_hashes": vars(snap.validated) if snap.validated else None,
        # ADR-037 (a): pack levels released together with this one, and whether each is ready
        "release_set": [
            {
                "revision_id": other.id,
                "variant_id": other.variant_id,
                "state": other.status,
                "ready": release_allowed(gate_snapshot(session, ds, store, other)).allowed,
            }
            for other in release_set(session, lsvc._revision(session, rev_id))
        ]
        + [
            {"revision_id": None, "variant_id": vid, "state": "NOT_DRAFTED", "ready": False}
            for vid in undrafted_levels(session, lsvc._revision(session, rev_id))
        ],
        "wording": "Gate passing means the selected checks and demo sign-offs are in place; "
        "it is not a compliance determination.",
    }


# ---- signatures ----


def decide(
    session: Session,
    ds: Dataset,
    store: LocalArtifactStore,
    user: m.User,
    rev_id: str,
    decision: str,
    reason: str,
    password: str,
    artifact_hash: str,
) -> dict[str, Any]:
    role = user.role.value
    if role not in MEANING:
        raise WorkflowError(403, "ROLE_DENIED", "only RA and QA users sign")
    if decision not in DECISIONS:
        raise WorkflowError(422, "BAD_DECISION", f"decision must be one of {sorted(DECISIONS)}")
    if not check_password(user, password):
        raise WorkflowError(401, "SIGNATURE_FAILED", "password re-entry failed; nothing was signed")
    rev = lsvc._revision(session, rev_id)
    if rev.sandbox:
        raise WorkflowError(409, "SANDBOX_REVISION", "sandbox revisions cannot be signed")
    stage = "PENDING_RA" if role == "RA" else "PENDING_QA"
    if rev.status != stage:
        raise WorkflowError(
            409, "WRONG_STAGE", f"revision is {rev.status}; {role} signs at {stage}"
        )
    _, now = current_hashes(session, ds, store, rev)
    if artifact_hash != rev.artifact_hash or now.artifact != rev.artifact_hash:
        raise WorkflowError(
            409,
            "STALE_ARTIFACT",
            "the artifact you reviewed is not the stored, recorded artifact",
            {"you_reviewed": artifact_hash, "recorded": rev.artifact_hash, "stored": now.artifact},
        )
    run = _latest_run(session, rev.id)
    if run is None or run.artifact_hash != rev.artifact_hash:
        raise WorkflowError(409, "NOT_VERIFIED", "verify this artifact before signing")
    if (now.ruleset, now.facts, now.phrases) != (run.ruleset_hash, run.facts_hash, rev.phrase_hash):
        raise WorkflowError(409, "STALE_INPUTS", "rules, facts or phrases changed: re-verify first")
    if role == "QA":
        ra = [a for a in _approvals(session, rev.id) if a.role == "RA" and a.decision == "APPROVE"]
        if ra and ra[-1].actor_id == user.id:
            raise WorkflowError(409, "SAME_SIGNER", "RA and QA must be different people")
    approval = m.Approval(
        id=f"apr-{secrets.token_hex(6)}",
        revision_id=rev.id,
        role=role,
        actor_id=user.id,
        decision=decision,
        meaning=MEANING[role],
        reason=reason,
        signed_artifact_hash=now.artifact,
        signed_ruleset_hash=now.ruleset,
        signed_facts_hash=now.facts,
        signed_phrase_hash=now.phrases,
        verifier_version=run.verifier_version,
        validation_run_id=run.id,
        signed_at=datetime.now(UTC),
    )
    session.add(approval)
    signing.sign(session, user, password, approval)  # ADR-052: only with the re-entered password
    target = DECISIONS[decision] or ("PENDING_QA" if role == "RA" else "APPROVED")
    manifestation = signature_manifestation(approval, user)
    move_revision(session, rev, target, user.id, "SIGNATURE", manifestation)
    session.commit()
    return {"revision_id": rev.id, "status": rev.status, "signature": manifestation}


def signature_manifestation(a: m.Approval, user: m.User | None) -> dict[str, Any]:
    """Stored and shown as a 'Part 11-style demonstration control', never 'Part 11 compliant'."""
    return {
        "approval_id": a.id,
        "actor_id": a.actor_id,
        "display_name": user.display_name if user else None,
        "role": a.role,
        "decision": a.decision,
        "meaning": a.meaning,
        "reason": a.reason,
        "signed_at_utc": a.signed_at.isoformat() if a.signed_at else None,
        "artifact_hash": a.signed_artifact_hash,
        "ruleset_hash": a.signed_ruleset_hash,
        "facts_hash": a.signed_facts_hash,
        "phrase_hash": a.signed_phrase_hash,
        "verifier_version": a.verifier_version,
        "validation_run_id": a.validation_run_id,
        # ADR-052: checkable outside the app with the signer's public key
        "algorithm": signing.ALGORITHM if a.signature else None,
        "signing_key_id": a.signing_key_id,
        "manifest_hash": a.manifest_hash,
        "signature": a.signature,
        "control": "Part 11-style demonstration control (not a validated e-signature)",
    }


def approvals_view(session: Session, rev_id: str) -> list[dict[str, Any]]:
    return [
        {
            **signature_manifestation(a, session.get(m.User, a.actor_id)),
            "public_key": signing.public_record(session, a)["public_key"],
            "signature_check": signing.check(session, a),
        }
        for a in _approvals(session, rev_id)
    ]


# ---- release ----


def release(
    session: Session, ds: Dataset, store: LocalArtifactStore, user: m.User, rev_id: str
) -> dict[str, Any]:
    rev = lsvc._revision(session, rev_id)
    change = session.get(m.ChangeRequest, rev.change_request_id) if rev.change_request_id else None
    release_risk = {}
    if change and change.change_type == "pouch_design":
        report = change.report_json["comparison"]
        if scope := report.get("risk_family_hash"):
            from labeltwin_api.services.shelf_risk import approved_shelf_gate

            gate = approved_shelf_gate(session, scope, report["proofs"], report["proposal_id"])
            check = gate(change.report_json["decision"]["selected_layout"])
            frozen = change.report_json["decision"].get("forecast_hashes")
            if frozen and set(frozen) != {r["forecast_hash"] for r in check["approval_records"]}:
                check["accepted"] = False
                check["reasons"].append("FORECAST_SET_CHANGED")
            selected_hash = change.report_json["decision"]["accepted_hashes"].get(rev.variant_id)
            if (
                selected_hash != rev.artifact_hash
                or selected_hash not in check["selected_artwork"].values()
            ):
                check["accepted"] = False
                check["reasons"].append("SELECTED_ARTWORK_MISMATCH")
            release_risk = {"shelf_risk": check}
            if not check["accepted"]:
                ledger.append(session, f"revision:{rev.id}", user.id, "RELEASE_REFUSED", check)
                session.commit()
                raise WorkflowError(
                    409, "RISK_APPROVAL_STALE", "The shelf requires a current risk decision.", check
                )
    # ADR-052: a signature that no longer checks out (a changed row, key or signature) blocks the
    # release of this label and of every label that would go out with it.
    broken = [
        {"approval_id": a.id, "revision_id": r.id}
        for r in [rev, *release_set(session, rev)]
        for a in _approvals(session, r.id)
        if signing.check(session, a) == "INVALID"
    ]
    if broken:
        ledger.append(session, f"revision:{rev.id}", user.id, "RELEASE_REFUSED", {"broken": broken})
        session.commit()
        raise WorkflowError(
            409,
            "SIGNATURE_INVALID",
            "a signature does not match what was signed",
            {"broken": broken},
        )
    snap = gate_snapshot(session, ds, store, rev)
    result = release_allowed(snap)
    if not result.allowed:
        ledger.append(
            session,
            f"revision:{rev.id}",
            user.id,
            "RELEASE_REFUSED",
            {"state": rev.status, "reasons": [r.code for r in result.reasons]},
        )
        session.commit()
        raise WorkflowError(
            409,
            "GATE_BLOCKED",
            "release refused by the gate",
            {"reasons": [r.as_dict() for r in result.reasons]},
        )
    # ADR-037 (a): the other pack levels of this SKU/market/language drafted by the same change
    # go out together with this one, or not at all.
    members = [
        (other, gate_snapshot(session, ds, store, other)) for other in release_set(session, rev)
    ]
    pending: list[dict[str, Any]] = [
        {
            "revision_id": other.id,
            "variant_id": other.variant_id,
            "state": other.status,
            "reasons": [r.code for r in release_allowed(s).reasons],
        }
        for other, s in members
        if not release_allowed(s).allowed
    ] + [
        {"revision_id": None, "variant_id": vid, "state": "NOT_DRAFTED", "reasons": ["NOT_DRAFTED"]}
        for vid in undrafted_levels(session, rev)
    ]
    if pending:
        ledger.append(
            session,
            f"revision:{rev.id}",
            user.id,
            "RELEASE_REFUSED",
            {"state": rev.status, "reasons": ["CROSS_LEVEL_NOT_READY"], "pending": pending},
        )
        session.commit()
        raise WorkflowError(
            409,
            "CROSS_LEVEL_NOT_READY",
            "Release the pack levels of this SKU together: draft, verify and sign "
            + ", ".join(p["variant_id"] for p in pending)
            + " first.",
            {"pending": pending},
        )
    for target, target_snap, risk in [(rev, snap, release_risk)] + [(o, s, {}) for o, s in members]:
        for old in session.scalars(
            select(m.LabelRevision).where(
                m.LabelRevision.variant_id == target.variant_id,
                m.LabelRevision.status == "RELEASED",
                m.LabelRevision.id != target.id,
            )
        ):
            move_revision(session, old, "SUPERSEDED", user.id, "SUPERSEDED", {"by": target.id})
        extra = {"release_set": [rev.id] + [o.id for o, _ in members]} if members else {}
        move_revision(
            session,
            target,
            "RELEASED",
            user.id,
            "RELEASED",
            {"artifact_hash": target.artifact_hash, **vars(target_snap.current), **risk, **extra},
        )
    change_closed = _maybe_close_change(session, ds, rev, user)
    session.commit()
    # Witness the head outside the database, so deleting the latest events is detectable.
    ledger.anchor(session, ledger.anchors_file(store.root), f"release:{rev.id}")
    return {
        "revision_id": rev.id,
        "status": rev.status,
        "change_released": change_closed,
        "released_with": [o.id for o, _ in members],
    }


def _level_key(variant_id: str) -> tuple[str, str] | None:
    """SKU and market-language of a variant id `<sku>:<pack level>:<market>-<language>`."""
    parts = variant_id.split(":")
    return (parts[0], parts[2]) if len(parts) == 3 else None


def undrafted_levels(session: Session, rev: m.LabelRevision) -> list[str]:
    """ADR-037 (a): other pack levels of rev's SKU, market and language that rev's change
    affects but that have no revision in the change yet (drafting only the pouch is not enough)."""
    if not rev.change_request_id or rev.sandbox:
        return []
    cr = session.get(m.ChangeRequest, rev.change_request_id)
    key = _level_key(rev.variant_id)
    affected = (
        [v["variant_id"] for v in ((cr.report_json or {}).get("affected") or [])] if cr else []
    )
    drafted = set(
        session.scalars(
            select(m.LabelRevision.variant_id).where(
                m.LabelRevision.change_request_id == rev.change_request_id,
                m.LabelRevision.sandbox.is_(False),
            )
        )
    )
    return [
        vid
        for vid in affected
        if vid != rev.variant_id and _level_key(vid) == key and vid not in drafted
    ]


def release_set(session: Session, rev: m.LabelRevision) -> list[m.LabelRevision]:
    """ADR-037 (a): unreleased revisions of the SAME change for the other pack levels of rev's
    SKU, market and language (the latest revision per variant). Empty outside a change."""
    if not rev.change_request_id or rev.sandbox:
        return []
    key = _level_key(rev.variant_id)
    latest: dict[str, m.LabelRevision] = {}
    for other in session.scalars(
        select(m.LabelRevision)
        .where(
            m.LabelRevision.change_request_id == rev.change_request_id,
            m.LabelRevision.sandbox.is_(False),
            m.LabelRevision.variant_id != rev.variant_id,
        )
        .order_by(m.LabelRevision.created_at, m.LabelRevision.revision)
    ):
        if key is not None and _level_key(other.variant_id) == key:
            latest[other.variant_id] = other
    return [r for r in latest.values() if r.status not in ("RELEASED", "SUPERSEDED")]


def _maybe_close_change(session: Session, ds: Dataset, rev: m.LabelRevision, user: m.User) -> bool:
    if not rev.change_request_id:
        return False
    cr = session.get(m.ChangeRequest, rev.change_request_id)
    assert cr is not None
    impacted = set(lsvc.impacted_variants(session, cr.id))
    released = set(
        session.scalars(
            select(m.LabelRevision.variant_id).where(
                m.LabelRevision.change_request_id == cr.id,
                m.LabelRevision.status == "RELEASED",
                m.LabelRevision.sandbox.is_(False),
            )
        )
    )
    session.flush()
    if not impacted <= released | {rev.variant_id} or cr.status != "AUTHORING":
        return False
    move_change(session, cr, "RELEASED", user.id, "CHANGE_RELEASED")
    eco = session.scalars(select(m.EcoRecord).where(m.EcoRecord.change_request_id == cr.id)).one()
    eco.actual_impact_hash = _current_impact_hash(session, ds, cr)
    eco.status = "CLOSED"
    eco.closed_at = datetime.now(UTC)
    ledger.append(
        session,
        f"change:{cr.id}",
        user.id,
        "ECO_CLOSED",
        {"eco_id": eco.id, "actual_impact_hash": eco.actual_impact_hash},
    )
    return True


# ---- demo reset ----


def demo_reset(session: Session, ds: Dataset, user: m.User, allowed: bool) -> dict[str, Any]:
    if user.role != Role.OPERATOR:
        raise WorkflowError(403, "ROLE_DENIED", "only an operator may reset the demo")
    if not allowed:
        raise WorkflowError(403, "RESET_DISABLED", "demo reset is disabled in this environment")
    try:
        has_ruler = session.get(m.Product, "WR-83") is not None
        report = seed_demo(session, ds, reset=True, actor_id=user.id, include_ruler=has_ruler)
    except SeedRefused as exc:  # pragma: no cover - reset=True never refuses
        raise WorkflowError(409, "SEED_REFUSED", str(exc)) from exc
    return {"counts": report.counts, "rule_status": report.rule_status}
