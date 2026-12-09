"""Prompt to label (FR-66, ADR-036; case study approach #7).

read  -> an engineer types a plain-language request. The fixed reading always runs; a model reading
         is added (LIVE Gemini only if enabled and under the daily cap shared by every AI feature;
         otherwise a HAND-WRITTEN fixture labelled FIXTURE, else none). The comparison names the
         label(s) the request can mean. Nothing is drafted. One ledger event LABEL_PROMPT_READ.
use   -> the person drafts one of those labels through the normal draft endpoint, passing the
         prompt id: the draft is checked against the prompt (same label, same change, once only),
         then recorded with LABEL_PROMPT_USED. Rules, slot plan, verification and the release gate
         are exactly the ones every other draft goes through.
"""

import secrets
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from labeltwin.ai.label_prompt import (
    PROMPT_VERSION,
    AIReading,
    CatalogEntry,
    Catalogue,
    ChangeEntry,
    Finding,
    PromptFixtureProvider,
    build_prompt,
    check_answer,
    combine,
    read_fixed,
    task_id,
)
from labeltwin.ai.phrase_draft import prompt_hash
from labeltwin.ai.provider import AIProvider, NullProvider
from labeltwin.ai.sku_words import SkuDescription, describe
from labeltwin.domain.hashing import sha256_hex
from labeltwin.rules.loader import Dataset
from labeltwin_api.ai_gemini import GeminiUnavailable
from labeltwin_api.config import Settings
from labeltwin_api.db import models as m
from labeltwin_api.deps import product_dataset
from labeltwin_api.services import ledger
from labeltwin_api.services.aodcl import ai_mode, choose_provider, live_calls_today
from labeltwin_api.services.base_state import starting_state
from labeltwin_api.services.phrase_drafts import PROVIDER_LABEL
from labeltwin_api.services.workflow import WorkflowError

NOTICE = (
    "This only fills in the form: which SKU, pack level, market, language and change to draft. It "
    "never writes label text; the rules and the approved phrase library decide every word, and a "
    "request for text, claims, layout, approval or release is ignored and listed. You choose the "
    "label and press Draft; verification, signatures and the release gate are unchanged. FIXTURE "
    "answers are hand-written test inputs, not model output. Synthetic demo data only: when AI is "
    "on, the request text is sent to the model provider."
)


def _hash(text: str) -> str:
    return "sha256:" + sha256_hex(text.encode("utf-8"))


def _name(session: Session, uid: str | None) -> str | None:
    user = session.get(m.User, uid) if uid else None
    return user.display_name if user else uid


def catalogue(session: Session, ds: Dataset) -> Catalogue:
    """Every label variant in the database (both families), every change request, and each SKU's
    description from the facts in effect today (so a committed length change is described)."""
    rows = session.execute(
        select(m.LabelVariant, m.PackLevelConfig, m.Sku)
        .join(m.PackLevelConfig, m.PackLevelConfig.id == m.LabelVariant.pack_level_id)
        .join(m.Sku, m.Sku.id == m.LabelVariant.sku_id)
        .order_by(m.LabelVariant.id)
    ).all()
    changes = session.scalars(select(m.ChangeRequest).order_by(m.ChangeRequest.id)).all()
    today = datetime.now(UTC).date()
    descriptions: list[SkuDescription] = []
    for product_id in sorted({s.product_id for _, _, s in rows}):
        pds = product_dataset(ds, product_id)
        family = starting_state(session, pds, product_id, today).point.family
        descriptions += describe(family, pds.baseline.revision)
    return Catalogue(
        entries=tuple(
            CatalogEntry(
                v.id, s.product_id, v.sku_id, p.level_name.value, v.jurisdiction.value, v.language
            )
            for v, p, s in rows
        ),
        changes=tuple(ChangeEntry(c.id, c.product_id, c.status) for c in changes),
        descriptions=tuple(descriptions),
    )


def view(session: Session, row: m.LabelPrompt) -> dict[str, Any]:
    return {
        "id": row.id,
        "text": row.request_text,
        "provider_kind": row.provider_kind,
        "provider_label": PROVIDER_LABEL[row.provider_kind],
        "provider": row.provider,
        "model": row.model,
        "prompt_version": row.prompt_version,
        "prompt_hash": row.prompt_hash,
        **row.result_json,
        "created_by": _name(session, row.created_by),
        "created_at": row.created_at.isoformat(),
        "used_revision_id": row.used_revision_id,
        "used_by": _name(session, row.used_by),
        "used_at": row.used_at.isoformat() if row.used_at else None,
    }


