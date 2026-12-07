"""Auth, signatures, audit, judge sandbox and operator reset (PROJECT.md §6.1; FR-50…FR-57, FR-72).

Signing needs password re-entry and the artifact hash the signer reviewed. Wording everywhere:
"Part 11-style demonstration controls", never "Part 11 compliant".
"""

from typing import Annotated, Any, Literal

from fastapi import APIRouter, Depends, Request, Response
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.orm import Session

from labeltwin.domain.enums import Role
from labeltwin.governance.ledger import Anchor, check_anchors
from labeltwin.rules.loader import Dataset
from labeltwin_api.auth import (
    CurrentUser,
    Limiter,
    check_password,
    end_session,
    optional_user,
    require_roles,
    start_session,
)
from labeltwin_api.config import Settings, get_settings
from labeltwin_api.db import get_session
from labeltwin_api.db import models as m
from labeltwin_api.deps import get_store, variant_dataset, workflow_dataset
from labeltwin_api.idempotency import IdemKey, run_once
from labeltwin_api.routes.errors import ApiError
from labeltwin_api.services import governance as gov
from labeltwin_api.services import labels as lsvc
from labeltwin_api.services import ledger
from labeltwin_api.services import sandbox as sbx
from labeltwin_api.storage import LocalArtifactStore

router = APIRouter(prefix="/api/v1", tags=["governance"])
DbSession = Annotated[Session, Depends(get_session)]
Data = Annotated[Dataset, Depends(workflow_dataset)]
Store = Annotated[LocalArtifactStore, Depends(get_store)]
Cfg = Annotated[Settings, Depends(get_settings)]


def _me(user: m.User) -> dict[str, Any]:
    return {"user_id": user.id, "display_name": user.display_name, "role": user.role.value}


class LoginRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    user_id: str = Field(max_length=64)
    password: str = Field(max_length=200)


@router.post("/auth/login")
def login(
    req: LoginRequest, response: Response, session: DbSession, cfg: Cfg, limiter: Limiter
) -> dict[str, Any]:
    limiter.check(req.user_id)  # unknown IDs are counted too, so 429 reveals nothing (ADR-019)
    user = session.get(m.User, req.user_id)
    if not check_password(user, req.password) or user is None or user.disabled_at is not None:
        limiter.failed(req.user_id)
        raise ApiError(401, "LOGIN_FAILED", "unknown user or wrong password")
    limiter.succeeded(user.id)
    start_session(session, user, cfg, response)
    session.commit()
    return _me(user)


@router.post("/auth/logout")
def logout(request: Request, response: Response, session: DbSession, cfg: Cfg) -> dict[str, Any]:
    end_session(session, request, cfg)
    session.commit()
    response.delete_cookie("lt_session", path="/")
    return {"signed_out": True}


@router.get("/auth/me")
def me(user: Annotated[m.User | None, Depends(optional_user)]) -> dict[str, Any] | None:
    return _me(user) if user else None


class DecisionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    decision: Literal["APPROVE", "REJECT", "NEEDS_CORRECTION", "ABSTAIN"]
    reason: str = Field(min_length=3, max_length=1000)
    password: str = Field(min_length=1, max_length=200)  # re-entered at signing
    artifact_hash: str = Field(pattern=r"^sha256:[0-9a-f]{64}$")  # what the signer reviewed


@router.post("/approvals/{rev_id}/decision")
def decision(
    rev_id: str,
    req: DecisionRequest,
    response: Response,
    session: DbSession,
    ds: Data,
    store: Store,
    user: Annotated[m.User, Depends(require_roles(Role.RA, Role.QA))],
    limiter: Limiter,
    key: IdemKey,
) -> dict[str, Any]:
    """Sign. Needs an Idempotency-Key; a wrong password counts toward the same limit as login
    (ADR-019). A replay returns the stored signature without re-checking the password."""

    def sign() -> dict[str, Any]:
        limiter.check(user.id)
        try:
            result: dict[str, Any] = gov.guard(
                lambda: gov.decide(
                    session,
                    ds,
                    store,
                    user,
                    rev_id,
                    req.decision,
                    req.reason,
                    req.password,
                    req.artifact_hash,
                )
            )
        except ApiError as exc:
            if exc.code == "SIGNATURE_FAILED":
                limiter.failed(user.id)
            raise
        limiter.succeeded(user.id)
        return result

    payload = {"decision": req.decision, "reason": req.reason, "artifact_hash": req.artifact_hash}
    return run_once(session, response, user.id, key, f"approval.decision:{rev_id}", payload, sign)


@router.get("/approvals/{rev_id}")
def approvals(rev_id: str, session: DbSession) -> list[dict[str, Any]]:
    gov.guard(lambda: lsvc._revision(session, rev_id))
    return gov.approvals_view(session, rev_id)


@router.get("/audit/verify-chain")
def verify_chain(
    session: DbSession,
    store: Store,
    _: CurrentUser,
    seq: int | None = None,
    event_hash: str | None = None,
) -> dict[str, Any]:
    """Chain + the stored anchors; optionally also a head from an exported evidence pack
    (`audit/ledger_head.json`), which lives outside this server entirely."""
    report = ledger.verify(session, ledger.anchors_file(store.root))
    if seq is not None and event_hash is not None:
        hashes = {e["seq"]: e["event_hash"] for e in ledger.all_heads(session)}
        report = check_anchors(report, hashes, [Anchor(seq, event_hash, "exported evidence pack")])
    return report.as_dict()


@router.get("/audit/{rev_id}")
def audit(rev_id: str, session: DbSession, _: CurrentUser) -> dict[str, Any]:
    rev = gov.guard(lambda: lsvc._revision(session, rev_id))
    refs = [f"revision:{rev_id}"] + (
        [f"change:{rev.change_request_id}"] if rev.change_request_id else []
    )
    return {"revision_id": rev_id, "events": ledger.events_for(session, refs)}


class InjectRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    revision_id: str = Field(max_length=160)
    fault: sbx.Fault
    value: str | None = Field(None, max_length=64)


@router.post("/sandbox/inject", status_code=201)
def inject(
    req: InjectRequest, session: DbSession, ds: Data, store: Store, user: CurrentUser
) -> dict[str, Any]:
    revision = session.get(m.LabelRevision, req.revision_id)
    if revision:
        ds = variant_dataset(ds, session, revision.variant_id)
    result: dict[str, Any] = gov.guard(
        lambda: sbx.inject(session, ds, store, user, req.revision_id, req.fault, req.value)
    )
    return result


@router.post("/demo/seed")
def demo_seed(session: DbSession, ds: Data, cfg: Cfg, user: CurrentUser) -> dict[str, Any]:
    allowed = cfg.app_env in {"development", "test"} or cfg.allow_public_demo_reset
    result: dict[str, Any] = gov.guard(lambda: gov.demo_reset(session, ds, user, allowed))
    return result
