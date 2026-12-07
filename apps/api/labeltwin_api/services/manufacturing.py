"""Simulated line-side check service (review fix 7, ADR-025). Never real line clearance.

Work orders and scans are hash-chained audit events (no table): a work order is the payload of its
WORK_ORDER_CREATED event; each scan appends PACK_ACCEPTED, PACK_REVIEW_REQUIRED or PACK_HELD to
the same entity. The expected revision is the released revision in effect for the pack on the
work order's date (ADR-021 starting point), pinned when the work order is issued and re-checked at
every scan.
"""

import base64
import binascii
import secrets
from datetime import date
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from labeltwin.authoring.slots import DEMO_PRODUCTION
from labeltwin.domain.enums import LabelRevisionSource
from labeltwin.domain.hashing import bytes_hash
from labeltwin.manufacturing.identity import read_gauge, read_token
from labeltwin.manufacturing.linecheck import (
    NOTICE,
    ArtworkCheck,
    DecodedPack,
    Expected,
    RevisionCode,
    build_print_job,
    compare_pack_artwork,
    decide,
    decode_pack,
    pair_revision_reasons,
)
from labeltwin.rules.loader import Dataset
from labeltwin_api.db import models as m
from labeltwin_api.deps import variant_dataset
from labeltwin_api.services import ledger
from labeltwin_api.services.base_state import starting_state
from labeltwin_api.services.workflow import WorkflowError
from labeltwin_api.storage import LocalArtifactStore

MAX_PACK_BYTES = 8 * 1024 * 1024
ENTITY = "wo:"


def _variant(session: Session, sku: str, pack: str, market: str, language: str) -> m.LabelVariant:
    vid = f"{sku}:{pack}:{market}-{language}"
    v = session.get(m.LabelVariant, vid)
    if v is None:
        raise WorkflowError(404, "NOT_FOUND", f"no label {vid}")
    return v


def _current(
    session: Session, ds: Dataset, variant_id: str, on: date
) -> tuple[str, m.LabelRevision]:
    """The revision in effect for the pack on a date; refuses one with no rendered artwork."""
    ds = variant_dataset(ds, session, variant_id)
    start = starting_state(session, ds, ds.family.product_id, on)
    rev_id = start.label_revisions.get(variant_id)
    rev = session.get(m.LabelRevision, rev_id) if rev_id else None
    if rev is None or rev.source != LabelRevisionSource.RENDERED or not rev.artifact_hash:
        raise WorkflowError(
            409,
            "NO_RELEASED_ARTWORK",
            f"{variant_id} has no released LabelTwin artwork in effect on {on} "
            "(the seeded revision C has no rendered file)",
        )
    gtin = str(
        start.point.family.fact_view(
            variant_id.split(":")[0], ds.baseline.revision, variant_id.split(":")[1]
        )["approved_gtin"]
    )
    return gtin, rev


def create_work_order(
    session: Session,
    ds: Dataset,
    user: m.User,
    sku: str,
    pack_level: str,
    market: str,
    language: str,
    lot: str,
    effective_date: date,
) -> dict[str, Any]:
    v = _variant(session, sku, pack_level, market, language)
    gtin, rev = _current(session, ds, v.id, effective_date)
    wo_id = f"wo-{secrets.token_hex(5)}"
    payload: dict[str, Any] = {
        "work_order_id": wo_id,
        "variant_id": v.id,
        "sku": sku,
        "pack_level": pack_level,
        "market": market,
        "language": language,
        "lot": lot,
        "effective_date": effective_date.isoformat(),
        "gtin": gtin,
        "expected_revision_id": rev.id,
        "expected_revision": rev.revision,
        "artifact_hash": rev.artifact_hash,
        "simulated": True,
    }
    scoped = variant_dataset(ds, session, v.id)
    family = starting_state(session, scoped, scoped.family.product_id, effective_date).point.family
    facts = family.fact_view(sku, scoped.baseline.revision, pack_level)
    required = facts.get("has_expiration_date") is True
    expiry = None
    if required:
        months = facts.get("shelf_life_months")
        if not isinstance(months, int):
            raise WorkflowError(
                409, "MISSING_EXPIRY_PROFILE", "Shelf life is required for this pack."
            )
        expiry = DEMO_PRODUCTION.expiry(months).strftime("%y%m%d")
    payload.update(expiry_required=required, expiry_ai17=expiry)
    if pack_level == "shelf":
        unit = family.fact_view(sku, scoped.baseline.revision, "unit")
        payload["contents"] = {
            "expiry_required": required is True,
            "expiry_ai17": expiry,
            "french_size": unit.get("french_size"),
            "sku": sku,
            "unit_gtin": unit["approved_gtin"],
            "carton_gtin": gtin,
            "units_per_carton": facts["units_per_pack"],
            "lot": lot,
        }
    ledger.append(session, f"{ENTITY}{wo_id}", user.id, "WORK_ORDER_CREATED", payload)
    session.commit()
    return {**payload, "notice": NOTICE}


