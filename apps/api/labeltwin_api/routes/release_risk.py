"""Rule-based release risk ranking (FR-49, ADR-033). Read-only and advisory: a triage order, not
machine learning, not a probability; the release gate never reads it."""

from typing import Annotated, Any

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from labeltwin.rules.loader import Dataset
from labeltwin_api.auth import current_user
from labeltwin_api.db import get_session
from labeltwin_api.db import models as m
from labeltwin_api.deps import library_dataset
from labeltwin_api.services import governance as gov
from labeltwin_api.services import release_risk as svc

router = APIRouter(prefix="/api/v1/release-risk", tags=["release risk (advisory)"])
DbSession = Annotated[Session, Depends(get_session)]
Data = Annotated[Dataset, Depends(library_dataset)]
Anyone = Annotated[m.User, Depends(current_user)]


@router.get("")
def ranking(
    session: DbSession,
    ds: Data,
    _: Anyone,
    product: Annotated[str | None, Query(pattern=r"^[A-Z0-9][A-Z0-9-]{0,39}$")] = None,
) -> dict[str, Any]:
    return gov.guard(lambda: svc.ranking(session, ds, product))
