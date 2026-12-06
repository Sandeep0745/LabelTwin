"""FR-54 / I-6: ledger payloads hash the numbers every supported database reads back.

PostgreSQL JSONB stores numbers as `numeric`: it has no negative zero, and a float that JSON writes
in exponent form at or above 1e16 reads back as an integer. Before the fix a fitted model holding
-0.0 broke the hash chain on PostgreSQL (LEDGER_INVALID on every later risk decision).
"""

import math

from sqlalchemy import select
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session

from labeltwin.domain.hashing import canonical_json, storable
from labeltwin_api.db import models as m
from labeltwin_api.services import ledger

PAYLOAD = {
    "negative_zero": -0.0,
    "nested": {"matrix": [[-0.0, 1.5], [2.975074789439605, -0.0]], "pair": (-0.0, 0.25)},
    "large": 1e16,
    "large_negative": -2.5e20,
    "small": 1e-7,
    "integer": 3,
    "flag": True,
}


def test_negative_zero_and_large_floats_survive_a_database_round_trip(
    migrated_engine: Engine,
) -> None:
    """FR-54: the chain verifies after re-reading payloads with -0.0 and floats >= 1e16."""
    with Session(migrated_engine) as s:
        ledger.append(s, "test:numbers", None, "NUMBERS", PAYLOAD)
        ledger.append(s, "test:numbers", None, "AFTER", {"ok": 1})
        s.commit()

    with Session(migrated_engine) as s:
        report = ledger.verify(s)
        assert report.ok, report
        stored = s.scalars(
            select(m.AuditEvent.canonical_payload_json).where(m.AuditEvent.event_type == "NUMBERS")
        ).one()

    assert canonical_json(storable(stored)) == canonical_json(stored)  # no -0.0, no 1e+16 left
    assert math.copysign(1.0, stored["negative_zero"]) == 1.0
    assert stored["nested"]["matrix"] == [[0.0, 1.5], [2.975074789439605, 0.0]]
    assert stored["nested"]["pair"] == [0.0, 0.25]
    assert stored["large"] == 10**16 and isinstance(stored["large"], int)
    assert stored["large_negative"] == -25 * 10**19
    assert stored["small"] == 1e-7 and stored["integer"] == 3 and stored["flag"] is True
