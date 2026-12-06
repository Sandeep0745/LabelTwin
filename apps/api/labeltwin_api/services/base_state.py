"""The state a change starts from (ADR-021): seeded files, earlier committed changes, releases.

Nothing here writes. Facts and rule versions roll forward in memory by re-applying the committed
change specs in commit order (files, stored snapshots and rule rows never change, I-2). Each
variant's starting label is its latest released revision from those changes, else revision C.

A change is never part of its own starting point, and only changes committed before it count, so
releasing its own labels does not alter its impact hash (commit, gate and ECO close stay stable).
Order comes from the hash-chained ledger: ECO_OPENED events for changes, RELEASED for revisions.
"""

from dataclasses import dataclass
from datetime import UTC, date, datetime
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from labeltwin.compiler.changes import apply_change, parse_change
from labeltwin.compiler.model import LabelElement, LabelState, VariantContext
from labeltwin.compiler.simulate import StartingPoint
from labeltwin.domain.catalog import ProductFamily
from labeltwin.domain.enums import LabelRevisionSource
from labeltwin.rules.loader import Dataset
from labeltwin.rules.schema import Rule
from labeltwin_api.db import models as m

COMMITTED = ("IMPACT_CONFIRMED", "AUTHORING", "RELEASED")
OPEN = ("IMPACT_CONFIRMED", "AUTHORING")
EVER_RELEASED = ("RELEASED", "SUPERSEDED")


@dataclass(frozen=True)
class StartingState:
    point: StartingPoint
    change_ids: tuple[str, ...]
    labels: dict[str, LabelState]
    label_revisions: dict[str, str]  # variant_id -> label revision row id

    def as_dict(self) -> dict[str, object]:
        return {"change_ids": list(self.change_ids), "label_revisions": self.label_revisions}


def aware(dt: datetime) -> datetime:
    """SQLite returns naive datetimes for timezone-aware columns; they were stored as UTC."""
    return dt if dt.tzinfo else dt.replace(tzinfo=UTC)


def _seq(session: Session, event_type: str, entity_ref: str) -> int | None:
    return session.scalars(
        select(m.AuditEvent.seq)
        .where(m.AuditEvent.event_type == event_type, m.AuditEvent.entity_ref == entity_ref)
        .order_by(m.AuditEvent.seq)
        .limit(1)
    ).first()


def committed_changes(
    session: Session, product_id: str, before_seq: int | None
) -> list[tuple[int, m.ChangeRequest]]:
    """Committed changes of the product in commit order, optionally only those before a seq."""
    out = []
    for cr in session.scalars(
        select(m.ChangeRequest).where(
            m.ChangeRequest.product_id == product_id, m.ChangeRequest.status.in_(COMMITTED)
        )
    ):
        seq = _seq(session, "ECO_OPENED", f"change:{cr.id}")
        if seq is not None and (before_seq is None or seq < before_seq):
            out.append((seq, cr))
    return sorted(out, key=lambda p: p[0])


def _element_state(rev: m.LabelRevision, ctx: VariantContext) -> LabelState:
    return LabelState(
        variant=ctx,
        revision=rev.revision,
        elements={
            e.stable_key: LabelElement(
                key=e.stable_key,
                element_type=e.element_type,
                value=e.value_json,
                justified_by=frozenset(e.justification_json),
                linked_facts=frozenset(e.linked_fact_keys_json or ()),
            )
            for e in rev.elements
        },
        reviewed_exceptions=frozenset(
            e.stable_key for e in rev.elements if e.approved_exception_id
        ),
    )


def apply_recorded(
    family: ProductFamily, rules: list[Rule], revision: str, cr: m.ChangeRequest
) -> tuple[ProductFamily, list[Rule]]:
    if cr.change_type != "pouch_design":
        return apply_change(family, rules, revision, parse_change(cr.proposed_json))
    return design_family(family, cr.proposed_json), rules