def _events(session: Session, wo_id: str) -> list[m.AuditEvent]:
    return list(
        session.scalars(
            select(m.AuditEvent)
            .where(m.AuditEvent.entity_ref == f"{ENTITY}{wo_id}")
            .order_by(m.AuditEvent.seq)
        )
    )


def load_work_order(session: Session, wo_id: str) -> dict[str, Any]:
    events = _events(session, wo_id)
    if not events or events[0].event_type != "WORK_ORDER_CREATED":
        raise WorkflowError(404, "NOT_FOUND", f"work order {wo_id!r} not found")
    payload: dict[str, Any] = dict(events[0].canonical_payload_json)
    return payload


def view(session: Session, wo_id: str) -> dict[str, Any]:
    wo = load_work_order(session, wo_id)
    return {
        **wo,
        "notice": NOTICE,
        "events": [
            {
                "seq": e.seq,
                "event_type": e.event_type,
                "actor_id": e.actor_id,
                "created_at": e.created_at,
                "payload": e.canonical_payload_json,
            }
            for e in _events(session, wo_id)
        ],
    }


def list_work_orders(session: Session) -> list[dict[str, Any]]:
    rows = session.scalars(
        select(m.AuditEvent)
        .where(m.AuditEvent.event_type == "WORK_ORDER_CREATED")
        .order_by(m.AuditEvent.seq.desc())
        .limit(100)
    )
    return [dict(r.canonical_payload_json) for r in rows]


def print_job(session: Session, store: LocalArtifactStore, wo_id: str) -> bytes:
    wo = load_work_order(session, wo_id)
    label = store.get(wo["artifact_hash"], "pdf")
    code = RevisionCode.for_revision(wo["expected_revision_id"], wo["artifact_hash"], wo_id)
    caption = (
        f"WO {wo_id} · {wo['sku']} {wo['pack_level']} {wo['market']}-{wo['language']} · "
        f"lot {wo['lot']} · effective {wo['effective_date']}"
    )
    return build_print_job(label, code, caption)


def _upload_bytes(file_b64: str) -> bytes:
    try:
        data = base64.b64decode(file_b64, validate=True)
    except (binascii.Error, ValueError) as exc:
        raise WorkflowError(422, "BAD_FILE", "file_b64 is not valid base64") from exc
    if not data or len(data) > MAX_PACK_BYTES:
        raise WorkflowError(422, "BAD_FILE", f"the pack file must be 1 byte to {MAX_PACK_BYTES}")
    return data


def _released(session: Session, variant_id: str) -> dict[str, str]:
    """Released and superseded rendered revisions of one variant: id -> status."""
    return {
        r.id: r.status
        for r in session.scalars(
            select(m.LabelRevision).where(
                m.LabelRevision.variant_id == variant_id,
                m.LabelRevision.source == LabelRevisionSource.RENDERED,
                m.LabelRevision.sandbox.is_(False),
                m.LabelRevision.status.in_(("RELEASED", "SUPERSEDED")),
            )
        )
    }


