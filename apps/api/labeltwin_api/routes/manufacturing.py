"""Simulated line-side check API (review fix 7, ADR-025). Never real line clearance."""

from datetime import date
from typing import Annotated, Any, Literal

from fastapi import APIRouter, Depends, Response
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.orm import Session

from labeltwin.domain.enums import Role
from labeltwin.rules.loader import Dataset
from labeltwin_api.auth import current_user, require_roles
from labeltwin_api.db import get_session
from labeltwin_api.db import models as m
from labeltwin_api.deps import get_store, library_dataset
from labeltwin_api.services import governance as gov
from labeltwin_api.services import manufacturing as svc
from labeltwin_api.storage import LocalArtifactStore

router = APIRouter(prefix="/api/v1", tags=["manufacturing (simulated)"])
DbSession = Annotated[Session, Depends(get_session)]
Data = Annotated[Dataset, Depends(library_dataset)]
Store = Annotated[LocalArtifactStore, Depends(get_store)]
Planner = Annotated[m.User, Depends(require_roles(Role.ENGINEER, Role.QA))]
Operator = Annotated[m.User, Depends(require_roles(Role.OPERATOR))]
LineUser = Annotated[m.User, Depends(require_roles(Role.OPERATOR, Role.ENGINEER, Role.QA))]
Anyone = Annotated[m.User, Depends(current_user)]


class WorkOrderRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    sku: str = Field(max_length=60)
    pack_level: Literal["unit", "shelf"]
    market: Literal["US", "EU"]
    language: str = Field(pattern=r"^[a-z]{2}$")
    lot: str = Field(pattern=r"^[A-Za-z0-9-]{1,20}$")
    effective_date: date


class ScanRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    file_b64: str = Field(max_length=12_000_000)
    kind: Literal["pdf", "png"]


@router.post("/work-orders", status_code=201)
def create(req: WorkOrderRequest, session: DbSession, ds: Data, user: Planner) -> dict[str, Any]:
    return gov.guard(
        lambda: svc.create_work_order(
            session,
            ds,
            user,
            req.sku,
            req.pack_level,
            req.market,
            req.language,
            req.lot,
            req.effective_date,
        )
    )


@router.get("/work-orders")
def list_all(session: DbSession, _: Anyone) -> list[dict[str, Any]]:
    return svc.list_work_orders(session)


@router.get("/work-orders/{wo_id}")
def get_one(wo_id: str, session: DbSession, _: Anyone) -> dict[str, Any]:
    return gov.guard(lambda: svc.view(session, wo_id))


@router.get("/work-orders/{wo_id}/print-job.pdf")
def print_job(wo_id: str, session: DbSession, store: Store, _: LineUser) -> Response:
    data = gov.guard(lambda: svc.print_job(session, store, wo_id))
    return Response(content=data, media_type="application/pdf")


@router.post("/work-orders/{wo_id}/scan")
def scan(
    wo_id: str, req: ScanRequest, session: DbSession, ds: Data, store: Store, user: Operator
) -> dict[str, Any]:
    return gov.guard(lambda: svc.scan(session, ds, user, wo_id, req.file_b64, req.kind, store))


class PairRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    pouch: ScanRequest
    carton: ScanRequest
    capture_source: Literal["digital", "printed_capture"]


@router.post("/work-orders/{wo_id}/pair-scan")
def pair_scan(
    wo_id: str, req: PairRequest, session: DbSession, ds: Data, user: Operator
) -> dict[str, Any]:
    return gov.guard(
        lambda: svc.scan_pair(
            session,
            ds,
            user,
            wo_id,
            (req.pouch.file_b64, req.pouch.kind),
            (req.carton.file_b64, req.carton.kind),
            req.capture_source,
        )
    )


class IdentityRequest(PairRequest):
    challenge_case_hash: str | None = Field(default=None, pattern=r"^sha256:[0-9a-f]{64}$")
    mock_product: ScanRequest | None = None


@router.post("/work-orders/{wo_id}/identity-scan")
def identity_scan(
    wo_id: str, req: IdentityRequest, session: DbSession, ds: Data, user: Operator
) -> dict[str, Any]:
    return gov.guard(
        lambda: svc.scan_pair(
            session,
            ds,
            user,
            wo_id,
            (req.pouch.file_b64, req.pouch.kind),
            (req.carton.file_b64, req.carton.kind),
            req.capture_source,
            full_identity=True,
            challenge_case_hash=req.challenge_case_hash,
            token=(req.mock_product.file_b64, req.mock_product.kind) if req.mock_product else None,
        )
    )
