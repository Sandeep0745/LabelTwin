"""Prompt to label (FR-66, ADR-036). A plain-language request is read into the Label Studio form;
nothing is drafted here. Engineers ask (drafting is their step); anyone signed in reads."""

from typing import Annotated, Any

from fastapi import APIRouter, Depends
from pydantic import BaseModel, ConfigDict, Field, field_validator
from sqlalchemy.orm import Session

from labeltwin.ai.label_prompt import MAX_REQUEST_CHARS
from labeltwin.domain.enums import Role
from labeltwin.rules.loader import Dataset
from labeltwin_api.auth import current_user, require_roles
from labeltwin_api.config import Settings, get_settings
from labeltwin_api.db import get_session
from labeltwin_api.db import models as m
from labeltwin_api.deps import get_dataset
from labeltwin_api.services import governance as gov
from labeltwin_api.services import label_prompts as svc

router = APIRouter(prefix="/api/v1/label-prompts", tags=["prompt to label (AI-assisted)"])
DbSession = Annotated[Session, Depends(get_session)]
Ds = Annotated[Dataset, Depends(get_dataset)]
Cfg = Annotated[Settings, Depends(get_settings)]
Anyone = Annotated[m.User, Depends(current_user)]
Engineer = Annotated[m.User, Depends(require_roles(Role.ENGINEER))]


class PromptBody(BaseModel):
    model_config = ConfigDict(extra="forbid")
    text: str = Field(max_length=MAX_REQUEST_CHARS)

    @field_validator("text")
    @classmethod
    def _not_blank(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("the request is empty")
        return value


@router.get("")
def listing(session: DbSession, ds: Ds, cfg: Cfg, _: Anyone) -> dict[str, Any]:
    return gov.guard(lambda: svc.listing(session, ds, cfg))


@router.post("", status_code=201)
def read(body: PromptBody, session: DbSession, ds: Ds, cfg: Cfg, user: Engineer) -> dict[str, Any]:
    return gov.guard(lambda: svc.read(session, ds, cfg, user, body.text))
