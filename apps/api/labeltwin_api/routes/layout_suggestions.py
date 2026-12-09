"""Label layout suggestions (FR-67, ADR-039). Engineers ask (drafting is their step); anyone signed
in reads. Nothing is drafted here: POST /labels/draft takes the chosen option."""

from typing import Annotated, Any

from fastapi import APIRouter, Depends, Response
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.orm import Session

from labeltwin.ai.label_layout import MAX_WISH_CHARS
from labeltwin.domain.enums import Role
from labeltwin.rules.loader import Dataset
from labeltwin_api.auth import current_user, require_roles
from labeltwin_api.config import Settings, get_settings
from labeltwin_api.db import get_session
from labeltwin_api.db import models as m
from labeltwin_api.deps import get_store, workflow_dataset
from labeltwin_api.routes.labels import label_dataset
from labeltwin_api.services import governance as gov
from labeltwin_api.services import layout_suggestions as svc
from labeltwin_api.storage import LocalArtifactStore

router = APIRouter(prefix="/api/v1/layout-suggestions", tags=["label layout (AI-assisted)"])
DbSession = Annotated[Session, Depends(get_session)]
Cfg = Annotated[Settings, Depends(get_settings)]
Data = Annotated[Dataset, Depends(workflow_dataset)]
Store = Annotated[LocalArtifactStore, Depends(get_store)]
Anyone = Annotated[m.User, Depends(current_user)]
Engineer = Annotated[m.User, Depends(require_roles(Role.ENGINEER))]


class SuggestBody(BaseModel):
    model_config = ConfigDict(extra="forbid")
    variant_id: str
    change_id: str | None = None
    wish: str = Field(default="", max_length=MAX_WISH_CHARS)


@router.get("")
def listing(session: DbSession, cfg: Cfg, _: Anyone) -> dict[str, Any]:
    return gov.guard(lambda: svc.listing(session, cfg))


@router.post("", status_code=201)
def suggest(
    body: SuggestBody, session: DbSession, cfg: Cfg, ds: Data, store: Store, user: Engineer
) -> dict[str, Any]:
    ds = label_dataset(ds, session, body.variant_id, body.change_id)
    return gov.guard(
        lambda: svc.suggest(
            session, cfg, ds, store, user, body.variant_id, body.change_id, body.wish
        )
    )


@router.get("/{suggestion_id}/options/{no}.png")
def preview(suggestion_id: str, no: int, session: DbSession, store: Store, _: Anyone) -> Response:
    data = gov.guard(lambda: svc.preview(session, store, suggestion_id, no))
    return Response(content=data, media_type="image/png")
