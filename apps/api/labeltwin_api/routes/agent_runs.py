"""Agent run (FR-76, ADR-045). An engineer starts a run and makes its decisions; anyone signed in
may follow it. No endpoint here can approve wording, sign or release."""

from typing import Annotated, Any, Literal

from fastapi import APIRouter, Depends
from pydantic import BaseModel, ConfigDict, Field, field_validator
from sqlalchemy.orm import Session

from labeltwin.ai.change_prompt import MAX_REQUEST_CHARS
from labeltwin.ai.label_layout import MAX_WISH_CHARS
from labeltwin.domain.enums import Role
from labeltwin.rules.loader import Dataset
from labeltwin_api.auth import current_user, require_roles
from labeltwin_api.config import Settings, get_settings
from labeltwin_api.db import get_session
from labeltwin_api.db import models as m
from labeltwin_api.deps import get_store, library_dataset
from labeltwin_api.services import agent_runs as svc
from labeltwin_api.services import governance as gov
from labeltwin_api.storage import LocalArtifactStore

router = APIRouter(prefix="/api/v1/agent-runs", tags=["agent run (AI-assisted)"])
DbSession = Annotated[Session, Depends(get_session)]
Data = Annotated[Dataset, Depends(library_dataset)]
Cfg = Annotated[Settings, Depends(get_settings)]
Store = Annotated[LocalArtifactStore, Depends(get_store)]
Anyone = Annotated[m.User, Depends(current_user)]
Engineer = Annotated[m.User, Depends(require_roles(Role.ENGINEER))]


class StartBody(BaseModel):
    model_config = ConfigDict(extra="forbid")
    text: str = Field(max_length=MAX_REQUEST_CHARS)
    wish: str = Field(default="", max_length=MAX_WISH_CHARS)

    @field_validator("text")
    @classmethod
    def _not_blank(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("the request is empty")
        return value


class ProceedBody(BaseModel):
    model_config = ConfigDict(extra="forbid")
    stage: Literal["WAITING_WORDING", "WAITING_CONFIRM", "WAITING_LAYOUT"]
    option: int | None = None  # the layout option, at WAITING_LAYOUT


@router.get("")
def listing(session: DbSession, _: Anyone) -> dict[str, Any]:
    return svc.listing(session)


@router.get("/{run_id}")
def detail(run_id: str, session: DbSession, _: Anyone) -> dict[str, Any]:
    return gov.guard(lambda: svc.view(session, svc.get(session, run_id)))


@router.post("", status_code=201)
def start(
    body: StartBody, session: DbSession, ds: Data, cfg: Cfg, user: Engineer
) -> dict[str, Any]:
    return gov.guard(lambda: svc.start(session, ds, cfg, user, body.text, body.wish))


@router.post("/{run_id}/continue")
def proceed(
    run_id: str,
    body: ProceedBody,
    session: DbSession,
    ds: Data,
    cfg: Cfg,
    store: Store,
    user: Engineer,
) -> dict[str, Any]:
    return gov.guard(
        lambda: svc.proceed(session, ds, cfg, store, user, run_id, body.stage, body.option)
    )
