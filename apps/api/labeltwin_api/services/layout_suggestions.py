"""Label layout suggestions (FR-67, ADR-039; "Label Design using AI" in the case study).

suggest -> an engineer says what they want from the design of one label. Three sources propose a
           layout: the standard one, a fixed search (always, no AI) and a model (LIVE Gemini only
           if enabled and under the shared daily cap; otherwise a RECORDED real answer, a
           HAND-WRITTEN fixture labelled FIXTURE, or none). Every proposal is drawn and put through
           the same fixed checks. If they refuse everything the model proposed, it gets the reasons
           and tries again, at most 3 times (ADR-044). Every try is kept. Nothing is drafted.
use     -> the person picks an accepted layout and drafts the label through the normal endpoint.
           The draft must come out exactly as the preview they chose, and the layout is recorded
           with the revision, so verification, the gate and the evidence pack rebuild the same one.
"""

import secrets
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from labeltwin.ai.label_layout import DEFAULT_WISH, PROMPT_VERSION, LayoutFixtureProvider
from labeltwin.ai.layout_loop import MAX_ROUNDS, Try, run_loop
from labeltwin.ai.phrase_draft import prompt_hash
from labeltwin.ai.provider import AIProvider, NullProvider, ProviderResult
from labeltwin.authoring.layout_spec import LayoutSpec
from labeltwin.domain.hashing import sha256_hex
from labeltwin.rules.loader import Dataset
from labeltwin.verification.layout_check import (
    Checked,
    LayoutChecker,
    measurements,
    search,
)
from labeltwin_api.ai_gemini import GeminiUnavailable
from labeltwin_api.config import Settings
from labeltwin_api.db import models as m
from labeltwin_api.services import labels as lsvc
from labeltwin_api.services import ledger
from labeltwin_api.services.aodcl import ai_mode, choose_provider, live_calls_today
from labeltwin_api.services.phrase_drafts import PROVIDER_LABEL
from labeltwin_api.services.workflow import WorkflowError
from labeltwin_api.storage import LocalArtifactStore

NOTICE = (
    "A suggestion only says where the elements go. It cannot add, remove or change text, symbols "
    "or the barcode, and it cannot print smaller text than the standard layout. Fixed checks "
    "accept or refuse every suggestion. If they refuse all of the model's, it gets the reasons and "
    f"tries again, at most {MAX_ROUNDS} times in all. You choose one, and the draft then goes "
    "through the usual verification, signatures and release gate. FIXTURE suggestions are "
    "hand-written test inputs, not model output. When AI is on, only element names, "
    "text lengths, the label size, your wish and the model's own refused layouts are sent to the "
    "model provider."
)


def _name(session: Session, uid: str | None) -> str | None:
    user = session.get(m.User, uid) if uid else None
    return user.display_name if user else uid


def _hash(text: str) -> str:
    return "sha256:" + sha256_hex(text.encode("utf-8"))


def _round(t: Try) -> dict[str, Any]:
    return {
        "no": t.no,
        "provider_kind": t.result.kind,
        "model": t.result.model,
        "decision": t.answer.decision,  # the answer's form; each option has its own checks
        "detail": t.answer.detail,
        "ignored": list(t.answer.ignored),
        "accepted": len(t.accepted),
        "prompt_hash": prompt_hash(t.prompt),
        "raw_output": t.result.raw_text,
        "raw_sha256": _hash(t.result.raw_text),
    }


def view(session: Session, row: m.LayoutSuggestion) -> dict[str, Any]:
    return {
        "id": row.id,
        "variant_id": row.variant_id,
        "change_id": row.change_id,
        "wish": row.wish_text,
        "provider_kind": row.provider_kind,
        "provider_label": PROVIDER_LABEL[row.provider_kind],
        "provider": row.provider,
        "model": row.model,
        "prompt_version": row.prompt_version,
        "prompt_hash": row.prompt_hash,
        "ai_decision": row.decision,
        "rounds": [],  # suggestions from before the loop (ADR-044) have none
        "max_rounds": 1,
        **row.result_json,
        "created_by": _name(session, row.created_by),
        "created_at": row.created_at.isoformat(),
        "used_option": row.used_option,
        "used_revision_id": row.used_revision_id,
        "used_by": _name(session, row.used_by),
        "used_at": row.used_at.isoformat() if row.used_at else None,
    }