def listing(session: Session, ds: Dataset, settings: Settings) -> dict[str, Any]:
    rows = session.scalars(
        select(m.LabelPrompt).order_by(m.LabelPrompt.created_at.desc(), m.LabelPrompt.id).limit(50)
    ).all()
    return {
        "prompts": [view(session, r) for r in rows],
        "catalogue": catalogue(session, ds).as_dict(),
        "ai": {
            "mode": ai_mode(session, settings),
            "live_calls_today": live_calls_today(session),
            "daily_cap": settings.ai_daily_call_cap if settings.ai_requests_enabled else 0,
            "prompt_version": PROMPT_VERSION,
        },
        "notice": NOTICE,
    }


def read(
    session: Session,
    ds: Dataset,
    settings: Settings,
    user: m.User,
    text: str,
    provider: AIProvider | None = None,
) -> dict[str, Any]:
    text = text.strip()
    cat = catalogue(session, ds)
    prompt = build_prompt(text, cat)
    chosen = provider or choose_provider(session, settings, PromptFixtureProvider())
    try:
        result = chosen.propose(task_id(text), prompt)
    except GeminiUnavailable:
        result = NullProvider().propose(task_id(text), prompt)
    if result.kind == "NULL":
        answer = AIReading(
            "ABSTAINED",
            None,
            (),
            "",
            (
                Finding(
                    "NO_PROPOSAL",
                    "info",
                    "AI requests are off or the model was unavailable, and there is no "
                    "recorded answer or hand-written fixture for this request",
                ),
            ),
        )
    else:
        answer = check_answer(result.raw_text, cat)
    resolution = combine(text, cat, read_fixed(text, cat), answer)
    row = m.LabelPrompt(
        id=f"lp-{secrets.token_hex(6)}",
        request_text=text,
        request_sha256=_hash(text),
        provider_kind=result.kind,
        provider=result.provider,
        model=result.model,
        prompt_version=PROMPT_VERSION,
        prompt_hash=prompt_hash(prompt),
        raw_output=result.raw_text,
        decision=resolution.decision,
        variant_id=resolution.variant_id,
        change_id=resolution.change_id,
        result_json=resolution.as_dict(),
        created_by=user.id,
        created_at=datetime.now(UTC),
    )
    session.add(row)
    ledger.append(
        session,
        f"label-prompt:{row.id}",
        user.id,
        "LABEL_PROMPT_READ",
        {
            "request_sha256": row.request_sha256,
            "provider_kind": row.provider_kind,
            "model": row.model,
            "prompt_version": PROMPT_VERSION,
            "prompt_hash": row.prompt_hash,
            "raw_output_sha256": _hash(result.raw_text),
            "ai_decision": answer.decision,
            "decision": row.decision,
            "variant_id": row.variant_id,
            "candidates": list(resolution.candidates),
            "change_id": row.change_id,
            "finding_codes": [f.code for f in resolution.findings],
        },
    )
    session.commit()
    return {**view(session, row), "notice": NOTICE}


def check_use(session: Session, prompt_id: str, variant_id: str, change_id: str | None) -> None:
    """Before drafting from a prompt: the label must be one the prompt named, with its change."""
    row = session.get(m.LabelPrompt, prompt_id)
    if row is None:
        raise WorkflowError(404, "NOT_FOUND", f"label prompt {prompt_id!r} not found")
    if row.used_revision_id is not None:
        raise WorkflowError(
            409,
            "PROMPT_ALREADY_USED",
            f"this request was already drafted as {row.used_revision_id}",
            {"revision_id": row.used_revision_id},
        )
    candidates = row.result_json.get("candidates", [])
    if variant_id not in candidates or change_id != row.change_id:
        raise WorkflowError(
            409,
            "PROMPT_MISMATCH",
            "the form differs from what the request named: choose one of its labels "
            f"({', '.join(candidates) or 'none'}) with change {row.change_id or 'none'}",
            {"candidates": candidates, "change_id": row.change_id},
        )


def mark_used(session: Session, user: m.User, prompt_id: str, revision_id: str) -> None:
    row = session.get(m.LabelPrompt, prompt_id)
    assert row is not None  # check_use ran first
    row.used_revision_id, row.used_by, row.used_at = revision_id, user.id, datetime.now(UTC)
    revision = session.get(m.LabelRevision, revision_id)
    ledger.append(
        session,
        f"label-prompt:{row.id}",
        user.id,
        "LABEL_PROMPT_USED",
        {
            "revision_id": revision_id,
            "variant_id": revision.variant_id if revision else None,
            "change_id": row.change_id,
            "decision": row.decision,
        },
    )
    session.commit()
