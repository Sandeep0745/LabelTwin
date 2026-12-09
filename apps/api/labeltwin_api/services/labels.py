"""Label drafting and verification service (FR-30…FR-44).

Drafting: compile the candidate state (after a COMMITTED change, or the current state) -> slots ->
render -> store the PDF/PNG by hash -> record a RENDERED revision in AUTHORING. A layout that cannot
fit at the minimum font size goes straight to NEEDS_CORRECTION with no artifact.

Verification never trusts metadata stored next to the artifact: it re-derives what is required
from the change, facts and rules, then checks the STORED file against that and its recorded hash.
A revision records the inputs it was authored from; if they changed since, verification blocks
(make a new draft). Every state change writes its ledger event in the same transaction.
"""

import secrets
from dataclasses import dataclass, replace
from datetime import UTC, date, datetime
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from labeltwin.authoring.layout_spec import LayoutSpec
from labeltwin.authoring.redline import diff_elements, overlay
from labeltwin.authoring.render import LayoutBlocked, RenderedLabel, render_label
from labeltwin.authoring.slots import DEMO_PRODUCTION, NON_OBLIGATION_KEYS, SlotPlan, plan_variant
from labeltwin.compiler.coverage import coverage_gaps
from labeltwin.compiler.model import CompiledSet, RuleSet, VariantContext
from labeltwin.compiler.simulate import compile_variant
from labeltwin.domain.catalog import ProductFamily
from labeltwin.domain.enums import LabelRevisionSource
from labeltwin.domain.hashing import content_hash
from labeltwin.rules.loader import Dataset
from labeltwin.verification.verify import Finding, ValidationReport, verify_label
from labeltwin_api.db import models as m
from labeltwin_api.services.base_state import StartingState, apply_recorded, aware, starting_state
from labeltwin_api.services.ledger import append as ledger_append
from labeltwin_api.services.workflow import WorkflowError, move_change, move_revision
from labeltwin_api.storage import LocalArtifactStore

PRODUCTION = DEMO_PRODUCTION


class LabelError(ValueError):
    pass


@dataclass(frozen=True)
class Authored:
    ctx: VariantContext
    compiled: CompiledSet
    facts: dict[str, Any]
    plan: SlotPlan
    rendered: RenderedLabel | None
    blocked_reason: str | None


def starting_state_for(ds: Dataset, session: Session, change_id: str | None) -> StartingState:
    """ADR-021: a change's own starting point; without a change, the state in effect today."""
    if change_id is None:
        return starting_state(session, ds, ds.family.product_id, datetime.now(UTC).date())
    cr = session.get(m.ChangeRequest, change_id)
    if cr is None:
        raise LabelError(f"change {change_id!r} not found")
    return starting_state(session, ds, cr.product_id, aware(cr.effective_at).date(), exclude=cr)


def _inputs(
    ds: Dataset, session: Session, change_id: str | None
) -> tuple[ProductFamily, RuleSet, date]:
    start = starting_state_for(ds, session, change_id).point
    if change_id is None:
        return start.family, RuleSet.active(start.rules), datetime.now(UTC).date()
    cr = session.get(m.ChangeRequest, change_id)
    assert cr is not None  # starting_state_for checked
    family, rules = apply_recorded(start.family, list(start.rules), ds.baseline.revision, cr)
    return family, RuleSet.active(rules), aware(cr.effective_at).date()


def _context(session: Session, variant_id: str) -> VariantContext:
    v = session.get(m.LabelVariant, variant_id)
    if v is None:
        raise LabelError(f"variant {variant_id!r} not found")
    pack = session.get(m.PackLevelConfig, v.pack_level_id)
    assert pack is not None
    return VariantContext(v.sku_id, pack.level_name.value, v.jurisdiction.value, v.language)


@dataclass(frozen=True)
class ChosenLayout:
    """FR-67: the layout a person picked and the file they saw it as."""

    spec: LayoutSpec | None  # None: they picked the standard layout
    artifact_hash: str


def layout_of(rev: m.LabelRevision) -> LayoutSpec | None:
    """A revision is always rebuilt with the layout it was drafted with."""
    return LayoutSpec.model_validate(rev.layout_json) if rev.layout_json else None


