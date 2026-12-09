"""Evidence pack and "Why am I here?" trace (FR-55, FR-56).

The pack is assembled from the stored records and the stored artifact, re-hashed on the way in;
`verify_pack` (core) can check it offline. Every pack states what is BUILT, SIMULATED or ROADMAP.
"""

import json
import secrets
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from labeltwin.domain.hashing import bytes_hash
from labeltwin.evidence.pack import LEGEND, build_pack, json_bytes, verify_pack
from labeltwin.evidence.trace import missing_links, trace_element
from labeltwin.rules.loader import Dataset
from labeltwin_api.config import SAFETY_NOTICE
from labeltwin_api.db import models as m
from labeltwin_api.services import governance as gov
from labeltwin_api.services import labels as lsvc
from labeltwin_api.services import ledger
from labeltwin_api.storage import LocalArtifactStore


def _eco(session: Session, change_id: str | None) -> dict[str, Any] | None:
    if not change_id:
        return None
    eco = session.scalars(
        select(m.EcoRecord).where(m.EcoRecord.change_request_id == change_id)
    ).first()
    if eco is None:
        return None
    return {
        "eco_id": eco.id,
        "change_request_id": eco.change_request_id,
        "expected_impact_hash": eco.expected_impact_hash,
        "actual_impact_hash": eco.actual_impact_hash,
        "status": eco.status,
        "opened_by": eco.opened_by,
        "opened_at": eco.opened_at.isoformat() if eco.opened_at else None,
        "closed_at": eco.closed_at.isoformat() if eco.closed_at else None,
    }


def traces(session: Session, ds: Dataset, rev_id: str) -> dict[str, dict[str, Any]]:
    rev = lsvc._revision(session, rev_id)
    family, rules, on = lsvc._inputs(ds, session, rev.change_request_id)
    ctx = lsvc._context(session, rev.variant_id)
    a = lsvc.author(ds, family, rules, ctx, on, lsvc.layout_of(rev))
    approvals = gov.approvals_view(session, rev_id)
    eco = _eco(session, rev.change_request_id)
    exceptions = {e.stable_key: e.approved_exception_id for e in rev.elements}
    # ADR-021: rules as the revision's starting point has them (a rule version may have moved).
    by_key = {r.key: r for r in (*ds.rules, *rules.rules)}
    return {
        s.element_key: trace_element(
            s, a.compiled, a.facts, by_key, approvals, eco, exceptions.get(s.element_key)
        )
        for s in a.plan.slots
        if s.element_key in exceptions
    }


def trace_one(session: Session, ds: Dataset, rev_id: str, element_key: str) -> dict[str, Any]:
    all_traces = traces(session, ds, rev_id)
    if element_key not in all_traces:
        raise lsvc.LabelError(f"element {element_key!r} not found on revision {rev_id}")
    rev = lsvc._revision(session, rev_id)
    t = all_traces[element_key]
    return {
        "revision_id": rev_id,
        "state": rev.status,
        **t,
        "missing_links": missing_links(t, require_eco=bool(rev.change_request_id)),
    }


