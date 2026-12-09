"""Label drafting, artwork, redline, verification, trace and evidence endpoints (PROJECT.md §6.1).

Drafting and verifying need an ENGINEER session; reads stay open (synthetic demo data only),
except the evidence pack and audit trail, which need any signed-in user.
"""

from typing import Annotated, Any, Literal

from fastapi import APIRouter, Depends, Query, Response
from pydantic import BaseModel, ConfigDict, model_validator
from sqlalchemy import select
from sqlalchemy.orm import Session

from labeltwin.domain.enums import Role
from labeltwin.rules.loader import Dataset
from labeltwin_api.auth import CurrentUser, require_roles
from labeltwin_api.db import get_session
from labeltwin_api.db import models as m
from labeltwin_api.deps import get_store, variant_dataset, workflow_dataset
from labeltwin_api.idempotency import IdemKey, run_once
from labeltwin_api.routes.errors import ApiError
from labeltwin_api.services import evidence as evsvc
from labeltwin_api.services import governance as gov
from labeltwin_api.services import label_prompts as prompts
from labeltwin_api.services import labels as svc
from labeltwin_api.services import layout_suggestions as layouts
from labeltwin_api.services import print_ready as printsvc
from labeltwin_api.storage import LocalArtifactStore

router = APIRouter(prefix="/api/v1", tags=["labels"])
DbSession = Annotated[Session, Depends(get_session)]
Data = Annotated[Dataset, Depends(workflow_dataset)]
Store = Annotated[LocalArtifactStore, Depends(get_store)]
Engineer = Annotated[m.User, Depends(require_roles(Role.ENGINEER))]
_guard = gov.guard


class DraftRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    variant_id: str
    change_id: str | None = None
    prompt_id: str | None = None  # FR-66: drafted from a plain-language request (ADR-036)
    layout_suggestion_id: str | None = None  # FR-67: with the chosen option (ADR-039)
    layout_option: int | None = None

    @model_validator(mode="after")
    def _layout_pair(self) -> "DraftRequest":
        if (self.layout_suggestion_id is None) != (self.layout_option is None):
            raise ValueError("layout_suggestion_id and layout_option go together")
        return self


def label_dataset(ds: Dataset, session: Session, variant_id: str, change_id: str | None) -> Dataset:
    """The variant's own product data; a change of another product is refused."""
    ds = variant_dataset(ds, session, variant_id)
    change = session.get(m.ChangeRequest, change_id) if change_id else None
    if change and change.product_id != ds.family.product_id:
        raise ApiError(
            422, "PRODUCT_MISMATCH", "Select a variant from the change request's product"
        )
    return ds


@router.post("/changes/{change_id}/draft-labels", status_code=201)
def draft_for_change(
    change_id: str, session: DbSession, ds: Data, store: Store, user: Engineer
) -> dict[str, Any]:
    """Render a draft for every variant the (committed) change affects."""
    variants = _guard(lambda: svc.impacted_variants(session, change_id))
    revisions = _guard(lambda: svc.draft(session, ds, store, variants, change_id, user.id))
    return {"change_id": change_id, "revisions": revisions}


@router.post("/labels/draft", status_code=201)
def draft_one(
    req: DraftRequest, session: DbSession, ds: Data, store: Store, user: Engineer
) -> dict[str, Any]:
    ds = label_dataset(ds, session, req.variant_id, req.change_id)
    if req.prompt_id is not None:
        prompt_id = req.prompt_id
        _guard(lambda: prompts.check_use(session, prompt_id, req.variant_id, req.change_id))
    chosen = None
    picked, no = req.layout_suggestion_id, req.layout_option
    if picked is not None and no is not None:
        chosen = _guard(
            lambda: layouts.check_use(session, picked, no, req.variant_id, req.change_id)
        )
    (rev,) = _guard(
        lambda: svc.draft(session, ds, store, [req.variant_id], req.change_id, user.id, chosen)
    )
    if picked is not None and no is not None:
        layouts.mark_used(session, user, picked, no, rev["revision_id"])
    if req.prompt_id is not None:
        prompts.mark_used(session, user, req.prompt_id, rev["revision_id"])
    return dict(rev)


@router.get("/labels")
def list_labels(
    session: DbSession,
    change_id: str | None = None,
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
) -> list[dict[str, Any]]:
    q = (
        select(m.LabelRevision)
        .where(m.LabelRevision.source == "RENDERED")
        .order_by(m.LabelRevision.created_at.desc())
        .limit(limit)
    )
    if change_id:
        q = q.where(m.LabelRevision.change_request_id == change_id)
    return [
        {
            "revision_id": r.id,
            "variant_id": r.variant_id,
            "status": r.status,
            "change_request_id": r.change_request_id,
            "font_size": r.font_size,
            "sandbox": r.sandbox,
            "created_at": r.created_at,
        }
        for r in session.scalars(q)
    ]


