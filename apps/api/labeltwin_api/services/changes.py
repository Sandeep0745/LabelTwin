"""Change simulation service (FR-23…FR-25): pure simulation + persistence in one transaction.

Never writes to approved state (snapshots, facts, rules, labels). It records the change request,
the compiled candidate obligations per variant, and the impact items, so a later step (commit,
Phase 4) can refer to exactly what was computed.
"""

import secrets
import time
from dataclasses import dataclass
from datetime import UTC, date, datetime
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from labeltwin import ifu, udi_di
from labeltwin.compiler.changes import ChangeSpec, parse_change
from labeltwin.compiler.model import UNMET, VALUE_DRIFT
from labeltwin.compiler.simulate import ImpactReport, simulate_change
from labeltwin.evaluation.baselines import WhereUsedResult, where_used
from labeltwin.rules.loader import Dataset
from labeltwin_api.db import models as m
from labeltwin_api.seed import snapshot_hash
from labeltwin_api.services import ledger
from labeltwin_api.services.base_state import StartingState, aware, starting_state

COMPILER_VERSION = "0.3.0"
OUTSTANDING = {UNMET, VALUE_DRIFT}


class DatasetOutOfSync(RuntimeError):
    pass


@dataclass(frozen=True)
class SimulationResult:
    change_id: str
    report: ImpactReport
    where_used: WhereUsedResult
    elapsed_ms: int
    response: dict[str, Any]


def missing_wording(report: ImpactReport, ds: Dataset) -> list[dict[str, Any]]:
    """Library phrases an affected label needs but that have no text in its language yet."""
    out: dict[tuple[str, str], list[str]] = {}
    for v in report.variants:
        if v.impacted:
            for phrase in v.missing_phrases:
                out.setdefault((phrase, v.context.language), []).append(v.context.variant_id)
    rows: list[dict[str, Any]] = []
    for (phrase, language), variants in out.items():
        entry = ds.library.phrase(phrase)
        rows.append(
            {
                "phrase_key": phrase,
                "language": language,
                "variants": variants,
                # A translation is drafted from the approved English text.
                "needs_english_first": language != "en"
                and (entry is None or "en" not in entry.translations),
            }
        )
    return sorted(rows, key=lambda r: (r["phrase_key"], r["language"] != "en", r["language"]))


def check_in_sync(session: Session, ds: Dataset) -> list[str]:
    """The DB must hold exactly the validated files' rules and snapshots (else: re-seed)."""
    problems = []
    # Result objects expose .keys(), so dict(result) would treat them as mappings: use pairs.
    stored = {
        rid: h for rid, h in session.execute(select(m.RuleVersion.id, m.RuleVersion.content_hash))
    }
    for rule in ds.rules:
        if stored.get(rule.key) != rule.content_hash:
            problems.append(f"rule {rule.key} differs from the database")
    snaps = {
        sid: h
        for sid, h in session.execute(select(m.ProductSnapshot.id, m.ProductSnapshot.snapshot_hash))
    }
    for sku in ds.family.skus:
        for snap in sku.snapshots:
            resolved = ds.family.resolved_facts(sku.id, snap.revision)
            h = snapshot_hash(
                sku.id,
                snap.revision,
                snap.effective_at,
                {
                    k: {"value": f.value, "resolution": f.resolution.value}
                    for k, f in resolved.items()
                },
            )
            if snaps.get(f"{sku.id}@{snap.revision}") != h:
                problems.append(f"snapshot {sku.id}@{snap.revision} differs from the database")
    return problems


def impact_now(session: Session, ds: Dataset, cr: m.ChangeRequest) -> ImpactReport:
    """Re-run a recorded change from its own starting point (ADR-021): commit, gate, ECO close."""
    on = aware(cr.effective_at).date()
    start = starting_state(session, ds, cr.product_id, on, exclude=cr)
    return simulate_change(ds, parse_change(cr.proposed_json), on, start.labels, start.point)


def simulate_and_record(
    session: Session,
    ds: Dataset,
    product_id: str,
    change: ChangeSpec,
    effective_at: datetime,
    dry_run: bool,
    author_id: str | None = None,
) -> SimulationResult:
    problems = check_in_sync(session, ds)
    if problems:
        raise DatasetOutOfSync("; ".join(problems[:5]) + " (run: python scripts/dev.py seed)")
    started = time.perf_counter()
    start = starting_state(session, ds, product_id, effective_at.date())
    report = simulate_change(ds, change, effective_at.date(), start.labels, start.point)
    baseline = where_used(start.labels, change)
    elapsed_ms = round((time.perf_counter() - started) * 1000)

    change_id = f"chg-{datetime.now(UTC):%Y%m%d}-{secrets.token_hex(4)}"
    response = build_response(change_id, report, baseline, elapsed_ms, dry_run, start)
    response["missing_wording"] = missing_wording(report, ds)
    # FR-82 (ADR-054): the same change applied to the approved IFU set; labels are not affected.
    response["ifu_impact"] = [d.as_dict() for d in ifu.impact(ds, change)]
    # MDR Annex VI Part C 3.9: which packs need a new UDI-DI because of the change (ADR-058).
    response["udi_di_impact"] = [f.as_dict() for f in udi_di.impact(ds, change)]
    _record(
        session, change_id, product_id, change, effective_at, report, baseline, response, author_id
    )
    return SimulationResult(change_id, report, baseline, elapsed_ms, response)


