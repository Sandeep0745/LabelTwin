"""Compliance check of an uploaded label PDF (FR-45, ADR-029) and artwork comparison (FR-46,
ADR-030). Advisory: never signs or releases."""

from datetime import date
from typing import Annotated, Any, Self

from fastapi import APIRouter, Depends
from pydantic import BaseModel, ConfigDict, Field, model_validator
from sqlalchemy.orm import Session

from labeltwin.rules.loader import Dataset
from labeltwin_api.auth import current_user
from labeltwin_api.db import get_session
from labeltwin_api.db import models as m
from labeltwin_api.deps import get_store, library_dataset
from labeltwin_api.services import artwork_compare as compare_svc
from labeltwin_api.services import governance as gov
from labeltwin_api.services import upload_check as svc
from labeltwin_api.storage import LocalArtifactStore

router = APIRouter(prefix="/api/v1", tags=["compliance check (advisory)"])
DbSession = Annotated[Session, Depends(get_session)]
Data = Annotated[Dataset, Depends(library_dataset)]
Anyone = Annotated[m.User, Depends(current_user)]
Store = Annotated[LocalArtifactStore, Depends(get_store)]


class UploadCheckRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    variant_id: str = Field(max_length=120)
    file_b64: str = Field(max_length=12_000_000)
    change_id: str | None = Field(default=None, max_length=80)
    lot: str | None = Field(default=None, pattern=r"^[!-~]{1,20}$")  # GS1 AI (10): printable
    expiry: date | None = None


@router.post("/compliance/check-upload")
def check_upload(
    req: UploadCheckRequest, session: DbSession, ds: Data, user: Anyone
) -> dict[str, Any]:
    return gov.guard(
        lambda: svc.check(
            session, ds, user, req.variant_id, req.file_b64, req.change_id, req.lot, req.expiry
        )
    )


class CompareRequest(BaseModel):
    """The approved side is exactly one of: an uploaded file, a released LabelTwin revision."""

    model_config = ConfigDict(extra="forbid")
    revised_file_b64: str = Field(max_length=12_000_000)
    approved_file_b64: str | None = Field(default=None, max_length=12_000_000)
    approved_revision_id: str | None = Field(default=None, max_length=160)

    @model_validator(mode="after")
    def one_approved_source(self) -> Self:
        if (self.approved_file_b64 is None) == (self.approved_revision_id is None):
            raise ValueError("give exactly one of approved_file_b64 or approved_revision_id")
        return self


@router.post("/compliance/compare-artwork")
def compare_artwork(
    req: CompareRequest, session: DbSession, store: Store, user: Anyone
) -> dict[str, Any]:
    return gov.guard(
        lambda: compare_svc.compare(
            session,
            store,
            user,
            req.revised_file_b64,
            req.approved_file_b64,
            req.approved_revision_id,
        )
    )
