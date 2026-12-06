"""Wording assistant for the phrase library (FR-64, ADR-034). AI drafts; people adopt (as a
DRAFT that blocks labels) and an RA who did not adopt it approves. Nothing here releases a label."""

from typing import Annotated, Any

from fastapi import APIRouter, Depends
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.orm import Session

from labeltwin.domain.enums import Role
from labeltwin.rules.loader import Dataset
from labeltwin_api.auth import current_user, require_roles
from labeltwin_api.config import Settings, get_settings
from labeltwin_api.db import get_session
from labeltwin_api.db import models as m
from labeltwin_api.deps import library_dataset
from labeltwin_api.services import governance as gov
from labeltwin_api.services import phrase_drafts as svc

router = APIRouter(prefix="/api/v1/phrase-drafts", tags=["wording assistant (AI-assisted)"])
DbSession = Annotated[Session, Depends(get_session)]
Data = Annotated[Dataset, Depends(library_dataset)]
Cfg = Annotated[Settings, Depends(get_settings)]
Anyone = Annotated[m.User, Depends(current_user)]
Author = Annotated[m.User, Depends(require_roles(Role.ENGINEER, Role.RA))]
Ra = Annotated[m.User, Depends(require_roles(Role.RA))]


class _Body(BaseModel):
    model_config = ConfigDict(extra="forbid")


class DraftRequestBody(_Body):
    phrase_key: str = Field(pattern=r"^[A-Z][A-Z0-9_]{0,63}$")
    language: str = Field(pattern=r"^[a-z]{2}$")
    note: str = Field(default="", max_length=300)


class AdoptBody(_Body):
    text: str | None = Field(default=None, max_length=2000)  # a person's edit, re-checked


class ApproveBody(_Body):
    reason: str = Field(min_length=1, max_length=500)
    text_sha256: str = Field(pattern=r"^sha256:[0-9a-f]{64}$")


class ReasonBody(_Body):
    reason: str = Field(min_length=1, max_length=500)


@router.get("")
def listing(session: DbSession, ds: Data, cfg: Cfg, _: Anyone) -> dict[str, Any]:
    return gov.guard(lambda: svc.listing(session, ds, cfg))


@router.post("", status_code=201)
def request(
    body: DraftRequestBody, session: DbSession, ds: Data, cfg: Cfg, user: Author
) -> dict[str, Any]:
    return gov.guard(
        lambda: svc.request(session, ds, cfg, user, body.phrase_key, body.language, body.note)
    )


@router.post("/{draft_id}/adopt")
def adopt(
    draft_id: str, body: AdoptBody, session: DbSession, ds: Data, user: Author
) -> dict[str, Any]:
    return gov.guard(lambda: svc.adopt(session, ds, user, draft_id, body.text))


@router.post("/{draft_id}/approve")
def approve(draft_id: str, body: ApproveBody, session: DbSession, user: Ra) -> dict[str, Any]:
    return gov.guard(lambda: svc.approve(session, user, draft_id, body.reason, body.text_sha256))


@router.post("/{draft_id}/withdraw")
def withdraw(draft_id: str, body: ReasonBody, session: DbSession, user: Ra) -> dict[str, Any]:
    return gov.guard(lambda: svc.withdraw(session, user, draft_id, body.reason))


@router.post("/{draft_id}/dismiss")
def dismiss(draft_id: str, body: ReasonBody, session: DbSession, user: Author) -> dict[str, Any]:
    return gov.guard(lambda: svc.dismiss(session, user, draft_id, body.reason))
