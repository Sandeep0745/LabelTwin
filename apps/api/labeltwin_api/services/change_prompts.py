"""A product change in plain words (FR-69, ADR-042).

read  -> an engineer or RA types a sentence. The fixed reading always runs; a model reading is added
         (LIVE only if enabled and under the shared daily cap, else a RECORDED real answer, else
         none). The result is a proposed facts change with each SKU's value today and after it.
         Nothing is simulated or changed. One ledger event CHANGE_PROMPT_READ.
use   -> the person checks the proposal through the normal simulation endpoint, passing the prompt
         id: the change must be exactly the proposed one, and the values shown as "today" must
         still hold. CHANGE_PROMPT_USED links it to the change request. It may be simulated again
         (for example after missing wording was approved). Only a person commits the change,
         through the normal commit endpoint.
"""

import secrets
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from labeltwin.ai.change_prompt import (
    PROMPT_VERSION,
    AIChange,
    FactCatalogue,
    build_prompt,
    check_answer,
    combine,
    product_facts,
    read_fixed,
    task_id,
)
from labeltwin.ai.label_prompt import Finding
from labeltwin.ai.phrase_draft import prompt_hash
from labeltwin.ai.provider import AIProvider, NullProvider
from labeltwin.compiler.changes import ChangeSpec, parse_change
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
    "This only proposes which product fact gets which new value. It changes nothing: you compare "
    "the old and new values, look at the affected labels and confirm. Label text comes from the "
    "rules and the approved phrase library; verification, signatures and the release gate are "
    "unchanged. Synthetic demo data only: when AI is on, the sentence is sent to the provider."
)


def _hash(text: str) -> str:
    return "sha256:" + sha256_hex(text.encode("utf-8"))


def _name(session: Session, uid: str | None) -> str | None:
    user = session.get(m.User, uid) if uid else None
    return user.display_name if user else uid


def catalogue(session: Session, ds: Dataset) -> FactCatalogue:
    """Every product's changeable facts with the values in effect today."""
    today = datetime.now(UTC).date()
    products = []
    for product_id in session.scalars(select(m.Product.id).order_by(m.Product.id)):
        pds = product_dataset(ds, product_id)
        family = starting_state(session, pds, product_id, today).point.family
        products.append(product_facts(family, pds.baseline.revision))
    return FactCatalogue(tuple(products))


def view(session: Session, row: m.ChangePrompt) -> dict[str, Any]:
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
        "change_id": row.change_id,
        "used_by": _name(session, row.used_by),
        "used_at": row.used_at.isoformat() if row.used_at else None,
    }


def listing(session: Session, settings: Settings) -> dict[str, Any]:
    rows = session.scalars(
        select(m.ChangePrompt)
        .order_by(m.ChangePrompt.created_at.desc(), m.ChangePrompt.id)
        .limit(50)
    ).all()
    return {
        "prompts": [view(session, r) for r in rows],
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
    chosen = provider or choose_provider(session, settings, NullProvider())
    try:
        result = chosen.propose(task_id(text), prompt)
    except GeminiUnavailable:
        result = NullProvider().propose(task_id(text), prompt)
    if result.kind == "NULL":
        detail = "AI is off or unavailable, and there is no recorded answer for this sentence"
        answer = AIChange("ABSTAINED", None, findings=(Finding("NO_PROPOSAL", "info", detail),))
    else:
        answer = check_answer(result.raw_text, text, cat)
    proposal = combine(cat, read_fixed(text, cat), answer)
    row = m.ChangePrompt(
        id=f"cp-{secrets.token_hex(6)}",
        request_text=text,
        request_sha256=_hash(text),
        provider_kind=result.kind,
        provider=result.provider,
        model=result.model,
        prompt_version=PROMPT_VERSION,
        prompt_hash=prompt_hash(prompt),
        raw_output=result.raw_text,
        decision=proposal.decision,
        product_id=proposal.product_id,
        result_json=proposal.as_dict(),
        created_by=user.id,
        created_at=datetime.now(UTC),
    )
    session.add(row)
    ledger.append(
        session,
        f"change-prompt:{row.id}",
        user.id,
        "CHANGE_PROMPT_READ",
        {
            "request_sha256": row.request_sha256,
            "provider_kind": row.provider_kind,
            "model": row.model,
            "prompt_version": PROMPT_VERSION,
            "prompt_hash": row.prompt_hash,
            "raw_output_sha256": _hash(result.raw_text),
            "ai_decision": answer.decision,
            "decision": row.decision,
            "product_id": row.product_id,
            "change": proposal.change,
            "finding_codes": [f.code for f in proposal.findings],
        },
    )
    session.commit()
    return {**view(session, row), "notice": NOTICE}


def check_use(
    session: Session, ds: Dataset, prompt_id: str, product_id: str, change: ChangeSpec
) -> None:
    """Before simulating from a prompt: exactly the proposed change, and its "today" still holds."""
    row = session.get(m.ChangePrompt, prompt_id)
    if row is None:
        raise WorkflowError(404, "NOT_FOUND", f"change prompt {prompt_id!r} not found")
    proposed = row.result_json.get("change")
    same = (
        proposed is not None
        and row.product_id == product_id
        and parse_change(proposed).model_dump(mode="json") == change.model_dump(mode="json")
    )
    if not same:
        raise WorkflowError(
            409,
            "PROMPT_MISMATCH",
            "this is not the change that was proposed for the sentence",
            {"product_id": row.product_id, "change": proposed},
        )
    product = catalogue(session, ds).get(product_id)
    for r in row.result_json["rows"]:
        for sku, before in r["before"].items():
            now = product.current.get(sku, {}).get(r["fact"]) if product else None
            if now != before:
                raise WorkflowError(
                    409,
                    "PROMPT_OUTDATED",
                    f"{r['fact']} of {sku} is now {now!r}, not {before!r}: read the sentence again",
                )


def mark_used(session: Session, user: m.User, prompt_id: str, change_id: str) -> None:
    row = session.get(m.ChangePrompt, prompt_id)
    assert row is not None  # check_use ran first
    row.change_id, row.used_by, row.used_at = change_id, user.id, datetime.now(UTC)
    ledger.append(
        session,
        f"change-prompt:{row.id}",
        user.id,
        "CHANGE_PROMPT_USED",
        {"change_id": change_id, "decision": row.decision},
    )
    session.commit()