def _scope(ctx: VariantContext) -> str:
    return f"{ctx.pack_level}:{ctx.market}-{ctx.language}"


def check_layout_free(
    session: Session, family: ProductFamily, ctx: VariantContext, change_id: str | None
) -> None:
    """A family design review compares whole rendered pouches (ADR-026), so its result must not be
    undone by choosing another layout for one of them."""
    cr = session.get(m.ChangeRequest, change_id) if change_id else None
    reviewed = _scope(ctx) in family.sku(ctx.sku).prominent_headers
    if reviewed or (cr is not None and cr.change_type == "pouch_design"):
        raise WorkflowError(
            409,
            "LAYOUT_CONTROLLED",
            "the design of this label was decided in a family design review; change it there",
        )


def check_draftable(session: Session, change_id: str | None) -> None:
    cr = session.get(m.ChangeRequest, change_id) if change_id else None
    if cr is not None and cr.status not in {"IMPACT_CONFIRMED", "AUTHORING"}:
        raise WorkflowError(
            409,
            "CHANGE_NOT_CONFIRMED",
            f"change is {cr.status}: commit (confirm) its impact before drafting labels",
        )


def author(
    ds: Dataset,
    family: ProductFamily,
    rules: RuleSet,
    ctx: VariantContext,
    on: date,
    layout: LayoutSpec | None = None,
) -> Authored:
    rev = ds.baseline.revision
    compiled = compile_variant(family, rev, ctx, rules, on)
    facts = family.fact_view(ctx.sku, rev, ctx.pack_level)
    template = ds.templates[ctx.pack_level]
    plan = plan_variant(ds, family, compiled, facts)
    if plan.issues:
        return Authored(
            ctx, compiled, facts, plan, None, "; ".join(f"{k}: {msg}" for k, msg in plan.issues)
        )
    try:
        key = _scope(ctx)
        prominent = key in family.sku(ctx.sku).prominent_headers
        extra = 5 if key in family.sku(ctx.sku).enlarged_header_scopes else 3
        rendered = render_label(plan, template, prominent, extra, layout)
        return Authored(ctx, compiled, facts, plan, rendered, None)
    except LayoutBlocked as exc:
        return Authored(ctx, compiled, facts, plan, None, str(exc))


def phrase_hash(ds: Dataset) -> str:
    return content_hash(ds.library.model_dump(mode="json"))


