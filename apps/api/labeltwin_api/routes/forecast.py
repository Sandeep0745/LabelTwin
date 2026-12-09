"""Change forecast (FR-80, ADR-050): which labels in effect would fail if a rule or the product
changed? Read-only and advisory."""

from typing import Annotated, Any

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from labeltwin.rules.loader import Dataset
from labeltwin_api.auth import current_user
from labeltwin_api.db import get_session
from labeltwin_api.db import models as m
from labeltwin_api.deps import library_dataset
from labeltwin_api.services import forecast as svc
from labeltwin_api.services import governance as gov

router = APIRouter(prefix="/api/v1/forecast", tags=["change forecast (advisory)"])


@router.get("")
def change_forecast(
    session: Annotated[Session, Depends(get_session)],
    ds: Annotated[Dataset, Depends(library_dataset)],
    _: Annotated[m.User, Depends(current_user)],
    product: Annotated[str, Query(pattern=r"^[A-Z0-9][A-Z0-9-]{0,39}$")] = "CVC-7020",
) -> dict[str, Any]:
    return gov.guard(lambda: svc.run(session, ds, product))
