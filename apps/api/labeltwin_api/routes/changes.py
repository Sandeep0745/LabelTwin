"""Change simulation endpoints (PROJECT.md §6.1; FR-23…FR-25).

Simulation is read-only with respect to approved state: it records only the change request, its
computed impact and a ledger event. Committing confirms the impact and opens an ECO record.
"""

from datetime import datetime
from typing import Annotated, Any, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, Response
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.orm import Session

from labeltwin.compiler.changes import ChangeError, ChangeSpec
from labeltwin.domain.enums import Role
from labeltwin.rules.loader import Dataset
from labeltwin_api.auth import require_roles
from labeltwin_api.db import get_session
from labeltwin_api.db import models as m
from labeltwin_api.deps import get_store, product_dataset, workflow_dataset
from labeltwin_api.idempotency import IdemKey, run_once
from labeltwin_api.routes.errors import ApiError, not_found
from labeltwin_api.services import change_prompts, design_review, ledger, sibling_impact
from labeltwin_api.services import governance as gov
from labeltwin_api.services.change_forecast import CandidateRequest, candidate
from labeltwin_api.services.changes import (
    DatasetOutOfSync,
    check_in_sync,
    parse_effective,
    simulate_and_record,
)
from labeltwin_api.storage import ArtifactNotFound, LocalArtifactStore

router = APIRouter(prefix="/api/v1/changes", tags=["changes"])
DbSession = Annotated[Session, Depends(get_session)]
Data = Annotated[Dataset, Depends(workflow_dataset)]
Author = Annotated[m.User, Depends(require_roles(Role.ENGINEER, Role.RA))]
Store = Annotated[LocalArtifactStore, Depends(get_store)]


@router.get("/sku-proposals/{proposal_id}/designs")
def design_options(
    proposal_id: UUID,
    sibling: str,
    session: DbSession,
    ds: Data,
    store: Store,
    risk_family_hash: str | None = None,
) -> dict[str, Any]:
    return gov.guard(
        lambda: design_review.studio(session, ds, store, proposal_id, sibling, risk_family_hash)
    )


@router.post("/sku-proposals/{proposal_id}/designs/forecast")
def forecast_candidate(
    proposal_id: UUID,
    sibling: str,
    request: CandidateRequest,
    session: DbSession,
    ds: Data,
    store: Store,
    user: Author,
) -> dict[str, Any]:
    report = gov.guard(lambda: design_review.comparison(session, ds, store, proposal_id, sibling))
    proposal = sibling_impact.saved(session, str(proposal_id))
    if proposal is None:
        raise not_found("SKU proposal", str(proposal_id))
    try:
        result = candidate(report, proposal, store, request)
        ref = "change-forecast/" + result["risk_family_hash"]
        if not ledger.events_for(session, [ref]):
            ledger.append(
                session,
                ref,
                user.id,
                "CHANGE_FORECAST_MODEL",
                dict(proposal_id=str(proposal_id), model=request.model, lighting=request.lighting),
            )
            session.commit()
        return result
    except (KeyError, ValueError, TypeError, IndexError) as exc:
        raise ApiError(422, "FORECAST_UNAVAILABLE", str(exc)) from exc


@router.post("/sku-proposals/{proposal_id}/designs/select")
def choose_design(
    proposal_id: UUID,
    choice: design_review.Selection,
    session: DbSession,
    ds: Data,
    store: Store,
    user: Annotated[m.User, Depends(require_roles(Role.ENGINEER))],
) -> dict[str, Any]:
    return gov.guard(
        lambda: design_review.select_design(session, ds, store, proposal_id, choice, user)
    )


@router.get("/sku-proposals/{proposal_id}/designs/pdf/{digest}")
def design_pdf(
    proposal_id: UUID, digest: str, sibling: str, session: DbSession, ds: Data, store: Store
) -> Response:
    cr = session.get(m.ChangeRequest, f"chg-{proposal_id.hex}")
    report = (
        cr.report_json["comparison"]
        if cr
        else gov.guard(lambda: design_review.comparison(session, ds, store, proposal_id, sibling))
    )
    ref = f"sha256:{digest}"
    if not any(p["pdf_hash"] == ref for p in report["proofs"].values()):
        raise not_found("design proof", digest)
    return Response(gov.guard(lambda: store.get(ref, "pdf")), media_type="application/pdf")