def build_response(
    change_id: str,
    report: ImpactReport,
    baseline: WhereUsedResult,
    elapsed_ms: int,
    dry_run: bool,
    start: StartingState | None = None,
) -> dict[str, Any]:
    body = report.as_dict()
    impacted = {v["variant_id"] for v in body["affected"]}
    flagged = set(baseline.flagged)
    missed = {v["variant_id"]: v["created"] for v in body["affected"] if v["created"]}
    body.update(
        {
            "change_id": change_id,
            "simulation_only": dry_run,
            "elapsed_ms": elapsed_ms,
            "where_used_baseline": {
                "flagged": {k: list(v) for k, v in baseline.flagged.items()},
                "variants_missed": sorted(impacted - flagged),
                "variants_extra": sorted(flagged - impacted),
                # Required elements that exist on no label: where-used cannot name them.
                "new_elements_not_findable": missed,
            },
        }
    )
    if start is not None:
        for v in body["affected"]:
            v["base_revision"] = start.label_revisions.get(v["variant_id"])
        body["starting_point"] = start.as_dict()
        # Not affected by this change, but the current label already misses a requirement
        # (e.g. a variant still awaiting an open change's revision): shown, never hidden.
        body["outstanding"] = [
            {
                "variant_id": v.context.variant_id,
                "base_revision": start.label_revisions.get(v.context.variant_id),
                "issues": [list(p) for p in v.pre_existing if p[0] in OUTSTANDING],
            }
            for v in report.variants
            if not v.impacted and any(c in OUTSTANDING for c, _ in v.pre_existing)
        ]
    return body


def _record(
    session: Session,
    change_id: str,
    product_id: str,
    change: ChangeSpec,
    effective_at: datetime,
    report: ImpactReport,
    baseline: WhereUsedResult,
    response: dict[str, Any],
    author_id: str | None,
) -> None:
    session.add(
        m.ChangeRequest(
            id=change_id,
            product_id=product_id,
            change_type=change.type,
            baseline_revision=report.baseline_revision,
            proposed_json=change.model_dump(mode="json"),
            effective_at=effective_at,
            author_id=author_id,
            status="SIMULATED",
            before_ruleset_hash=report.before_ruleset_hash,
            after_ruleset_hash=report.after_ruleset_hash,
            impact_hash=report.impact_hash,
            report_json=response,
            where_used_json={k: list(v) for k, v in baseline.flagged.items()},
        )
    )
    session.flush()
    for v in report.variants:
        vid = v.context.variant_id
        run_id = f"{change_id}:{vid}:after"
        session.add(
            m.ObligationRun(
                id=run_id,
                change_request_id=change_id,
                variant_id=vid,
                phase="after",
                ruleset_hash=v.after.ruleset_hash,
                facts_hash=v.after.facts_hash,
                compiler_version=COMPILER_VERSION,
                run_hash=v.after.content_hash,
                unresolved_json=[[u.kind.value, u.key, u.detail] for u in v.after.unresolved],
            )
        )
        session.flush()
        for key, ob in v.after.obligations.items():
            ob_id = f"{run_id}:{key}"
            session.add(
                m.ObligationRow(
                    id=ob_id,
                    run_id=run_id,
                    stable_key=key,
                    element_type=ob.element_type,
                    requirement_json=ob.as_dict(),
                    severity=ob.severity,
                    judgment_required=ob.judgment_required,
                )
            )
            session.flush()
            for rule_key, citation in ob.cited:
                session.add(
                    m.ObligationJustification(
                        id=f"{ob_id}:{rule_key}",
                        obligation_id=ob_id,
                        rule_key=rule_key,
                        citation=citation,
                        fact_keys_json=list(ob.fact_keys),
                    )
                )
        if not v.impacted:
            continue
        items = (
            [("CREATED", k) for k in v.created]
            + [("RETIRED", k) for k in v.retired]
            + [("VALUE_CHANGED", k) for k in v.value_changed]
            + [("JUSTIFICATION_CHANGED", k) for k in v.justification_changed]
            + [("PRINTED_CHANGED", k) for k in v.printed_changes]
            + [(f"NEW:{cls}", k) for cls, k in v.new_issues]
        )
        for delta, key in items:
            old, new = v.before.obligations.get(key), v.after.obligations.get(key)
            session.add(
                m.ImpactItem(
                    id=f"{change_id}:{vid}:{delta}:{key}",
                    change_request_id=change_id,
                    variant_id=vid,
                    element_key=key,
                    delta_type=delta,
                    old_requirement_json=old.as_dict() if old else None,
                    new_requirement_json=new.as_dict() if new else None,
                    proof_refs_json={
                        **(
                            {"printed_changes": v.printed_changes[key]}
                            if delta == "PRINTED_CHANGED"
                            else {}
                        ),
                        "rules": sorted(new.justifications)
                        if new
                        else sorted(old.justifications)
                        if old
                        else [],
                        "where_used_flagged": key in baseline.flagged.get(vid, ()),
                    },
                )
            )
    ledger.append(
        session,
        f"change:{change_id}",
        author_id,
        "CHANGE_SIMULATED",
        {
            "to": "SIMULATED",
            "impact_hash": report.impact_hash,
            "change": change.model_dump(mode="json"),
        },
    )
    session.commit()


def parse_effective(value: date | datetime | None) -> datetime:
    if value is None:
        return datetime.now(UTC)
    if isinstance(value, datetime):
        return value if value.tzinfo else value.replace(tzinfo=UTC)
    return datetime(value.year, value.month, value.day, tzinfo=UTC)
