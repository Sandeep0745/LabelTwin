"""Canonical JSON and SHA-256 for snapshot, rule, fixture, artifact and ledger hashes (I-8).

Canonical form: sorted keys, compact separators, UTF-8, no NaN. Identical content always gives an
identical hash. Never put timestamps inside a content hash.
"""

import hashlib
import json
import math
from collections.abc import Mapping
from typing import Any

# Python's JSON writes floats at or above this magnitude in exponent form ("1e+16").
EXPONENT_FLOAT = 1e16


def storable(value: Any) -> Any:
    """`value` as every supported JSON column reads it back. Hash this form before storing.

    PostgreSQL JSONB keeps numbers as `numeric`: it has no negative zero (-0.0 reads back as 0.0),
    and an exponent-form float >= 1e16 reads back as an integer. SQLite keeps the text unchanged.
    Tuples become lists, as JSON does anyway. Deliberately not applied inside `content_hash`, so
    hashes already recorded are unchanged; callers apply it to new values they will store.
    """
    if isinstance(value, float):
        if value == 0.0:
            return 0.0
        if math.isfinite(value) and abs(value) >= EXPONENT_FLOAT:
            return int(value)  # exact: every float this large is a whole number
        return value  # NaN and infinity still fail in canonical_json (allow_nan=False)
    if isinstance(value, Mapping):
        return {k: storable(v) for k, v in value.items()}
    if isinstance(value, list | tuple):
        return [storable(v) for v in value]
    return value


def canonical_json(value: Any) -> str:
    return json.dumps(
        value, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False
    )


def sha256_hex(data: str | bytes) -> str:
    raw = data.encode("utf-8") if isinstance(data, str) else data
    return hashlib.sha256(raw).hexdigest()


def content_hash(value: Any) -> str:
    """'sha256:<hex>' of the canonical JSON of a value."""
    return f"sha256:{sha256_hex(canonical_json(value))}"


def bytes_hash(data: bytes) -> str:
    return f"sha256:{sha256_hex(data)}"