def draft(
    session: Session,
    ds: Dataset,
    store: LocalArtifactStore,
    variant_ids: list[str],
    change_id: str | None,
    actor_id: str | None = None,
    chosen: ChosenLayout | None = None,
) -> list[dict[str, Any]]:
    family, rules, on = _inputs(ds, session, change_id)
    check_draftable(session, change_id)
    if change_id is not None:
        cr = session.get(m.ChangeRequest, change_id)
        assert cr is not None  # _inputs checked
        if cr.status == "IMPACT_CONFIRMED":
            move_change(session, cr, "AUTHORING", actor_id, "AUTHORING_STARTED")
    p_hash = phrase_hash(ds)
    out = []
    for vid in variant_ids:
        ctx = _context(session, vid)
        if chosen is not None:
            check_layout_free(session, family, ctx, change_id)
        layout = chosen.spec if chosen else None
        a = author(ds, family, rules, ctx, on, layout)
        rev_id = f"rev-{secrets.token_hex(5)}"
        r = a.rendered
        if change_id and cr and cr.change_type == "pouch_design":
            expected = cr.report_json["decision"]["accepted_hashes"].get(vid)
            if r is None or r.artifact_hash != expected:
                raise WorkflowError(
                    409, "STALE_DESIGN", "The draft differs from the selected Studio proof."
                )
        if chosen is not None and (r is None or r.artifact_hash != chosen.artifact_hash):
            raise WorkflowError(
                409,
                "STALE_LAYOUT",
                "the label changed after this layout was suggested; ask for new suggestions",
            )
        elements = [s for s in a.plan.slots]
        session.add(
            m.LabelRevision(
                id=rev_id,
                variant_id=vid,
                revision=f"draft-{rev_id[4:]}",
                source=LabelRevisionSource.RENDERED,
                status="AUTHORING",
                artifact_uri=f"store:{r.artifact_hash}.pdf" if r else None,
                artifact_hash=r.artifact_hash if r else None,
                preview_hash=r.preview_hash if r else None,
                product_snapshot_hash=a.compiled.facts_hash,
                facts_hash=a.compiled.facts_hash,
                ruleset_hash=a.compiled.ruleset_hash,
                phrase_hash=p_hash,
                renderer_version=r.renderer_version if r else None,
                template_hash=r.template_hash if r else None,
                font_size=r.layout.font_size if r else None,
                blocked_reason=a.blocked_reason,
                layout_json=layout.model_dump(mode="json") if layout else None,
                change_request_id=change_id,
                content_hash=content_hash([[s.element_key, s.kind, s.text] for s in elements]),
            )
        )
        session.flush()
        if r is not None:
            store.put(r.pdf, "pdf")
            store.put(r.png, "png")
            bbox = {p.element_key: list(p.bbox) for p in r.layout.placed}
            for s in elements:
                session.add(
                    m.LabelElementRow(
                        id=f"{rev_id}:{s.element_key}",
                        revision_id=rev_id,
                        stable_key=s.element_key,
                        element_type=s.kind,
                        value_json=s.value,
                        bbox_json=bbox.get(s.element_key),
                        # ADR-021 (i): the facts behind the obligation, so where-used (B2)
                        # still has links when this label becomes the next starting point.
                        linked_fact_keys_json=sorted(
                            a.compiled.obligations[s.element_key].fact_keys
                            if s.element_key in a.compiled.obligations
                            else ()
                        ),
                        justification_json=list(s.justifications),
                        approved_exception_id=("NON_OBLIGATION:M-11" if not s.obligation else None),
                    )
                )
        rev_row = session.get(m.LabelRevision, rev_id)
        assert rev_row is not None
        ledger_payload = {
            "variant_id": vid,
            "change_id": change_id,
            "artifact_hash": rev_row.artifact_hash,
            "ruleset_hash": rev_row.ruleset_hash,
            "facts_hash": rev_row.facts_hash,
            "phrase_hash": p_hash,
        }
        if layout is not None:
            ledger_payload["layout"] = rev_row.layout_json
        ledger_append(session, f"revision:{rev_id}", actor_id, "REVISION_DRAFTED", ledger_payload)
        if r is None:
            move_revision(
                session,
                rev_row,
                "NEEDS_CORRECTION",
                actor_id,
                "LAYOUT_BLOCKED",
                {"reason": a.blocked_reason},
            )
        out.append(
            {
                "revision_id": rev_id,
                "variant_id": vid,
                "status": rev_row.status,
                "artifact_hash": r.artifact_hash if r else None,
                "font_size": r.layout.font_size if r else None,
                "blocked_reason": a.blocked_reason,
            }
        )
    session.commit()
    return out


def impacted_variants(session: Session, change_id: str) -> list[str]:
    cr = session.get(m.ChangeRequest, change_id)
    if cr is None:
        raise LabelError(f"change {change_id!r} not found")
    return [v["variant_id"] for v in cr.report_json["affected"]]


VERIFIABLE = {"AUTHORING", "PENDING_RA", "NEEDS_CORRECTION"}


def verify_revision(
    session: Session,
    ds: Dataset,
    store: LocalArtifactStore,
    rev_id: str,
    actor_id: str | None = None,
) -> dict[str, Any]:
    rev = _revision(session, rev_id)
    if not rev.artifact_hash:
        raise LabelError("this revision has no artifact (layout blocked)")
    if rev.sandbox:
        raise WorkflowError(409, "SANDBOX_REVISION", "sandbox revisions are verified on injection")
    if rev.status not in VERIFIABLE:
        raise WorkflowError(
            409,
            "ILLEGAL_TRANSITION",
            f"revision is {rev.status}: re-verifying now would void signatures; draft a new one",
        )
    family, rules, on = _inputs(ds, session, rev.change_request_id)
    a = author(ds, family, rules, _context(session, rev.variant_id), on, layout_of(rev))
    if a.rendered is None:
        raise LabelError(f"cannot re-derive the expected layout: {a.blocked_reason}")
    pdf = store.get(rev.artifact_hash, "pdf")
    report = verify_label(
        pdf,
        a.plan,
        a.rendered.layout,
        a.compiled,
        a.facts,
        PRODUCTION,
        expected_artifact_hash=rev.artifact_hash,
        known_symbols=[s.key for s in ds.library.symbols],
    )
    report = _with_input_drift(report, rev, a, phrase_hash(ds))
    gaps = gap_findings(ds, family, rules, a.ctx, on)
    report = replace(report, findings=report.findings + gaps)
    _record_run(session, rev, report, a, actor_id)
    return {"revision_id": rev_id, "status": rev.status, **report.as_dict()}


