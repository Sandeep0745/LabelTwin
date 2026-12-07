"""Ledger writes and checks (FR-54; I-6).

`append()` only adds the row to the caller's session. The caller commits it together with the
state change it describes, so both persist or neither does.
"""

import json
from collections.abc import Iterable, Mapping
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from labeltwin.domain.hashing import storable
from labeltwin.governance.ledger import (
    GENESIS,
    Anchor,
    ChainReport,
    LedgerEvent,
    chain_hash,
    check_anchors,
    verify_chain,
)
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


def anchors_file(store_root: Path) -> Path:
    """Anchors live beside the artifact store (ARTIFACT_DIR/ledger), outside the database."""
    return store_root.parent / "ledger" / "anchors.jsonl"


def head(session: Session) -> dict[str, Any] | None:
    last = session.scalars(select(m.AuditEvent).order_by(m.AuditEvent.seq.desc()).limit(1)).first()
    return {"seq": last.seq, "event_hash": last.event_hash} if last else None


def all_heads(session: Session) -> list[dict[str, Any]]:
    rows = session.execute(select(m.AuditEvent.seq, m.AuditEvent.event_hash))
    return [{"seq": s, "event_hash": h} for s, h in rows]


def anchor(session: Session, path: Path, reason: str) -> dict[str, Any] | None:
    """Append the current head to the anchors file. Call AFTER the commit it should witness."""
    h = head(session)
    if h is None:
        return None
    entry = {**h, "reason": reason, "anchored_at": datetime.now(UTC).isoformat()}
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8", newline="\n") as f:
        f.write(json.dumps(entry, sort_keys=True) + "\n")
    return entry


def read_anchors(path: Path | None) -> list[Anchor]:
    if path is None or not path.is_file():
        return []
    out = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.strip():
            d = json.loads(line)
            out.append(Anchor(int(d["seq"]), str(d["event_hash"]), str(d.get("reason", ""))))
    return out


def verify(session: Session, anchors: Path | None = None) -> ChainReport:
    """Chain check, then (if an anchors file is given) every anchored head must still hold."""
    rows = list(session.scalars(select(m.AuditEvent).order_by(m.AuditEvent.seq)))
    report = verify_chain((as_event(r), r.previous_hash, r.event_hash) for r in rows)
    return check_anchors(report, {r.seq: r.event_hash for r in rows}, read_anchors(anchors))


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