@router.post("/sku-proposals", status_code=201)
def propose_sku(
    req: sibling_impact.PouchProposal, session: DbSession, ds: Data, store: Store, user: Author
) -> dict[str, Any]:
    if ds.family.product_id != "CVC-7020" or check_in_sync(session, ds):
        raise ApiError(409, "DATASET_OUT_OF_SYNC", "The seeded CVC-7020 dataset is required")
    try:
        return sibling_impact.compare(session, ds, store, req, user.id)
    except (ValueError, ArtifactNotFound) as exc:
        raise ApiError(409, "PROOF_UNAVAILABLE", str(exc)) from exc


@router.get("/sku-proposals/{proposal_id}")
def sku_proposal(proposal_id: UUID, session: DbSession) -> dict[str, Any]:
    result = sibling_impact.saved(session, str(proposal_id))
    if result is None:
        raise not_found("SKU proposal", str(proposal_id))
    return result


@router.get("/sku-proposals/{proposal_id}/proofs/{sku}/{kind}")
def proposal_proof(
    proposal_id: UUID, sku: str, kind: Literal["png", "pdf"], session: DbSession, store: Store
) -> Response:
    result = sku_proposal(proposal_id, session)
    proofs = [result["candidate"], *(s["proof"] for s in result["siblings"])]
    for proof in proofs:
        if proof["sku"] == sku:
            try:
                data = store.get(proof[f"{kind}_hash"], kind)
            except ArtifactNotFound as exc:
                raise ApiError(409, "PROOF_UNAVAILABLE", str(exc)) from exc
            return Response(data, media_type="application/pdf" if kind == "pdf" else "image/png")
    raise not_found("proposal proof", sku)


class SimulateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    product_id: str = "CVC-7020"
    baseline_revision: str = Field("C", pattern=r"^[A-Z]$")
    effective_at: datetime | None = None
    change: ChangeSpec
    dry_run: bool = True
    prompt_id: str | None = None  # FR-69: proposed from a plain sentence (ADR-042)


@router.post("/simulate", status_code=201)
def simulate(req: SimulateRequest, session: DbSession, ds: Data, user: Author) -> dict[str, Any]:
    all_products, ds = ds, product_dataset(ds, req.product_id)
    if session.get(m.Product, req.product_id) is None or ds.family.product_id != req.product_id:
        raise not_found("product", req.product_id)
    if req.baseline_revision != ds.baseline.revision:
        raise ApiError(
            422,
            "UNSUPPORTED_BASELINE",
            f"only baseline revision {ds.baseline.revision} is available",
        )
    if req.prompt_id is not None:
        prompt_id = req.prompt_id
        gov.guard(
            lambda: change_prompts.check_use(
                session, all_products, prompt_id, req.product_id, req.change
            )
        )
    try:
        result = simulate_and_record(
            session,
            ds,
            req.product_id,
            req.change,
            parse_effective(req.effective_at),
            req.dry_run,
            author_id=user.id,
        )
    except ChangeError as exc:
        session.rollback()
        raise ApiError(422, "CHANGE_INVALID", str(exc)) from exc
    except DatasetOutOfSync as exc:
        raise ApiError(409, "DATASET_OUT_OF_SYNC", str(exc)) from exc
    if req.prompt_id is not None:
        change_prompts.mark_used(session, user, req.prompt_id, result.change_id)
    return result.response


@router.get("/{change_id}/impact")
def get_impact(change_id: str, session: DbSession) -> dict[str, Any]:
    cr = session.get(m.ChangeRequest, change_id)
    if cr is None:
        raise not_found("change", change_id)
    body: dict[str, Any] = dict(cr.report_json)
    body["status"] = cr.status
    return body


@router.post("/{change_id}/commit")
def commit(
    change_id: str, response: Response, session: DbSession, ds: Data, user: Author, key: IdemKey
) -> dict[str, Any]:
    """Confirm the computed impact (SIMULATED -> IMPACT_CONFIRMED) and open an ECO record.
    Needs an Idempotency-Key (ADR-019)."""
    return run_once(
        session,
        response,
        user.id,
        key,
        f"change.commit:{change_id}",
        {},
        lambda: gov.guard(lambda: gov.commit_change(session, ds, user, change_id)),
    )