def design_family(family: ProductFamily, spec: dict[str, Any]) -> ProductFamily:
    scope = "unit:US-en"
    raw = family.model_dump()
    raw["skus"].append({**spec["sku"], "variant_scope": [scope]})
    for sku in raw["skus"]:
        if sku["id"] in spec["emphasize"]:
            sizes = set(sku.get("enlarged_header_scopes", []))
            if sku["id"] in spec.get("extra_large", []):
                sizes.add(scope)
            else:
                sizes.discard(scope)
            sku["enlarged_header_scopes"] = sorted(sizes)
            sku["prominent_headers"] = sorted(set(sku.get("prominent_headers", [])) | {scope})
    return ProductFamily.model_validate(raw)


def starting_state(
    session: Session,
    ds: Dataset,
    product_id: str,
    on: date,
    exclude: m.ChangeRequest | None = None,
) -> StartingState:
    """The state in effect on `on` that a change starts from. `exclude` is the change itself:
    when it is committed, only changes and releases recorded before its commit count."""
    cutoff = _seq(session, "ECO_OPENED", f"change:{exclude.id}") if exclude else None
    family, rules = ds.family, list(ds.rules)
    base_ids: list[str] = []
    in_effect_from: date | None = None
    labels, revisions = _seeded_labels(session, product_id)
    for _, cr in committed_changes(session, product_id, cutoff):
        if exclude is not None and cr.id == exclude.id:
            continue
        eff = aware(cr.effective_at).date()
        if eff > on:
            continue
        family, rules = apply_recorded(family, rules, ds.baseline.revision, cr)
        if cr.change_type == "pouch_design":
            ctx = VariantContext(cr.proposed_json["sku"]["id"], "unit", "US", "en")
            labels[ctx.variant_id] = LabelState(variant=ctx, revision="initial", elements={})
        base_ids.append(cr.id)
        in_effect_from = eff if in_effect_from is None else max(in_effect_from, eff)

    in_base = set(base_ids)
    released = select(m.AuditEvent).where(m.AuditEvent.event_type == "RELEASED")
    if cutoff is not None:
        released = released.where(m.AuditEvent.seq < cutoff)
    for ev in session.scalars(released.order_by(m.AuditEvent.seq)):
        rev = session.get(m.LabelRevision, ev.entity_ref.removeprefix("revision:"))
        if (
            rev is None  # deleted by a demo reset; the ledger keeps the event
            or rev.sandbox
            or rev.source != LabelRevisionSource.RENDERED
            or rev.status not in EVER_RELEASED
            or rev.variant_id not in labels
        ):
            continue
        if rev.change_request_id is None:
            if date.fromisoformat(ev.created_at[:10]) > on:
                continue
        elif rev.change_request_id not in in_base:
            continue
        labels[rev.variant_id] = _element_state(rev, labels[rev.variant_id].variant)
        revisions[rev.variant_id] = rev.id

    point = StartingPoint(family, tuple(rules), in_effect_from)
    return StartingState(point, tuple(base_ids), labels, revisions)


def _seeded_labels(
    session: Session, product_id: str
) -> tuple[dict[str, LabelState], dict[str, str]]:
    """Revision C as stored at seeding (hand-authored, ADR-012)."""
    labels: dict[str, LabelState] = {}
    revisions: dict[str, str] = {}
    rows = session.execute(
        select(m.LabelRevision, m.LabelVariant, m.PackLevelConfig)
        .join(m.LabelVariant, m.LabelVariant.id == m.LabelRevision.variant_id)
        .join(m.PackLevelConfig, m.PackLevelConfig.id == m.LabelVariant.pack_level_id)
        .join(m.Sku, m.Sku.id == m.LabelVariant.sku_id)
        .where(
            m.Sku.product_id == product_id, m.LabelRevision.source == LabelRevisionSource.BASELINE
        )
        .order_by(m.LabelRevision.id)
    ).all()
    for rev, variant, pack in rows:
        ctx = VariantContext(
            sku=variant.sku_id,
            pack_level=pack.level_name.value,
            market=variant.jurisdiction.value,
            language=variant.language,
        )
        state = _element_state(rev, ctx)
        # Seeded labels carry no reviewed exceptions (unchanged from before ADR-021).
        labels[ctx.variant_id] = LabelState(
            variant=ctx, revision=state.revision, elements=state.elements
        )
        revisions[ctx.variant_id] = rev.id
    return labels, revisions
