"""Live label scanner (feature 9): reads only, nothing is recorded."""

from typing import Annotated, Any

from fastapi import APIRouter, Body, Depends, Response
from sqlalchemy.orm import Session

from labeltwin.rules.loader import Dataset
from labeltwin_api.auth import CurrentUser
from labeltwin_api.db import get_session
from labeltwin_api.deps import get_store, workflow_dataset
from labeltwin_api.services import governance as gov
from labeltwin_api.services import live_scan as svc
from labeltwin_api.storage import LocalArtifactStore

router = APIRouter(prefix="/api/v1/live-scan", tags=["live scanner"])
DbSession = Annotated[Session, Depends(get_session)]
Data = Annotated[Dataset, Depends(workflow_dataset)]
Store = Annotated[LocalArtifactStore, Depends(get_store)]


@router.get("/{rev_id}")
def target(
    rev_id: str, session: DbSession, ds: Data, store: Store, _: CurrentUser
) -> dict[str, Any]:
    return gov.guard(lambda: svc.describe(session, ds, store, rev_id))


@router.post("/{rev_id}/frame")
def frame(
    rev_id: str,
    data: Annotated[bytes, Body(media_type="image/jpeg")],
    session: DbSession,
    ds: Data,
    store: Store,
    _: CurrentUser,
) -> dict[str, Any]:
    """One camera picture (JPEG or PNG) as the raw request body."""
    return gov.guard(lambda: svc.check(session, ds, store, rev_id, data))


@router.get("/{rev_id}/test-photo/{kind}")
def photo(
    rev_id: str, kind: str, session: DbSession, ds: Data, store: Store, _: CurrentUser
) -> Response:
    data = gov.guard(lambda: svc.photo(session, ds, store, rev_id, kind))
    return Response(content=data, media_type="image/jpeg")


@router.get("/{rev_id}/test-sheet.pdf")
def sheet(rev_id: str, session: DbSession, ds: Data, store: Store, _: CurrentUser) -> Response:
    data = gov.guard(lambda: svc.sheet(session, ds, store, rev_id))
    return Response(content=data, media_type="application/pdf")
