"""State changes with their ledger event, in the caller's transaction (FR-50, FR-54; I-6)."""

from collections.abc import Mapping
from typing import Any

from sqlalchemy.orm import Session

from labeltwin.governance.states import change_transition, revision_transition
from labeltwin_api.db import models as m
from labeltwin_api.services import ledger


class WorkflowError(Exception):
    """A refused workflow action: mapped to a typed API error, nothing is changed."""

    def __init__(
        self, status: int, code: str, message: str, details: Mapping[str, Any] | None = None
    ) -> None:
        super().__init__(message)
        self.status, self.code, self.message = status, code, message
        self.details = dict(details or {})


def move_revision(
    session: Session,
    rev: m.LabelRevision,
    target: str,
    actor_id: str | None,
    event_type: str,
    payload: Mapping[str, Any] | None = None,
) -> None:
    previous = rev.status
    rev.status = revision_transition(previous, target).value
    ledger.append(
        session,
        f"revision:{rev.id}",
        actor_id,
        event_type,
        {"from": previous, "to": rev.status, **(payload or {})},
    )


def move_change(
    session: Session,
    cr: m.ChangeRequest,
    target: str,
    actor_id: str | None,
    event_type: str,
    payload: Mapping[str, Any] | None = None,
) -> None:
    previous = cr.status
    cr.status = change_transition(previous, target).value
    ledger.append(
        session,
        f"change:{cr.id}",
        actor_id,
        event_type,
        {"from": previous, "to": cr.status, **(payload or {})},
    )