def _decode_upload(file_b64: str, kind: str) -> tuple[bytes, DecodedPack]:
    data = _upload_bytes(file_b64)
    try:
        return data, decode_pack(data, kind)
    except Exception as exc:  # unreadable PDF/PNG: a bad upload, never a pass
        raise WorkflowError(422, "BAD_FILE", f"could not read the pack as {kind}") from exc


def scan(
    session: Session,
    ds: Dataset,
    user: m.User,
    wo_id: str,
    file_b64: str,
    kind: str,
    store: LocalArtifactStore | None = None,
) -> dict[str, Any]:
    wo = load_work_order(session, wo_id)
    data, pack = _decode_upload(file_b64, kind)
    on = date.fromisoformat(wo["effective_date"])
    try:
        _, current = _current(session, ds, wo["variant_id"], on)
        current_id: str | None = current.id
    except WorkflowError:
        current_id = None
    released = _released(session, wo["variant_id"])
    expected = Expected(
        wo_id,
        wo["gtin"],
        wo["lot"],
        wo["expected_revision_id"],
        wo["artifact_hash"],
        current_id,
        released,
        expiry_required=wo.get("expiry_required"),
        expiry_ai17=wo.get("expiry_ai17"),
    )
    artwork = None
    if store is not None and pack.revision_code is not None:
        try:
            artwork = compare_pack_artwork(data, kind, store.get(wo["artifact_hash"], "pdf"))
        except Exception:  # unreadable capture or missing artifact: not judged, never a pass
            artwork = ArtworkCheck("UNCONFIRMED", note="artwork could not be compared")
    outcome, reasons = decide(pack, expected, artwork)
    event = {"ACCEPT": "PACK_ACCEPTED", "REVIEW_REQUIRED": "PACK_REVIEW_REQUIRED"}.get(
        outcome, "PACK_HELD"
    )
    ledger.append(
        session,
        f"{ENTITY}{wo_id}",
        user.id,
        event,
        {
            "outcome": outcome,
            "reasons": [r.code for r in reasons],
            "pack_sha256": bytes_hash(data),
            "kind": kind,
            "decoded": pack.as_dict(),
            **({"artwork": artwork.as_dict()} if artwork else {}),
        },
    )
    session.commit()
    return {
        "work_order_id": wo_id,
        "outcome": outcome,
        "reasons": [r.as_dict() for r in reasons],
        "decoded": pack.as_dict(),
        "artwork": artwork.as_dict() if artwork else None,
        "expected": {
            "gtin": wo["gtin"],
            "lot": wo["lot"],
            "expiry_ai17": wo.get("expiry_ai17"),
            "revision_id": wo["expected_revision_id"],
            "current_revision_id": current_id,
        },
        "simulated": True,
        "notice": NOTICE,
    }


