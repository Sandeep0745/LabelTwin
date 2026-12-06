"""Idempotency keys for approval decisions, releases and change commits (PROJECT.md §6.1; ADR-019).

The client sends `Idempotency-Key: <16-100 chars of A-Z a-z 0-9 _ ->`, fresh per user action and
reused only to retry that same action. Keys are scoped per user.

* First use: the key row is added to the session BEFORE the action runs, so the action's own
  commit stores the key and the state change in one transaction. A retry can therefore never
  run the action twice, even if the reply was lost. The reply is stored after the action.
* Same key, same request: the stored reply is returned with `Idempotent-Replayed: true`, and no
  new signature, ledger entry or state change is made.
* Same key, different request: 422 IDEMPOTENCY_KEY_REUSED.
* Key stored but no reply yet (in progress, or interrupted after the commit): 409
  IDEMPOTENCY_IN_PROGRESS; the client should reload the record's state.
* A failed action leaves no key, so the client may retry it with the same key.

The request fingerprint never includes the password re-entered at signing.
"""

import hashlib
import json
import re
from collections.abc import Callable, Mapping
from typing import Annotated, Any

from fastapi import Depends, Header, Response
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from labeltwin_api.db import models as m
from labeltwin_api.routes.errors import ApiError

HEADER = "Idempotency-Key"
REPLAYED_HEADER = "Idempotent-Replayed"
KEY_PATTERN = re.compile(r"^[A-Za-z0-9_-]{16,100}$")


def idempotency_key(key: Annotated[str | None, Header(alias=HEADER)] = None) -> str:
    if key is None:
        raise ApiError(
            400, "IDEMPOTENCY_KEY_REQUIRED", f"send an {HEADER} header (fresh per action)"
        )
    if not KEY_PATTERN.fullmatch(key):
        raise ApiError(
            400, "IDEMPOTENCY_KEY_INVALID", f"{HEADER} must be 16-100 of A-Z a-z 0-9 _ -"
        )
    return key


IdemKey = Annotated[str, Depends(idempotency_key)]


def fingerprint(scope: str, payload: Mapping[str, Any]) -> str:
    canonical = json.dumps(
        {"scope": scope, "payload": payload}, sort_keys=True, separators=(",", ":")
    )
    return "sha256:" + hashlib.sha256(canonical.encode()).hexdigest()


def _in_progress() -> ApiError:
    return ApiError(
        409,
        "IDEMPOTENCY_IN_PROGRESS",
        "a request with this key is in progress or was interrupted; reload the record's state",
    )


def run_once(
    session: Session,
    response: Response,
    user_id: str,
    key: str,
    scope: str,
    payload: Mapping[str, Any],
    action: Callable[[], dict[str, Any]],
) -> dict[str, Any]:
    request_hash = fingerprint(scope, payload)
    row = session.get(m.IdempotencyKey, (user_id, key))
    if row is not None:
        if row.request_hash != request_hash:
            raise ApiError(
                422,
                "IDEMPOTENCY_KEY_REUSED",
                "this key was already used for a different request; send a fresh key",
                {"first_used_for": row.scope},
            )
        if row.response_json is None:
            raise _in_progress()
        response.headers[REPLAYED_HEADER] = "true"
        stored: dict[str, Any] = row.response_json
        return stored

    session.add(m.IdempotencyKey(user_id=user_id, key=key, scope=scope, request_hash=request_hash))
    try:
        session.flush()
    except IntegrityError as exc:  # the same key arrived twice at the same moment
        session.rollback()
        raise _in_progress() from exc
    try:
        result = action()  # commits the key together with the state change
    except BaseException:
        # Failed actions leave no key. Usually the key was never committed and rollback drops
        # it; a refused release commits its RELEASE_REFUSED ledger entry first, so delete it.
        session.rollback()
        leftover = session.get(m.IdempotencyKey, (user_id, key))
        if leftover is not None and leftover.response_json is None:
            session.delete(leftover)
            session.commit()
        raise
    done = session.get(m.IdempotencyKey, (user_id, key))
    if done is not None:
        done.status_code = 200
        done.response_json = result
        session.commit()
    return result
