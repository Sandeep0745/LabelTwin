"""Authenticated approval and replayable decisions for the study risk prototype."""

from typing import Annotated, Any, Literal

from fastapi import APIRouter, Depends
from pydantic import BaseModel, ConfigDict
from sqlalchemy.orm import Session

from labeltwin.domain.enums import Role
from labeltwin.domain.perception import Digest, Identifier
from labeltwin.domain.perception_risk import PairForecast, PairPolicy, assess
from labeltwin_api.auth import require_roles
from labeltwin_api.db import get_session, models
from labeltwin_api.routes.errors import ApiError
from labeltwin_api.services import ledger

router = APIRouter(prefix="/api/v1/perception-risk", tags=["perception risk"])
DB = Annotated[Session, Depends(get_session)]
RA = Annotated[models.User, Depends(require_roles(Role.RA))]
QA = Annotated[models.User, Depends(require_roles(Role.QA))]
Reviewer = Annotated[models.User, Depends(require_roles(Role.RA, Role.QA, Role.ENGINEER))]


class Action(BaseModel):
    model_config = ConfigDict(extra="forbid")
    action: Literal["approve", "revoke"]
    reason: Identifier


class PolicyAction(Action):
    policy: PairPolicy


class ModelAction(Action):
    forecast: PairForecast


class Evaluation(BaseModel):
    model_config = ConfigDict(extra="forbid")
    policy: PairPolicy
    forecast: PairForecast


def record(
    db: Session, user: models.User, kind: str, digest: str, request: Action
) -> dict[str, str]:
    row = ledger.append(
        db, f"risk-{kind}/{digest}", user.id, request.action, request.model_dump(mode="json")
    )
    token = row.event_hash
    db.commit()
    return {"event_hash": token, "subject_hash": digest}


@router.post("/policies")
def policy(request: PolicyAction, db: DB, user: RA) -> dict[str, str]:
    return record(db, user, "policy", request.policy.digest(), request)


@router.post("/model-use")
def model_use(request: ModelAction, db: DB, user: QA) -> dict[str, str]:
    if request.forecast.model_hash is None and request.action == "approve":
        raise ApiError(422, "MODEL_UNAVAILABLE", "A fitted model is required")
    return record(db, user, "model", request.forecast.digest(), request)


def approval(db: Session, kind: str, digest: str) -> str | None:
    events = ledger.events_for(db, [f"risk-{kind}/{digest}"])
    if events and events[-1]["event_type"] == "approve":
        return str(events[-1]["event_hash"])
    return None


@router.post("/decisions")
def decide(request: Evaluation, db: DB, user: Reviewer) -> dict[str, Any]:
    p, f = request.policy, request.forecast
    if not ledger.verify(db).ok:
        raise ApiError(409, "LEDGER_INVALID", "Approval history failed verification")
    result = assess(f, p, approval(db, "policy", p.digest()), approval(db, "model", f.digest()))
    payload = dict(result=result, **request.model_dump(mode="json"))
    row = ledger.append(
        db, "risk-decisions/" + f.family_hash, user.id, "PAIR_RISK_DECISION", payload
    )
    token = row.event_hash
    db.commit()
    return dict(event_hash=token, **result)


@router.get("/families/{family_hash}/decisions")
def history(family_hash: Digest, db: DB, user: Reviewer) -> list[dict[str, Any]]:
    return ledger.events_for(db, ["risk-decisions/" + family_hash])
