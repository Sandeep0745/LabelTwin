"""Source re-check of saved regulation text (FR-48, ADR-032). Advisory and offline: it never
changes a rule, a snapshot or a label, and never fetches anything from the network."""

from typing import Annotated, Any

from fastapi import APIRouter, Depends
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.orm import Session

from labeltwin.rules.loader import Dataset
from labeltwin_api.auth import current_user
from labeltwin_api.db import get_session
from labeltwin_api.db import models as m
from labeltwin_api.deps import library_dataset
from labeltwin_api.services import governance as gov
from labeltwin_api.services import source_recheck as svc

router = APIRouter(prefix="/api/v1/regulatory-sources", tags=["source re-check (advisory)"])
DbSession = Annotated[Session, Depends(get_session)]
Data = Annotated[Dataset, Depends(library_dataset)]
Anyone = Annotated[m.User, Depends(current_user)]


@router.get("")
def list_sources(ds: Data, _: Anyone) -> dict[str, Any]:
    return gov.guard(lambda: svc.list_sources(ds))


class RecheckRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    # Names only, never paths: both are matched against the files LabelTwin lists itself.
    source: str = Field(pattern=r"^[a-z0-9][a-z0-9-]{0,59}$")
    version: str | None = Field(default=None, pattern=r"^[A-Za-z0-9][A-Za-z0-9_-]{0,79}\.json$")


@router.post("/recheck")
def recheck(req: RecheckRequest, session: DbSession, ds: Data, user: Anyone) -> dict[str, Any]:
    return gov.guard(lambda: svc.run(session, ds, user, req.source, req.version))
