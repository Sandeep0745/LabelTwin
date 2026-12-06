"""Rule-based release risk ranking of label variants (FR-49, ADR-033). Read-only and advisory.

Signals per variant, as of today:
  - open obligations: closure of what the rules require now against the label in effect
    (UNMET, VALUE_DRIFT, JUSTIFICATION_DRIFT, ORPHAN_REVIEW), the same comparison the gate makes;
  - unresolved compiler items (UNKNOWN / CONFLICT, JUDGMENT_REQUIRED);
  - the drafting plan: unapproved wording and authoring issues;
  - rules shaping the label that a recent committed change added or re-versioned, or that the
    latest source re-check (FR-48) flagged;
  - look-alike sibling packs (same family and pack level, one identity fact different);
  - the latest verification of the latest non-sandbox draft (blocking and review findings).
Nothing is stored and no ledger event is written; the release gate does not read this score.
"""

import json
from collections.abc import Mapping
from datetime import UTC, date, datetime
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from labeltwin.compiler.closure import closure_diff
from labeltwin.compiler.model import (
    JUSTIFICATION_DRIFT,
    ORPHAN_REVIEW,
    UNMET,
    VALUE_DRIFT,
    LabelState,
    UnresolvedKind,
)
from labeltwin.governance.release_risk import (
    RiskPolicy,
    VariantSignals,
    load_policy,
    look_alikes,
    rank,
)
from labeltwin.rules.loader import Dataset
from labeltwin_api.db import models as m
from labeltwin_api.deps import product_dataset
from labeltwin_api.services.base_state import (
    StartingState,
    apply_recorded,
    aware,
    committed_changes,
    starting_state,
)
from labeltwin_api.services.upload_check import required_content
from labeltwin_api.services.workflow import WorkflowError

# Facts that identify a pack rather than describe it: never a reason two packs look alike.
IDENTIFIER_FACTS = frozenset({"approved_gtin"})
NOTICE = (
    "Rule-based triage order, not machine learning and not a probability: each visible signal "
    "adds fixed points (capped), and the weights were written by AI and are provisional (review "
    "H-9). There is no record of which labels later failed, so the score is not calibrated. It "
    "orders the work list before release; it never blocks, approves or releases anything."
)


def _payload(raw: Any) -> dict[str, Any]:
    return json.loads(raw) if isinstance(raw, str) else dict(raw)


def _latest_rechecks(session: Session) -> list[dict[str, Any]]:
    """The latest SOURCE_RECHECKED event per source, newest first."""
    latest: dict[str, dict[str, Any]] = {}
    for ev in session.scalars(
        select(m.AuditEvent)
        .where(m.AuditEvent.event_type == "SOURCE_RECHECKED")
        .order_by(m.AuditEvent.seq)
    ):
        p = _payload(ev.canonical_payload_json)
        latest[ev.entity_ref] = {
            "source": p["source"],
            "source_id": ev.entity_ref.removeprefix("source-recheck:"),
            "seq": ev.seq,
            "created_at": ev.created_at,
            "verdict": p["verdict"],
            "compared_file": p["compared_file"],
            "compared_provenance": p["compared_provenance"],
            "changed_clauses": p["changed_clauses"],
            "rules_to_review": p["rules_to_review"],
        }
    return sorted(latest.values(), key=lambda r: -int(r["seq"]))


def _flagged_rules(rechecks: list[dict[str, Any]]) -> dict[str, str]:
    out: dict[str, str] = {}
    for r in rechecks:
        for rule in r["rules_to_review"]:
            version = r["compared_file"].rsplit("/", 1)[-1]
            out.setdefault(
                rule,
                f"{rule}: cites {', '.join(r['changed_clauses'])}, changed in {version} "
                f"({r['compared_provenance']}; source re-check {r['created_at'][:10]})",
            )
    return out


def _recent_rules(
    session: Session, pds: Dataset, product_id: str, state: StartingState, on: date, days: int
) -> dict[str, str]:
    """Rules in effect that a committed change added or re-versioned within `days`, or whose own
    effective_from is that recent."""
    out: dict[str, str] = {}
    family, rules = pds.family, list(pds.rules)
    for _, cr in committed_changes(session, product_id, None):
        eff = aware(cr.effective_at).date()
        if eff > on:
            continue
        before = {r.key for r in rules}
        family, rules = apply_recorded(family, rules, pds.baseline.revision, cr)
        if (on - eff).days <= days:
            for key in sorted({r.key for r in rules} - before):
                out[key] = f"{key}: added or re-versioned by change {cr.id}, effective {eff}"
    for rule in state.point.rules:
        if 0 <= (on - rule.effective_from).days <= days:
            out.setdefault(rule.key, f"{rule.key}: in effect since {rule.effective_from}")
    return out


def _verifier(session: Session, vid: str) -> tuple[dict[str, Any] | None, list[str], list[str]]:
    rev = session.scalars(
        select(m.LabelRevision)
        .where(m.LabelRevision.variant_id == vid, m.LabelRevision.sandbox.is_(False))
        .order_by(m.LabelRevision.created_at.desc(), m.LabelRevision.id.desc())
    ).first()
    if rev is None:
        return None, [], []
    run = session.scalars(
        select(m.ValidationRun)
        .where(m.ValidationRun.revision_id == rev.id)
        .order_by(m.ValidationRun.started_at.desc(), m.ValidationRun.id.desc())
    ).first()
    latest = {"id": rev.id, "revision": rev.revision, "status": rev.status}
    if run is None:
        return {**latest, "verdict": None}, [], []
    blocking, review = [], []
    for f in run.findings:
        item = f"{f.check_id}" + (f" [{f.element_key}]" if f.element_key else "")
        if f.severity == "blocking":
            blocking.append(item)
        elif f.severity == "review":
            review.append(item)
    return {**latest, "verdict": run.verdict}, blocking, review