def listing(session: Session, settings: Settings) -> dict[str, Any]:
    rows = session.scalars(
        select(m.LayoutSuggestion)
        .order_by(m.LayoutSuggestion.created_at.desc(), m.LayoutSuggestion.id)
        .limit(50)
    ).all()
    return {
        "suggestions": [view(session, r) for r in rows],
        "ai": {
            "mode": ai_mode(session, settings),
            "live_calls_today": live_calls_today(session),
            "daily_cap": settings.ai_daily_call_cap if settings.ai_requests_enabled else 0,
            "prompt_version": PROMPT_VERSION,
        },
        "notice": NOTICE,
    }


def get(session: Session, suggestion_id: str) -> m.LayoutSuggestion:
    row = session.get(m.LayoutSuggestion, suggestion_id)
    if row is None:
        raise WorkflowError(404, "NOT_FOUND", f"layout suggestion {suggestion_id!r} not found")
    return row


def suggest(
    session: Session,
    settings: Settings,
    ds: Dataset,
    store: LocalArtifactStore,
    user: m.User,
    variant_id: str,
    change_id: str | None,
    wish: str,
    provider: AIProvider | None = None,
) -> dict[str, Any]:
    wish = wish.strip() or DEFAULT_WISH
    family, rules, on = lsvc._inputs(ds, session, change_id)
    lsvc.check_draftable(session, change_id)
    ctx = lsvc._context(session, variant_id)
    lsvc.check_layout_free(session, family, ctx, change_id)
    a = lsvc.author(ds, family, rules, ctx, on)
    if a.plan.issues:
        raise lsvc.LabelError(f"the label has no layout yet: {a.blocked_reason}")
    template = ds.templates[ctx.pack_level]
    checker = LayoutChecker(
        a.plan,
        template,
        a.compiled,
        a.facts,
        lsvc.PRODUCTION,
        tuple(s.key for s in ds.library.symbols),
    )
    standard = checker.standard()
    options: list[dict[str, Any]] = []

    def add(
        source: str, name: str, reason: str, checked: Checked, round_no: int | None = None
    ) -> None:
        r = checked.rendered
        if r is not None:
            store.put(r.png, "png")
        options.append(
            {
                "no": len(options),
                "source": source,  # STANDARD | SEARCH | the provider kind
                "round": round_no,  # the model's try, from 1
                "name": name,
                "reason": reason,
                "layout": checked.spec.model_dump(mode="json") if checked.spec else None,
                "accepted": checked.accepted,
                "problems": [p.as_dict() for p in checked.problems],
                "measured": measurements(r.layout, template) if r else None,
                "artifact_hash": r.artifact_hash if r else None,
                "preview_hash": r.preview_hash if r else None,
            }
        )

    add("STANDARD", "Standard layout", "What a normal draft uses.", standard)
    found = search(a.plan, template)
    if found is not None:
        add(
            "SEARCH",
            "Fixed search",
            "Keeps the usual element order and finds the column break, width and barcode place "
            "with the largest text. It does not read your wish and uses no AI.",
            checker.check(found, standard),
        )

    live_calls = 0

    def propose(task: str, prompt: str) -> ProviderResult:
        nonlocal live_calls
        # Chosen per try: the shared daily cap may be reached in the middle of the loop.
        chosen = provider or choose_provider(
            session, settings, LayoutFixtureProvider(), unsaved_calls=live_calls
        )
        try:
            result = chosen.propose(task, prompt)
        except GeminiUnavailable:
            result = NullProvider().propose(task, prompt)
        live_calls += result.kind == "LIVE"
        return result

    tries = run_loop(wish, checker, standard, propose)
    for t in tries:
        for o, checked in t.options:
            add(t.result.kind, o.name, o.reason, checked, t.no)
    # The row speaks for the last try a model answered; `rounds` keeps every one of them.
    last = next((t for t in reversed(tries) if t.result.kind != "NULL"), tries[-1])

    row = m.LayoutSuggestion(
        id=f"ls-{secrets.token_hex(6)}",
        variant_id=variant_id,
        change_id=change_id,
        wish_text=wish,
        provider_kind="LIVE" if live_calls else last.result.kind,
        provider=last.result.provider,
        model=last.result.model,
        prompt_version=PROMPT_VERSION,
        prompt_hash=prompt_hash(last.prompt),
        raw_output=last.result.raw_text,
        decision=last.answer.decision,
        result_json={
            "options": options,
            "ignored": list(last.answer.ignored),
            "ai_detail": last.answer.detail,
            "rounds": [_round(t) for t in tries],
            "max_rounds": MAX_ROUNDS,
            "live_calls": live_calls,
        },
        created_by=user.id,
        created_at=datetime.now(UTC),
    )
    session.add(row)
    ledger.append(
        session,
        f"layout-suggestion:{row.id}",
        user.id,
        "LAYOUT_SUGGESTED",
        {
            "variant_id": variant_id,
            "change_id": change_id,
            "wish_sha256": _hash(wish),
            "provider_kind": row.provider_kind,
            "model": row.model,
            "prompt_version": PROMPT_VERSION,
            "prompt_hash": row.prompt_hash,
            "raw_output_sha256": _hash(last.result.raw_text),
            "ai_decision": last.answer.decision,
            "rounds": [
                {k: r[k] for k in ("no", "provider_kind", "decision", "prompt_hash", "raw_sha256")}
                for r in row.result_json["rounds"]
            ],
            "options": [
                {
                    "no": o["no"],
                    "source": o["source"],
                    "round": o["round"],
                    "accepted": o["accepted"],
                    "artifact_hash": o["artifact_hash"],
                    "problems": [p["code"] for p in o["problems"]],
                }
                for o in options
            ],
        },
    )
    session.commit()
    return {**view(session, row), "notice": NOTICE}