@router.get("/labels/{rev_id}")
def get_label(rev_id: str, session: DbSession) -> dict[str, Any]:
    result: dict[str, Any] = _guard(lambda: svc.detail(session, rev_id))
    return result


@router.get("/labels/{rev_id}/artwork")
def artwork(
    rev_id: str, session: DbSession, store: Store, format: Literal["pdf", "png"] = "pdf"
) -> Response:
    rev = _guard(lambda: svc.detail(session, rev_id))
    ref = rev["artifact_hash"] if format == "pdf" else rev["preview_hash"]
    if not ref:
        raise ApiError(422, "LABEL_ERROR", "this revision has no artwork (layout blocked)")
    data = _guard(lambda: store.get(ref, format))
    media = "application/pdf" if format == "pdf" else "image/png"
    return Response(content=data, media_type=media, headers={"X-Artifact-Hash": ref})


@router.get("/labels/{rev_id}/redline")
def redline(rev_id: str, session: DbSession, ds: Data, store: Store) -> dict[str, Any]:
    result = _guard(lambda: svc.redline(session, ds, store, rev_id, image=False))
    assert isinstance(result, dict)
    return result


@router.get("/labels/{rev_id}/redline.png")
def redline_png(rev_id: str, session: DbSession, ds: Data, store: Store) -> Response:
    data = _guard(lambda: svc.redline(session, ds, store, rev_id, image=True))
    return Response(content=data, media_type="image/png")


@router.get("/labels/{rev_id}/print-ready.pdf")
def print_ready(rev_id: str, session: DbSession, store: Store) -> Response:
    """FR-81: the released artwork, unchanged, with trim and bleed boxes, crop marks and a slug."""
    data = _guard(lambda: printsvc.print_ready(session, store, rev_id))
    rev = session.get(m.LabelRevision, rev_id)
    headers = {"X-Artifact-Hash": rev.artifact_hash} if rev and rev.artifact_hash else {}
    return Response(content=data, media_type="application/pdf", headers=headers)


@router.post("/labels/{rev_id}/verify")
def verify(
    rev_id: str, session: DbSession, ds: Data, store: Store, user: Engineer
) -> dict[str, Any]:
    result: dict[str, Any] = _guard(
        lambda: svc.verify_revision(session, ds, store, rev_id, user.id)
    )
    return result


@router.get("/labels/{rev_id}/findings")
def get_findings(rev_id: str, session: DbSession) -> dict[str, Any]:
    result: dict[str, Any] = _guard(lambda: svc.findings(session, rev_id))
    return result


@router.get("/labels/{rev_id}/gate")
def get_gate(rev_id: str, session: DbSession, ds: Data, store: Store) -> dict[str, Any]:
    """Preview the release gate (no state change, no ledger entry)."""
    result: dict[str, Any] = _guard(lambda: gov.gate_view(session, ds, store, rev_id))
    return result


@router.get("/labels/{rev_id}/trace/{element_key}")
def trace(rev_id: str, element_key: str, session: DbSession, ds: Data) -> dict[str, Any]:
    """Why am I here? element -> obligation -> rule -> source -> fact -> approval -> ECO."""
    result: dict[str, Any] = _guard(lambda: evsvc.trace_one(session, ds, rev_id, element_key))
    return result


@router.post("/labels/{rev_id}/release")
def release(
    rev_id: str,
    response: Response,
    session: DbSession,
    ds: Data,
    store: Store,
    user: Annotated[m.User, Depends(require_roles(Role.ENGINEER, Role.QA))],
    key: IdemKey,
) -> dict[str, Any]:
    """Release through the gate. Needs an Idempotency-Key (ADR-019)."""
    return run_once(
        session,
        response,
        user.id,
        key,
        f"label.release:{rev_id}",
        {},
        lambda: _guard(lambda: gov.release(session, ds, store, user, rev_id)),
    )


@router.get("/evidence/{rev_id}/download")
def evidence(rev_id: str, session: DbSession, ds: Data, store: Store, _: CurrentUser) -> Response:
    data, digest = _guard(lambda: evsvc.build(session, ds, store, rev_id))
    return Response(
        content=data,
        media_type="application/zip",
        headers={
            "Content-Disposition": f'attachment; filename="evidence-{rev_id}.zip"',
            "X-Artifact-Hash": digest,
        },
    )