def gap_findings(
    ds: Dataset, family: ProductFamily, rules: RuleSet, ctx: VariantContext, on: date
) -> tuple[Finding, ...]:
    """ADR-038: known regulatory requirements that no active rule covers go to review, so a label
    that passes the active checks does not look complete."""
    return tuple(
        Finding(
            "REQUIREMENT_NOT_IN_FORCE",
            None,
            "review",
            f"{gap.title} ({gap.citation}): reviewed rule {gap.rule} applies to this label but has "
            "not been added yet, so nothing checks it; add it in the Impact Workspace",
            list(gap.elements),
        )
        for gap in coverage_gaps(family, ds.baseline.revision, ctx, rules, on)
    )


def _with_input_drift(
    report: ValidationReport, rev: m.LabelRevision, a: Authored, current_phrases: str
) -> ValidationReport:
    """The artifact must have been authored from today's rules, facts and phrase library."""
    drift = [
        (name, recorded, now)
        for name, recorded, now in (
            ("rules", rev.ruleset_hash, a.compiled.ruleset_hash),
            ("facts", rev.facts_hash, a.compiled.facts_hash),
            ("phrases", rev.phrase_hash, current_phrases),
            ("layout", rev.template_hash, a.rendered.template_hash if a.rendered else None),
        )
        if recorded != now
    ]
    extra = tuple(
        Finding(
            "INPUTS_CHANGED_SINCE_DRAFT",
            None,
            "blocking",
            f"the {name} changed after this label was drafted; draft a new revision",
            recorded,
            now,
        )
        for name, recorded, now in drift
    )
    return replace(report, findings=report.findings + extra) if extra else report


def _record_run(
    session: Session,
    rev: m.LabelRevision,
    report: ValidationReport,
    a: Authored,
    actor_id: str | None,
) -> None:
    run_id = f"val-{secrets.token_hex(6)}"
    session.add(
        m.ValidationRun(
            id=run_id,
            revision_id=rev.id,
            artifact_hash=report.artifact_hash,
            ruleset_hash=a.compiled.ruleset_hash,
            facts_hash=a.compiled.facts_hash,
            verifier_version=report.verifier_version,
            finished_at=datetime.now(UTC),
            verdict=report.verdict,
            decoded_json=report.decoded,
        )
    )
    session.flush()
    for i, f in enumerate(report.findings):
        session.add(
            m.ValidationFinding(
                id=f"{run_id}:{i}",
                run_id=run_id,
                seq=i,
                check_id=f.check_id,
                element_key=f.element_key,
                severity=f.severity,
                message=f.message,
                expected_json=f.expected,
                actual_json=f.actual,
            )
        )
    move_revision(session, rev, "VALIDATING", actor_id, "VERIFICATION_RUN", {"run_id": run_id})
    move_revision(
        session,
        rev,
        "NEEDS_CORRECTION" if report.verdict == "BLOCKED" else "PENDING_RA",
        actor_id,
        "VERIFICATION_RESULT",
        {
            "run_id": run_id,
            "verdict": report.verdict,
            "artifact_hash": report.artifact_hash,
            "blocking": [f.check_id for f in report.blocking()],
        },
    )
    session.commit()


def _revision(session: Session, rev_id: str) -> m.LabelRevision:
    rev = session.get(m.LabelRevision, rev_id)
    if rev is None or rev.source != LabelRevisionSource.RENDERED:
        raise LabelError(f"rendered revision {rev_id!r} not found")
    return rev


