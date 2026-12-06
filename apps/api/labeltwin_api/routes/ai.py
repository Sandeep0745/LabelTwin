"""AODCL endpoints (PROJECT.md §6.1, P1). RESEARCH DEMO ONLY.

POST /ai/candidates runs retrieval, proposal, evidence gate, DSL check and the counterexample
lab in one call (the spec's separate /challenge step is part of it). Review is RA-only and never
activates anything (FR-61, I-4).
"""

from typing import Annotated, Any, Literal

from fastapi import APIRouter, Depends
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from labeltwin.ai.corpus import Document, Task
from labeltwin.domain.enums import Role
from labeltwin.rules.loader import Dataset
from labeltwin_api.auth import require_roles
from labeltwin_api.config import Settings, get_settings
from labeltwin_api.db import get_session
from labeltwin_api.db import models as m
from labeltwin_api.deps import get_ai_corpus, get_ai_tasks, library_dataset
from labeltwin_api.routes.errors import not_found
from labeltwin_api.services import aodcl
from labeltwin_api.services.governance import guard

router = APIRouter(prefix="/api/v1/ai", tags=["ai (research demo)"])
DbSession = Annotated[Session, Depends(get_session)]
Data = Annotated[Dataset, Depends(library_dataset)]
Corpus = Annotated[dict[str, Document], Depends(get_ai_corpus)]
Tasks = Annotated[dict[str, Task], Depends(get_ai_tasks)]
Cfg = Annotated[Settings, Depends(get_settings)]


@router.get("/status")
def status(cfg: Cfg) -> dict[str, Any]:
    live = cfg.ai_requests_enabled and bool(cfg.gemini_api_key) and cfg.ai_daily_call_cap > 0
    return {
        "ai_requests_enabled": cfg.ai_requests_enabled,
        "live_provider_configured": live,
        "mode": "LIVE" if live else "OFFLINE (hand-written fixtures / null)",
        "label": "RESEARCH DEMO ONLY",
    }


@router.get("/source-snapshots")
def sources(docs: Corpus) -> list[dict[str, Any]]:
    return [
        {
            "document_id": d.id,
            "title": d.title,
            "jurisdiction": d.jurisdiction,
            "sha256": d.sha256,
            "url": d.url,
            "rights": d.rights,
            "provenance": d.provenance,
            "eligible_as_evidence": d.eligible_as_evidence,
            "chars": len(d.text),
        }
        for d in docs.values()
    ]


@router.get("/tasks")
def tasks(t: Tasks) -> list[dict[str, Any]]:
    return [
        {"task_id": x.id, "kind": x.kind, "title": x.title, "change_summary": x.change_summary}
        for x in t.values()
    ]


class RunRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    task_id: str = Field(max_length=80)


@router.post("/candidates", status_code=201)
def run(
    req: RunRequest,
    session: DbSession,
    ds: Data,
    docs: Corpus,
    t: Tasks,
    cfg: Cfg,
    user: Annotated[m.User, Depends(require_roles(Role.ENGINEER, Role.RA))],
) -> dict[str, Any]:
    result: dict[str, Any] = guard(lambda: aodcl.run(session, ds, docs, t, cfg, user, req.task_id))
    return result


@router.get("/candidates")
def list_candidates(session: DbSession) -> list[dict[str, Any]]:
    rows = session.scalars(
        select(m.AICandidate).order_by(m.AICandidate.created_at.desc()).limit(50)
    )
    return [
        {
            "candidate_row_id": r.id,
            "task_id": r.task_id,
            "provider_kind": r.provider_kind,
            "decision": r.decision,
            "stage": r.stage,
            "review_decision": r.review_decision,
        }
        for r in rows
    ]


@router.get("/candidates/{row_id}/evidence")
def evidence(row_id: str, session: DbSession) -> dict[str, Any]:
    row = session.get(m.AICandidate, row_id)
    if row is None:
        raise not_found("candidate", row_id)
    return aodcl.view(row)


class ReviewRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    decision: Literal["ACCEPT_FOR_DEMO", "EDIT", "REJECT", "DEFER"]
    note: str = Field(min_length=3, max_length=1000)


@router.post("/candidates/{row_id}/review")
def review(
    row_id: str,
    req: ReviewRequest,
    session: DbSession,
    docs: Corpus,
    user: Annotated[m.User, Depends(require_roles(Role.RA))],
) -> dict[str, Any]:
    result: dict[str, Any] = guard(
        lambda: aodcl.review(session, docs, user, row_id, req.decision, req.note)
    )
    return result
