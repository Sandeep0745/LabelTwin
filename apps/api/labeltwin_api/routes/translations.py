"""Translation check of EN/DE/FR label text (FR-47, ADR-031) and AI back-translation (FR-65,
ADR-035). Advisory: it never approves a translation or changes the phrase library."""

from typing import Annotated, Any, Literal

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.orm import Session

from labeltwin.domain.enums import Role
from labeltwin.rules.loader import Dataset
from labeltwin_api.auth import current_user, require_roles
from labeltwin_api.config import Settings, get_settings
from labeltwin_api.db import get_session
from labeltwin_api.db import models as m
from labeltwin_api.deps import library_dataset
from labeltwin_api.services import back_translation as back_svc
from labeltwin_api.services import governance as gov
from labeltwin_api.services import translation as svc

router = APIRouter(prefix="/api/v1/translations", tags=["translation check (advisory)"])
DbSession = Annotated[Session, Depends(get_session)]
Data = Annotated[Dataset, Depends(library_dataset)]
Anyone = Annotated[m.User, Depends(current_user)]


@router.get("/library")
def library(session: DbSession, ds: Data, _: Anyone) -> dict[str, Any]:
    return gov.guard(lambda: svc.library(session, ds))


@router.get("/label-set")
def label_set(
    session: DbSession,
    ds: Data,
    _: Anyone,
    sku: Annotated[str, Query(max_length=80)],
    pack_level: Annotated[str, Query(pattern=r"^[a-z_]{1,20}$")] = "unit",
    market: Literal["US", "EU"] = "EU",
    change_id: Annotated[str | None, Query(max_length=80)] = None,
) -> dict[str, Any]:
    return gov.guard(lambda: svc.label_set(session, ds, sku, pack_level, market, change_id))


class CandidateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    phrase_key: str = Field(max_length=80)
    language: str = Field(pattern=r"^[a-z]{2}$")
    text: str = Field(max_length=2000)


@router.post("/check-candidate")
def check_candidate(req: CandidateRequest, ds: Data, _: Anyone) -> dict[str, Any]:
    return gov.guard(lambda: svc.candidate(ds, req.phrase_key, req.language, req.text))


# ---- FR-65 (ADR-035): AI back-translation, advisory; engineers and RAs request, anyone reads ----

Author = Annotated[m.User, Depends(require_roles(Role.ENGINEER, Role.RA))]
Cfg = Annotated[Settings, Depends(get_settings)]


class BackTranslateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    phrase_key: str = Field(pattern=r"^[A-Z][A-Z0-9_]{0,63}$")
    language: str = Field(pattern=r"^[a-z]{2}$")


@router.post("/back-translate", status_code=201)
def back_translate(
    req: BackTranslateRequest, session: DbSession, ds: Data, cfg: Cfg, user: Author
) -> dict[str, Any]:
    return gov.guard(lambda: back_svc.request(session, ds, cfg, user, req.phrase_key, req.language))


@router.get("/back-translations")
def back_translations(
    session: DbSession,
    ds: Data,
    _: Anyone,
    phrase_key: Annotated[str | None, Query(pattern=r"^[A-Z][A-Z0-9_]{0,63}$")] = None,
    language: Annotated[str | None, Query(pattern=r"^[a-z]{2}$")] = None,
) -> dict[str, Any]:
    return gov.guard(lambda: back_svc.listing(session, ds, phrase_key, language))