def detail(session: Session, rev_id: str) -> dict[str, Any]:
    rev = _revision(session, rev_id)
    latest = session.scalars(
        select(m.ValidationRun)
        .where(m.ValidationRun.revision_id == rev_id)
        .order_by(m.ValidationRun.started_at.desc())
    ).first()
    return {
        "revision_id": rev.id,
        "variant_id": rev.variant_id,
        "revision": rev.revision,
        "status": rev.status,
        "sandbox": rev.sandbox,
        "change_request_id": rev.change_request_id,
        "artifact_hash": rev.artifact_hash,
        "preview_hash": rev.preview_hash,
        "ruleset_hash": rev.ruleset_hash,
        "facts_hash": rev.facts_hash,
        "phrase_hash": rev.phrase_hash,
        "template_hash": rev.template_hash,
        "renderer_version": rev.renderer_version,
        "font_size": rev.font_size,
        "blocked_reason": rev.blocked_reason,
        "layout": rev.layout_json,
        "elements": [
            {
                "key": e.stable_key,
                "kind": e.element_type,
                "value": e.value_json,
                "bbox": e.bbox_json,
                "justified_by": e.justification_json,
                "exception": e.approved_exception_id,
            }
            for e in rev.elements
        ],
        "latest_validation": None
        if latest is None
        else {
            "run_id": latest.id,
            "verdict": latest.verdict,
            "artifact_hash": latest.artifact_hash,
        },
    }


def findings(session: Session, rev_id: str) -> dict[str, Any]:
    _revision(session, rev_id)
    run = session.scalars(
        select(m.ValidationRun)
        .where(m.ValidationRun.revision_id == rev_id)
        .order_by(m.ValidationRun.started_at.desc())
    ).first()
    if run is None:
        return {"revision_id": rev_id, "verdict": None, "findings": []}
    return {
        "revision_id": rev_id,
        "run_id": run.id,
        "verdict": run.verdict,
        "decoded": run.decoded_json,
        "findings": [
            {
                "check_id": f.check_id,
                "element_key": f.element_key,
                "severity": f.severity,
                "message": f.message,
                "expected": f.expected_json,
                "actual": f.actual_json,
            }
            for f in run.findings
        ],
    }


def redline(
    session: Session, ds: Dataset, store: LocalArtifactStore, rev_id: str, image: bool
) -> dict[str, Any] | bytes:
    rev = _revision(session, rev_id)
    # ADR-021: compare against the label this revision starts from (its change's starting point).
    base_id = starting_state_for(ds, session, rev.change_request_id).label_revisions.get(
        rev.variant_id
    )
    baseline = session.get(m.LabelRevision, base_id) if base_id else None
    new = {
        e.stable_key: e.value_json for e in rev.elements if e.stable_key not in NON_OBLIGATION_KEYS
    }
    old = (
        {
            e.stable_key: e.value_json
            for e in baseline.elements
            if baseline.source == LabelRevisionSource.BASELINE
            or e.stable_key not in NON_OBLIGATION_KEYS
        }
        if baseline
        else {}
    )
    red = diff_elements(new, old)
    # Text can change while the required element stays the same, e.g. the date in the barcode after
    # a new shelf life. The impact calculation stored those differences with the change.
    printed: dict[str, Any] = {
        i.element_key: i.proof_refs_json["printed_changes"]
        for i in session.scalars(
            select(m.ImpactItem).where(
                m.ImpactItem.change_request_id == rev.change_request_id,
                m.ImpactItem.variant_id == rev.variant_id,
                m.ImpactItem.delta_type == "PRINTED_CHANGED",
            )
        )
    }
    if not image:
        return {
            "revision_id": rev_id,
            "against": baseline.id if baseline else None,
            **red.as_dict(),
            "printed": printed,
        }
    if not rev.preview_hash:
        raise LabelError("this revision has no preview (layout blocked)")
    family, rules, on = _inputs(ds, session, rev.change_request_id)
    a = author(ds, family, rules, _context(session, rev.variant_id), on, layout_of(rev))
    if a.rendered is None:
        raise LabelError(str(a.blocked_reason))
    layout = a.rendered.layout
    boxed = replace(red, changed=tuple(sorted({*red.changed, *printed})))
    return overlay(store.get(rev.preview_hash, "png"), layout, boxed)