def build(
    session: Session, ds: Dataset, store: LocalArtifactStore, rev_id: str
) -> tuple[bytes, str]:
    rev = lsvc._revision(session, rev_id)
    detail = lsvc.detail(session, rev_id)
    _, gate_result = gov.gate(session, ds, store, rev_id)
    all_traces = traces(session, ds, rev_id)
    require_eco = bool(rev.change_request_id)
    completeness = {k: missing_links(t, require_eco=require_eco) for k, t in all_traces.items()}
    cited_rules = sorted({r["rule"] for t in all_traces.values() for r in t["rules"]})
    _, ruleset, _ = lsvc._inputs(ds, session, rev.change_request_id)
    rules = [
        r for r in {r.key: r for r in (*ds.rules, *ruleset.rules)}.values() if r.key in cited_rules
    ]
    files: dict[str, bytes] = {
        "README.txt": _readme(rev, detail).encode(),
        "legend.json": json_bytes(LEGEND),
        "revision.json": json_bytes({**detail, "sandbox": rev.sandbox}),
        "validation/findings.json": json_bytes(lsvc.findings(session, rev_id)),
        "governance/gate.json": json_bytes(gate_result.as_dict()),
        "governance/approvals.json": json_bytes(gov.approvals_view(session, rev_id)),
        "trace/trace.json": json_bytes(all_traces),
        "trace/completeness.json": json_bytes(completeness),
        "rules/rules.json": json_bytes(
            [
                {
                    "rule": r.key,
                    "title": r.title,
                    "citation": r.source.citation,
                    "verified": r.source.is_verified,
                    "verified_by": r.source.verified_by,
                    "approved_by": r.review.approved_by,
                    "reviewer_kind": r.review.reviewer_kind,
                    "content_hash": r.content_hash,
                }
                for r in rules
            ]
        ),
        "data_labels.json": json_bytes(
            {
                "product_data": "SYNTHETIC (data/synthetic_products)",
                "rules_and_phrases": "PENDING REVIEW: AI-provisional (ADR-015), human sign-off "
                "open (docs/humanisation-backlog.md)",
                "source_texts": "PUBLIC (official texts, snapshotted with hashes)",
                "users_and_signatures": "SIMULATED demo accounts",
            }
        ),
    }
    if rev.artifact_hash:
        files["artwork/label.pdf"] = store.get(rev.artifact_hash, "pdf")
    if rev.preview_hash:
        files["artwork/preview.png"] = store.get(rev.preview_hash, "png")
    refs = [f"revision:{rev_id}"]
    if rev.change_request_id:
        cr = session.get(m.ChangeRequest, rev.change_request_id)
        assert cr is not None
        refs.append(f"change:{cr.id}")
        files["change/change_request.json"] = json_bytes(
            {
                "change_id": cr.id,
                "status": cr.status,
                "proposed": cr.proposed_json,
                "effective_at": cr.effective_at.isoformat(),
                "impact_hash": cr.impact_hash,
                "impact": cr.report_json,
                "where_used_baseline": cr.where_used_json,
            }
        )
        files["change/eco.json"] = json_bytes(_eco(session, cr.id))
        if cr.change_type == "pouch_design":
            comparison = cr.report_json["comparison"]
            refs.append(f"sku-proposal:{comparison['proposal_id']}")
            files["design/decision.json"] = json_bytes(cr.report_json["decision"])
            files["design/comparison.json"] = json_bytes(comparison)
            for event in ledger.events_for(session, [f"revision:{rev_id}"]):
                check = event["payload"].get("shelf_risk")
                if event["event_type"] == "RELEASED" and check:
                    models_used = ledger.events_for(
                        session, ["change-forecast/" + comparison["risk_family_hash"]]
                    )
                    if models_used:
                        files["design/change-model.json"] = json_bytes(models_used[0])
                    hashes = set(check["decision_events"])
                    subjects = {"risk-decisions/" + comparison["risk_family_hash"]}
                    for record in check["approval_records"]:
                        hashes.update((record["policy_approval"], record["model_approval"]))
                        subjects.update(
                            (
                                "risk-policy/" + record["policy_hash"],
                                "risk-model/" + record["forecast_hash"],
                            )
                        )
                    files["design/release-risk.json"] = json_bytes(
                        {
                            "release_event": event,
                            "records": [
                                e
                                for e in ledger.events_for(session, sorted(subjects))
                                if e["event_hash"] in hashes
                            ],
                        }
                    )
            for key, proof in comparison["proofs"].items():
                if proof["pdf_hash"]:
                    files[f"design/proofs/{key}.pdf"] = store.get(proof["pdf_hash"], "pdf")
    # A work order records the released revision it pinned. Export only its own events.
    order_refs = session.scalars(
        select(m.AuditEvent.entity_ref).where(
            m.AuditEvent.event_type == "WORK_ORDER_CREATED",
            m.AuditEvent.canonical_payload_json["expected_revision_id"].as_string() == rev_id,
        )
    ).all()
    if order_refs:
        files["manufacturing/work_orders.json"] = json_bytes(ledger.events_for(session, order_refs))
        refs.extend(order_refs)
        scans = ledger.events_for(session, order_refs)
        accepted = {
            e["payload"]["pack_sha256"] for e in scans if e["event_type"] == "PACK_ACCEPTED"
        }
        if accepted:
            pairs = session.scalars(
                select(m.AuditEvent)
                .where(
                    m.AuditEvent.event_type.in_(("PAIR_ACCEPT", "PAIR_HOLD")),
                    m.AuditEvent.canonical_payload_json["input_hashes"]["pouch"]
                    .as_string()
                    .in_(accepted),
                )
                .order_by(m.AuditEvent.seq)
            )
            records = [
                {
                    "seq": e.seq,
                    "entity_ref": e.entity_ref,
                    "actor_id": e.actor_id,
                    "event_hash": e.event_hash,
                    "payload": e.canonical_payload_json,
                }
                for e in pairs
            ]
            if records:
                files["manufacturing/pair_checks.json"] = json_bytes(records)
    files["audit/ledger_excerpt.json"] = json_bytes(ledger.events_for(session, refs))
    files["audit/chain_check.json"] = json_bytes(
        ledger.verify(session, ledger.anchors_file(store.root)).as_dict()
    )
    # The head at export: keep the pack, and GET /audit/verify-chain?seq=&event_hash= later shows
    # whether the ledger still holds this event (truncation or rewrite since the export).
    files["audit/ledger_head.json"] = json_bytes(ledger.head(session))
    for doc_id in sorted({r.source.document_id for r in rules}):
        src = next((s for s in ds.sources.sources if s.id == doc_id), None)
        if src is not None and src.local_snapshot:
            path = ds.root.parent / src.local_snapshot
            if path.is_file():
                files[f"sources/{path.name}"] = path.read_bytes()
    meta = {
        "revision_id": rev_id,
        "state": rev.status,
        "generated_at_utc": datetime.now(UTC).isoformat(),
        "safety_notice": SAFETY_NOTICE,
    }
    pack = build_pack(files, meta)
    assert verify_pack(pack) == []
    digest = bytes_hash(pack)
    session.add(
        m.ArtifactManifest(
            id=f"pack-{secrets.token_hex(6)}",
            revision_id=rev_id,
            zip_uri=f"store:{store.put(pack, 'zip')}.zip",
            sha256=digest,
        )
    )
    session.commit()
    return pack, digest


def _readme(rev: m.LabelRevision, detail: dict[str, Any]) -> str:
    return "\n".join(
        [
            "VariantSafe evidence pack",
            "=======================",
            "",
            SAFETY_NOTICE,
            "",
            f"Revision: {rev.id}  (variant {rev.variant_id})  state: {rev.status}",
            f"Artifact: {rev.artifact_hash}",
            f"Change:   {rev.change_request_id or 'none (current-state draft)'}",
            "",
            "Signatures are Part 11-style demonstration controls on demo accounts, not validated",
            "electronic signatures. Rule citations and phrases were checked by the AI assistant",
            "(reviewer_kind: ai_provisional); human sign-off is pending.",
            "The audit chain is tamper-evident only: a database administrator could rewrite it.",
            "",
            "manifest.json lists the SHA-256 of every file in this pack.",
            "",
            "Contents: " + json.dumps(sorted(detail.keys())),
            "",
        ]
    )