def scan_pair(
    session: Session,
    ds: Dataset,
    user: m.User,
    wo_id: str,
    pouch: tuple[str, str],
    carton: tuple[str, str],
    source: str,
    *,
    full_identity: bool = False,
    challenge_case_hash: str | None = None,
    token: tuple[str, str] | None = None,
) -> dict[str, Any]:
    wo = load_work_order(session, wo_id)
    contents = wo.get("contents")
    if not contents:
        raise WorkflowError(409, "NO_CARTON_CONTENTS", "Issue a new shelf-carton work order.")
    reasons = []
    decoded = {}
    fingerprints = {}
    packs: dict[str, DecodedPack] = {}
    if "expiry_required" not in contents:
        reasons.append("REISSUE_ORDER_FOR_EXPIRY_PROFILE")
    for side, upload, key in (("pouch", pouch, "unit_gtin"), ("carton", carton, "carton_gtin")):
        data, pack = _decode_upload(*upload)
        packs[side] = pack
        decoded[side] = pack.as_dict()
        fingerprints[side] = bytes_hash(data)
        if full_identity and side == "pouch":
            try:
                text, gauge = read_gauge(data, upload[1])
            except (RuntimeError, OSError, ValueError):
                text, gauge = "", None
            decoded[side]["header_ocr"] = text
            decoded[side]["gauge_fr"] = gauge
            if not contents.get("french_size"):
                reasons.append("GAUGE_PROFILE_UNAVAILABLE")
            elif gauge is None:
                reasons.append("POUCH_GAUGE_RESCAN")
            elif gauge != contents["french_size"]:
                reasons.append("POUCH_GAUGE_MISMATCH")
        if pack.invalid_expiry:
            reasons.append(f"{side.upper()}_EXPIRY_UNREADABLE")
        elif pack.other_codes or not pack.product:
            reasons.append(f"{side.upper()}_RESCAN")
        else:
            if pack.product.get("01") != contents[key]:
                reasons.append(f"{side.upper()}_GTIN_MISMATCH")
            if pack.product.get("10") != contents["lot"]:
                reasons.append(f"{side.upper()}_LOT_MISMATCH")
            expiry = pack.product.get("17")
            if contents.get("expiry_required") and not expiry:
                reasons.append(f"{side.upper()}_EXPIRY_MISSING")
            elif "expiry_ai17" in contents and expiry != contents["expiry_ai17"]:
                reasons.append(f"{side.upper()}_EXPIRY_MISMATCH")
    dates = [(decoded[s]["product"] or {}).get("17") for s in ("pouch", "carton")]
    if all(dates) and dates[0] != dates[1]:
        reasons.append("CROSS_LEVEL_EXPIRY_MISMATCH")
    if full_identity:
        sku = None
        if token is not None:
            data = _upload_bytes(token[0])
            fingerprints["mock_product"] = bytes_hash(data)
            try:
                sku = read_token(data, token[1])
            except (OSError, ValueError, RuntimeError):
                sku = None
        decoded["mock_product"] = {"sku": sku}
        if not sku:
            reasons.append("MOCK_PRODUCT_RESCAN")
        elif sku != contents["sku"]:
            reasons.append("MOCK_PRODUCT_SKU_MISMATCH")
    on = date.fromisoformat(wo["effective_date"])
    _, current = _current(session, ds, wo["variant_id"], on)
    if current.id != wo["expected_revision_id"]:
        reasons.append("WORK_ORDER_REVISION_SUPERSEDED")
    # ADR-037 (b): each pack level must be the artwork revision in effect, so a carton cannot
    # pass beside a pouch printed from pre-change content (or the other way round).
    reasons += pair_revision_reasons(
        "CARTON",
        packs["carton"].revision_code,
        wo["expected_revision_id"],
        wo["artifact_hash"],
        _released(session, wo["variant_id"]),
    )
    unit_vid = f"{wo['sku']}:unit:{wo['market']}-{wo['language']}"
    try:
        _, unit_rev = _current(session, ds, unit_vid, on)
    except WorkflowError:
        reasons.append("POUCH_REVISION_UNAVAILABLE")
        decoded["pouch"]["expected_revision_id"] = None
    else:
        decoded["pouch"]["expected_revision_id"] = unit_rev.id
        reasons += pair_revision_reasons(
            "POUCH",
            packs["pouch"].revision_code,
            unit_rev.id,
            str(unit_rev.artifact_hash),
            _released(session, unit_vid),
        )
    outcome = "HOLD" if reasons else "ACCEPT"
    result = {
        "work_order_id": wo_id,
        "outcome": outcome,
        "reasons": reasons,
        "decoded": decoded,
        "expected": contents,
        "capture_source": source,
        "input_hashes": fingerprints,
        "scope": "mock product, printed gauge, pouch and carton"
        if full_identity
        else "pouch and carton barcodes",
        "simulated": True,
    }
    if challenge_case_hash is not None:
        result["challenge_case_hash"] = challenge_case_hash
    ledger.append(session, f"{ENTITY}{wo_id}", user.id, f"PAIR_{outcome}", result)
    session.commit()
    return result