def _variant_signals(
    session: Session,
    ds: Dataset,
    vid: str,
    state: StartingState,
    look: Mapping[str, tuple[tuple[str, str], ...]],
    facts: Mapping[str, Mapping[str, Any]],
    recent: Mapping[str, str],
    flagged: Mapping[str, str],
) -> tuple[VariantSignals, dict[str, Any]]:
    req = required_content(session, ds, vid, None)
    compiled, plan, ctx = req.compiled, req.plan, req.context
    label = state.labels.get(vid) or LabelState(variant=ctx, revision="none", elements={})
    closure = closure_diff(compiled, label).issues
    unknown = [
        f"{u.kind.value}: {u.key} ({u.detail})"
        for u in compiled.unresolved
        if u.kind in (UnresolvedKind.UNKNOWN, UnresolvedKind.CONFLICT)
    ]
    judgment = [u.key for u in compiled.unresolved if u.kind == UnresolvedKind.JUDGMENT_REQUIRED]
    used = {k for ob in compiled.obligations.values() for k in ob.justifications}
    used |= {u.key for u in compiled.unresolved if u.kind == UnresolvedKind.UNKNOWN}
    sku = ctx.sku
    siblings = [
        f"{other}: {fact} {facts[sku].get(fact)} vs {facts[other].get(fact)}"
        for other, fact in look.get(sku, ())
    ]
    latest, blocking, review = _verifier(session, vid)
    items = {
        "UNMET_OBLIGATION": list(closure[UNMET]),
        "VALUE_DRIFT": list(closure[VALUE_DRIFT]),
        "JUSTIFICATION_DRIFT": list(closure[JUSTIFICATION_DRIFT]),
        "ORPHAN_ELEMENT": list(closure[ORPHAN_REVIEW]),
        "UNKNOWN_OR_CONFLICT": unknown,
        "JUDGMENT_REQUIRED": judgment,
        "UNAPPROVED_PHRASE": [
            f"{s.element_key}: {s.phrase_key} ({s.phrase_status})"
            for s in plan.slots
            if s.phrase_key and s.phrase_status != "APPROVED_FOR_DEMO"
        ],
        "AUTHORING_ISSUE": [f"{key}: {problem}" for key, problem in plan.issues],
        "RECENT_RULE_CHANGE": [recent[k] for k in sorted(used & set(recent))],
        "SOURCE_CHANGED_RULE": [flagged[k] for k in sorted(used & set(flagged))],
        "LOOK_ALIKE_SIBLING": siblings,
        "VERIFIER_BLOCKING": blocking,
        "VERIFIER_REVIEW": review,
    }
    meta = {
        "sku": sku,
        "pack_level": ctx.pack_level,
        "market": ctx.market,
        "language": ctx.language,
        "latest_revision": latest,
        "label_in_effect": label.revision,
    }
    return VariantSignals(vid, items), meta


def ranking(session: Session, ds: Dataset, product: str | None) -> dict[str, Any]:
    policy: RiskPolicy = load_policy()
    today = datetime.now(UTC).date()
    products = list(session.scalars(select(m.Product.id).order_by(m.Product.id)))
    if product is not None:
        if product not in products:
            raise WorkflowError(404, "NOT_FOUND", f"product {product!r} not found")
        products = [product]
    rechecks = _latest_rechecks(session)
    flagged = _flagged_rules(rechecks)
    observed: list[VariantSignals] = []
    meta: dict[str, dict[str, Any]] = {}
    for pid in products:
        pds = product_dataset(ds, pid)
        state = starting_state(session, pds, pid, today)
        recent = _recent_rules(session, pds, pid, state, today, policy.recent_rule_days)
        variants = session.scalars(
            select(m.LabelVariant.id)
            .join(m.Sku, m.Sku.id == m.LabelVariant.sku_id)
            .where(m.Sku.product_id == pid)
            .order_by(m.LabelVariant.id)
        ).all()
        family = state.point.family
        by_level: dict[str, dict[str, dict[str, Any]]] = {}
        for spec in family.skus:
            for pack in spec.pack_levels:
                level = str(pack.level.value)
                by_level.setdefault(level, {})[spec.id] = family.fact_view(
                    spec.id, pds.baseline.revision, level
                )
        looks = {level: look_alikes(f, IDENTIFIER_FACTS) for level, f in by_level.items()}
        for vid in variants:
            level = vid.split(":")[1]
            sig, info = _variant_signals(
                session,
                ds,
                vid,
                state,
                looks.get(level, {}),
                by_level.get(level, {}),
                recent,
                flagged,
            )
            observed.append(sig)
            meta[vid] = {**info, "product_id": pid}
    ranked = rank(observed, policy)
    rows = [{**r.as_dict(), **meta[r.variant_id]} for r in ranked]
    skus: dict[str, dict[str, Any]] = {}
    for row in rows:
        s = skus.setdefault(
            row["sku"],
            {"sku": row["sku"], "product_id": row["product_id"], "max_score": 0, "variants": 0},
        )
        s["variants"] += 1
        s["max_score"] = max(s["max_score"], row["score"])
        s[row["band"].lower()] = s.get(row["band"].lower(), 0) + 1
    sku_rows = sorted(skus.values(), key=lambda s: (-s["max_score"], s["sku"]))
    for s in sku_rows:
        s["band"] = policy.band(s["max_score"])
    return {
        "as_of": today.isoformat(),
        "products": products,
        "variants": rows,
        "skus": sku_rows,
        "policy": policy.as_dict(),
        "inputs": {"source_rechecks": rechecks},
        "notice": NOTICE,
    }