def preview(session: Session, store: LocalArtifactStore, suggestion_id: str, no: int) -> bytes:
    for o in get(session, suggestion_id).result_json["options"]:
        if o["no"] == no and o["preview_hash"]:
            return store.get(o["preview_hash"], "png")
    raise WorkflowError(404, "NOT_FOUND", f"option {no} has no picture")


def check_use(
    session: Session, suggestion_id: str, no: int, variant_id: str, change_id: str | None
) -> lsvc.ChosenLayout:
    """Before drafting: an accepted option, for the same label and change, once only."""
    row = get(session, suggestion_id)
    if row.used_revision_id is not None:
        raise WorkflowError(
            409,
            "LAYOUT_ALREADY_USED",
            f"this suggestion was already drafted as {row.used_revision_id}; ask again",
            {"revision_id": row.used_revision_id},
        )
    if (variant_id, change_id) != (row.variant_id, row.change_id):
        raise WorkflowError(
            409,
            "LAYOUT_MISMATCH",
            f"this suggestion was made for {row.variant_id} with change {row.change_id or 'none'}",
        )
    option = next((o for o in row.result_json["options"] if o["no"] == no), None)
    if option is None:
        raise WorkflowError(404, "NOT_FOUND", f"{suggestion_id} has no option {no}")
    if not option["accepted"]:
        raise WorkflowError(
            409,
            "LAYOUT_REFUSED",
            "the fixed checks refused this layout",
            {"problems": option["problems"]},
        )
    spec = LayoutSpec.model_validate(option["layout"]) if option["layout"] else None
    return lsvc.ChosenLayout(spec, option["artifact_hash"])


def mark_used(
    session: Session, user: m.User, suggestion_id: str, no: int, revision_id: str
) -> None:
    row = get(session, suggestion_id)
    row.used_option, row.used_revision_id = no, revision_id
    row.used_by, row.used_at = user.id, datetime.now(UTC)
    option = next(o for o in row.result_json["options"] if o["no"] == no)
    ledger.append(
        session,
        f"layout-suggestion:{row.id}",
        user.id,
        "LAYOUT_CHOSEN",
        {
            "revision_id": revision_id,
            "variant_id": row.variant_id,
            "change_id": row.change_id,
            "option": no,
            "source": option["source"],
            "artifact_hash": option["artifact_hash"],
        },
    )
    session.commit()
