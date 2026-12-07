"""Hash-chained audit ledger (PROJECT.md §3.7; FR-54).

event_hash = sha256(previous_hash || canonical_json(event)); genesis previous_hash = 64 x "0".
Tamper-EVIDENT only: anyone who can rewrite every row and hash can rebuild the chain. A chain
check alone cannot see the LAST events deleted (the shorter chain still links), so the head is
anchored outside the database (`check_anchors`): an anchor records (seq, event_hash) at a release
or evidence export, and a later chain must still hold that event with that hash. Anchors are only
as strong as their storage; production would need external anchoring (e.g. a timestamping
service), independent backups and validated systems.
"""

import hashlib
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from typing import Any

from labeltwin.domain.hashing import canonical_json

GENESIS = "0" * 64


@dataclass(frozen=True)
class LedgerEvent:
    seq: int
    entity_ref: str
    actor_id: str | None
    event_type: str
    payload: Mapping[str, Any]
    created_at: str  # UTC ISO-8601, part of the hashed content

    def canonical(self) -> dict[str, Any]:
        return {
            "seq": self.seq,
            "entity_ref": self.entity_ref,
            "actor_id": self.actor_id,
            "event_type": self.event_type,
            "payload": dict(self.payload),
            "created_at": self.created_at,
        }


def chain_hash(previous_hash: str, event: LedgerEvent) -> str:
    data = previous_hash.encode("ascii") + canonical_json(event.canonical()).encode("utf-8")
    return hashlib.sha256(data).hexdigest()


@dataclass(frozen=True)
class ChainReport:
    ok: bool
    events_checked: int
    first_bad_seq: int | None = None
    problem: str | None = None
    anchors_checked: int = 0

    def as_dict(self) -> dict[str, Any]:
        return {
            "ok": self.ok,
            "events_checked": self.events_checked,
            "first_bad_seq": self.first_bad_seq,
            "problem": self.problem,
            "anchors_checked": self.anchors_checked,
            "limitation": "tamper-evident only: someone who can rewrite every entry and hash and "
            "every anchor could rebuild the chain; this is not legally immutable storage",
        }


@dataclass(frozen=True)
class Anchor:
    """A ledger head recorded outside the database: event `seq` had hash `event_hash`."""

    seq: int
    event_hash: str
    reason: str = ""


def check_anchors(
    report: ChainReport, hashes_by_seq: Mapping[int, str], anchors: Iterable[Anchor]
) -> ChainReport:
    """Detect truncation and rewrites that a self-consistent chain hides: every anchored event
    must still exist with the anchored hash. Run only on a chain that already verified."""
    if not report.ok:
        return report
    n = 0
    for a in sorted(anchors, key=lambda x: x.seq):
        n += 1
        held = hashes_by_seq.get(a.seq)
        if held is None:
            return ChainReport(
                False,
                report.events_checked,
                a.seq,
                f"anchored event {a.seq} is missing: the ledger was truncated or replaced"
                f" (anchor: {a.reason or 'unnamed'})",
                n,
            )
        if held != a.event_hash:
            return ChainReport(
                False,
                report.events_checked,
                a.seq,
                f"anchored event {a.seq} has a different hash: the ledger was rewritten"
                f" (anchor: {a.reason or 'unnamed'})",
                n,
            )
    return ChainReport(True, report.events_checked, anchors_checked=n)


def verify_chain(rows: Iterable[tuple[LedgerEvent, str, str]]) -> ChainReport:
    """rows: (event, stored previous_hash, stored event_hash) in seq order."""
    prev, n, expected_seq = GENESIS, 0, 1
    for event, stored_prev, stored_hash in rows:
        n += 1
        if event.seq != expected_seq:
            return ChainReport(False, n, event.seq, f"sequence gap: expected {expected_seq}")
        if stored_prev != prev:
            return ChainReport(False, n, event.seq, "previous_hash does not link to prior event")
        if chain_hash(prev, event) != stored_hash:
            return ChainReport(False, n, event.seq, "event content does not match its hash")
        prev, expected_seq = stored_hash, expected_seq + 1
    return ChainReport(True, n)
