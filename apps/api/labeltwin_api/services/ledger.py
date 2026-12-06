"""Ledger writes and checks (FR-54; I-6).

`append()` only adds the row to the caller's session. The caller commits it together with the
state change it describes, so both persist or neither does.
"""

from collections.abc import Iterable, Mapping
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from labeltwin.domain.hashing import storable
from labeltwin.governance.ledger import GENESIS, ChainReport, LedgerEvent, chain_hash, verify_chain
from labeltwin_api.db import models as m


def append(
    session: Session,
    entity_ref: str,
    actor_id: str | None,
    event_type: str,
    payload: Mapping[str, Any],
) -> m.AuditEvent:
    session.flush()  # earlier events of this transaction must be visible to the seq query
    last = session.scalars(select(m.AuditEvent).order_by(m.AuditEvent.seq.desc()).limit(1)).first()
    seq, prev = (last.seq + 1, last.event_hash) if last else (1, GENESIS)
    event = LedgerEvent(
        seq=seq,
        entity_ref=entity_ref,
        actor_id=actor_id,
        event_type=event_type,
        payload=storable(payload),
        created_at=datetime.now(UTC).isoformat(timespec="microseconds"),
    )
    row = m.AuditEvent(
        seq=seq,
        entity_ref=entity_ref,
        actor_id=actor_id,
        event_type=event_type,
        canonical_payload_json=event.canonical()["payload"],
        previous_hash=prev,
        event_hash=chain_hash(prev, event),
        created_at=event.created_at,
    )
    session.add(row)
    session.flush()
    return row


def as_event(row: m.AuditEvent) -> LedgerEvent:
    return LedgerEvent(
        row.seq,
        row.entity_ref,
        row.actor_id,
        row.event_type,
        row.canonical_payload_json,
        row.created_at,
    )


def verify(session: Session) -> ChainReport:
    rows = session.scalars(select(m.AuditEvent).order_by(m.AuditEvent.seq))
    return verify_chain((as_event(r), r.previous_hash, r.event_hash) for r in rows)


def events_for(session: Session, refs: Iterable[str]) -> list[dict[str, Any]]:
    rows = session.scalars(
        select(m.AuditEvent)
        .where(m.AuditEvent.entity_ref.in_(list(refs)))
        .order_by(m.AuditEvent.seq)
    )
    return [
        {
            "seq": r.seq,
            "entity_ref": r.entity_ref,
            "actor_id": r.actor_id,
            "event_type": r.event_type,
            "payload": r.canonical_payload_json,
            "created_at": r.created_at,
            "previous_hash": r.previous_hash,
            "event_hash": r.event_hash,
        }
        for r in rows
    ]
