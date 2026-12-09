"""Wording assistant for the phrase library (FR-64, ADR-034; case study approach #1).

request  -> a model (LIVE Gemini only if enabled and under the shared daily cap; otherwise a
            HAND-WRITTEN fixture labelled FIXTURE, else nothing) drafts one phrase in one language,
            grounded on the saved clauses its rules cite. Fixed checks decide NEEDS_REVIEW /
            REJECTED / ABSTAINED; the FR-47 consistency check is attached as advice. If they find a
            problem, or a translation read back into English says something else, the model gets
            the reasons and tries again, at most 3 times (ADR-047). Every try is kept.
adopt    -> an engineer or RA puts a NEEDS_REVIEW text (or their edit, re-checked) into the
            library as DRAFT_PENDING_REVIEW. Every label using it now fails verification and the
            release gate (UNAPPROVED_PHRASE), and authored labels go STALE_PHRASES.
approve  -> an RA who did not adopt it approves the exact adopted text (bound by its hash): the
            overlay becomes APPROVED_FOR_DEMO with the RA's name, reviewer_kind human.
withdraw -> an RA takes an adopted or approved text back: the file's text applies again.
dismiss  -> a candidate that was never adopted is closed.

The library file is never written. Every step is one ledger event in the same transaction.
"""

import json
import secrets
from dataclasses import replace
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from labeltwin.ai.corpus import CORPUS_DIR
from labeltwin.ai.phrase_draft import (
    MAX_EXCERPT_CHARS,
    PROMPT_VERSION,
    DraftRequest,
    Excerpt,
    check_text,
    prompt_hash,
)
from labeltwin.ai.phrase_loop import MAX_ROUNDS, Try, best, run_loop
from labeltwin.ai.provider import AIProvider, FixtureProvider, NullProvider, ProviderResult
from labeltwin.authoring.phrase_overlay import OverlayEntry, apply_overlay
from labeltwin.authoring.slots import METHOD_MAP
from labeltwin.domain.catalog import PhraseText
from labeltwin.domain.hashing import sha256_hex
from labeltwin.rules.loader import Dataset
from labeltwin.verification.translation import check_candidate, load_glossary
from labeltwin_api.ai_gemini import GeminiUnavailable
from labeltwin_api.config import Settings
from labeltwin_api.db import models as m
from labeltwin_api.services import ledger
from labeltwin_api.services.aodcl import ai_mode, choose_provider, live_calls_today
from labeltwin_api.services.workflow import WorkflowError

FIXTURES = CORPUS_DIR / "phrase_fixtures"
ACTIVE = ("ADOPTED", "APPROVED")
NOTICE = (
    "AI drafts wording only; it never approves or releases anything. An adopted text enters the "
    "phrase library as a DRAFT, which blocks every label that uses it until an RA who did not "
    "adopt it approves the exact text. Not a qualified translation: German and French wording "
    "still needs a linguist. FIXTURE answers are hand-written test inputs, not model output."
)
PROVIDER_LABEL = {
    "FIXTURE": "HAND-WRITTEN FIXTURE (not a model output)",
    "NULL": "No proposal (AI off or unavailable)",
    "LIVE": "LIVE model output",
    "RECORDED": "RECORDED live model output (replayed)",
}


def _now() -> datetime:
    return datetime.now(UTC)


def _text_hash(text: str) -> str:
    return "sha256:" + sha256_hex(text.encode("utf-8"))


def _name(session: Session, uid: str | None) -> str | None:
    user = session.get(m.User, uid) if uid else None
    return user.display_name if user else uid


def _active_rows(session: Session) -> list[m.PhraseDraft]:
    return list(
        session.scalars(
            select(m.PhraseDraft)
            .where(m.PhraseDraft.status.in_(ACTIVE))
            .order_by(m.PhraseDraft.adopted_at, m.PhraseDraft.id)
        )
    )


def _overlay_text(session: Session, row: m.PhraseDraft) -> PhraseText:
    origin = f"AI-assisted draft {row.id} ({row.provider_kind}"
    origin += f", {row.model})" if row.model else ")"
    adopted = f"adopted by {_name(session, row.adopted_by)} on {row.adopted_at:%Y-%m-%d}"
    assert row.adopted_text is not None
    if row.status == "APPROVED":
        assert row.approved_at is not None
        return PhraseText(
            text=row.adopted_text,
            status="APPROVED_FOR_DEMO",
            reviewed_by=_name(session, row.approved_by),
            reviewed_at=row.approved_at.date(),
            reviewer_kind="human",
            notes=f"{origin}; {adopted}; approved in LabelTwin by an RA. "
            "Not a qualified translation.",
        )
    return PhraseText(
        text=row.adopted_text,
        status="DRAFT_PENDING_REVIEW",
        notes=f"{origin}; {adopted}; awaiting RA approval.",
    )


def with_overlay(session: Session, ds: Dataset) -> Dataset:
    """The dataset as the app uses it: the library file plus adopted / approved wording."""
    rows = _active_rows(session)
    if not rows:
        return ds
    entries = [OverlayEntry(r.phrase_key, r.language, _overlay_text(session, r)) for r in rows]
    return replace(ds, library=apply_overlay(ds.library, entries))


# ---- grounding ----


def grounding(ds: Dataset, phrase_key: str) -> list[Excerpt]:
    """The saved official excerpts cited by every rule that requires this phrase (directly, or
    through a fact-valued symbol obligation such as the sterilisation method)."""
    mapped = {
        element
        for element, methods in METHOD_MAP.items()
        if any(phrase == phrase_key for phrase, _ in methods.values())
    }
    refs: list[str] = []
    for rule in sorted(ds.rules, key=lambda r: r.key):
        uses = any(
            ob.required_phrase == phrase_key or ob.element_key in mapped for ob in rule.obligations
        )
        ref = rule.source.evidence_ref
        if uses and ref and ref not in refs:
            refs.append(ref)
    out = []
    for ref in refs:
        path, _, anchor = ref.partition("#")
        file = ds.root.parent / path
        try:
            excerpts = json.loads(file.read_text(encoding="utf-8"))["excerpts"]
        except (OSError, ValueError, KeyError):
            continue
        for clause in (a.strip() for a in anchor.split(",")):
            if clause in excerpts:
                out.append(Excerpt(f"{path}#{clause}", str(excerpts[clause])[:MAX_EXCERPT_CHARS]))
    return out


def _glossary_lines(language: str) -> tuple[str, ...]:
    lines = []
    for t in load_glossary().terms:
        forms = t.forms.get(language)
        if not forms:
            continue
        line = f"{', '.join(t.en)} -> {', '.join(forms)}"
        if avoid := t.avoid.get(language):
            line += f" (avoid: {', '.join(avoid)})"
        lines.append(line)
    return tuple(lines)


def _sister_text(ds: Dataset, phrase_key: str, language: str) -> str:
    """The approved wording for another value of the same fact (e.g. ethylene oxide), if any."""
    for methods in METHOD_MAP.values():
        keys = [phrase for phrase, _ in methods.values()]
        for key in keys if phrase_key in keys else []:
            sister = ds.library.phrase(key)
            text = sister.translations.get(language) if sister else None
            if key != phrase_key and text and text.status == "APPROVED_FOR_DEMO":
                return text.text
    return ""


def draft_request(ds: Dataset, phrase_key: str, language: str, note: str) -> DraftRequest:
    phrase = ds.library.phrase(phrase_key)
    if phrase is None:
        raise WorkflowError(404, "NOT_FOUND", f"phrase {phrase_key!r} not found")
    english = phrase.translations.get("en")
    if language != "en" and (english is None or english.status != "APPROVED_FOR_DEMO"):
        raise WorkflowError(
            409,
            "NO_ENGLISH_TEXT",
            f"{phrase_key} has no approved English text: draft it and have an RA approve it first",
        )
    current = phrase.translations.get(language)
    return DraftRequest(
        phrase_key=phrase_key,
        purpose=phrase.purpose,
        language=language,
        english_text=english.text if english else "",
        current_text=current.text if current else None,
        current_status=current.status if current else None,
        excerpts=tuple(grounding(ds, phrase_key)),
        glossary=_glossary_lines(language),
        note=note,
        example=_sister_text(ds, phrase_key, language) if current is None else "",
    )


def _translation_check(ds: Dataset, phrase_key: str, language: str, text: str | None) -> Any:
    if language == "en" or not text:
        return None
    try:
        return check_candidate(ds.library, load_glossary(), phrase_key, language, text).as_dict()
    except (KeyError, ValueError):
        return None


# ---- views ----


def view(session: Session, row: m.PhraseDraft) -> dict[str, Any]:
    c = row.check_json
    return {
        "id": row.id,
        "phrase_key": row.phrase_key,
        "language": row.language,
        "status": row.status,
        "decision": row.decision,
        "provider_kind": row.provider_kind,
        "provider_label": PROVIDER_LABEL[row.provider_kind],
        "provider": row.provider,
        "model": row.model,
        "prompt_version": row.prompt_version,
        "prompt_hash": row.prompt_hash,
        "grounding": row.grounding_json,
        "proposed_text": row.proposed_text,
        "rationale": c.get("rationale", ""),
        "source_quote": c.get("source_quote", ""),
        "findings": c.get("findings", []),
        "rounds": [
            {k: v for k, v in r.items() if k != "raw_output"}
            | {
                "back": {k: v for k, v in r["back"].items() if k != "raw_output"}
                if r["back"]
                else None
            }
            for r in c.get("rounds", [])  # drafts from before the loop (ADR-047) have none
        ],
        "shown_round": c.get("shown_round"),
        "max_rounds": MAX_ROUNDS,
        "translation_check": c.get("translation_check"),
        "current": c.get("current"),
        "note": row.note,
        "created_by": _name(session, row.created_by),
        "created_at": row.created_at.isoformat(),
        "adopted_text": row.adopted_text,
        "adopted_text_sha256": row.adopted_text_sha256,
        "edited": row.adopted_text is not None and row.adopted_text != row.proposed_text,
        "adopted_by": _name(session, row.adopted_by),
        "adopted_at": row.adopted_at.isoformat() if row.adopted_at else None,
        "approved_by": _name(session, row.approved_by),
        "approved_at": row.approved_at.isoformat() if row.approved_at else None,
        "closed_by": _name(session, row.closed_by),
        "closed_at": row.closed_at.isoformat() if row.closed_at else None,
        "close_reason": row.close_reason,
    }


def listing(session: Session, ds: Dataset, settings: Settings) -> dict[str, Any]:
    """`ds` already carries the overlay (library_dataset)."""
    active = {(r.phrase_key, r.language): r.id for r in _active_rows(session)}
    phrases = [
        {
            "key": p.key,
            "purpose": p.purpose,
            "grounding": [e.ref for e in grounding(ds, p.key)],
            "translations": {
                lang: {
                    "text": t.text,
                    "status": t.status,
                    "reviewed_by": t.reviewed_by,
                    "reviewer_kind": t.reviewer_kind,
                    "draft_id": active.get((p.key, lang)),
                }
                for lang, t in p.translations.items()
            },
        }
        for p in ds.library.phrases
    ]
    rows = session.scalars(
        select(m.PhraseDraft).order_by(m.PhraseDraft.created_at.desc(), m.PhraseDraft.id)
    ).all()
    languages = sorted({lang for mk in ds.family.markets for lang in mk.languages})
    return {
        "phrases": phrases,
        "languages": languages,
        "drafts": [view(session, r) for r in rows],
        "ai": {
            "mode": ai_mode(session, settings),
            "live_calls_today": live_calls_today(session),
            "daily_cap": settings.ai_daily_call_cap if settings.ai_requests_enabled else 0,
            "prompt_version": PROMPT_VERSION,
        },
        "notice": NOTICE,
    }


# ---- actions ----


def _round(t: Try) -> dict[str, Any]:
    back = t.back
    return {
        "no": t.no,
        "provider_kind": t.result.kind,
        "text": t.check.text,
        "decision": t.check.decision,
        "problems": [{"code": code, "detail": detail} for code, detail in t.problems],
        "prompt_hash": prompt_hash(t.prompt),
        "raw_output": t.result.raw_text,
        "back": (
            {
                "provider_kind": back.result.kind,
                "text": back.answer.text if back.answer else None,
                "verdict": back.comparison.verdict if back.comparison else "NOT_CHECKED",
                "prompt_hash": prompt_hash(back.prompt),
                "raw_output": back.result.raw_text,
            }
            if back
            else None
        ),
    }


def request(
    session: Session,
    ds: Dataset,
    settings: Settings,
    user: m.User,
    phrase_key: str,
    language: str,
    note: str,
    provider: AIProvider | None = None,
) -> dict[str, Any]:
    req = draft_request(ds, phrase_key, language, note)
    live_calls = 0

    def propose(task: str, prompt: str) -> ProviderResult:
        nonlocal live_calls
        # Chosen per call: the shared daily cap may be reached in the middle of the loop.
        chosen = provider or choose_provider(
            session, settings, FixtureProvider(FIXTURES), unsaved_calls=live_calls
        )
        try:
            result = chosen.propose(task, prompt)
        except GeminiUnavailable:
            result = NullProvider().propose(task, prompt)
        live_calls += result.kind == "LIVE"
        return result

    tries = run_loop(req, load_glossary(), propose)
    shown = best(tries)
    prompt, result = shown.prompt, shown.result
    check: dict[str, Any] = shown.check.as_dict()
    check["rounds"] = [_round(t) for t in tries]
    check["shown_round"] = shown.no
    check["live_calls"] = live_calls
    check["translation_check"] = _translation_check(ds, phrase_key, language, check["text"])
    check["current"] = (
        {"text": req.current_text, "status": req.current_status}
        if req.current_text is not None
        else None
    )
    row = m.PhraseDraft(
        id=f"pd-{secrets.token_hex(6)}",
        phrase_key=phrase_key,
        language=language,
        status="PROPOSED",
        decision=check["decision"],
        provider_kind="LIVE" if live_calls else result.kind,
        provider=result.provider,
        model=result.model,
        prompt_version=PROMPT_VERSION,
        prompt_hash=prompt_hash(prompt),
        grounding_json=[{"ref": e.ref, "chars": len(e.text)} for e in req.excerpts],
        raw_output=result.raw_text,
        check_json=check,
        proposed_text=check["text"],
        previous_text=req.current_text,
        previous_status=req.current_status,
        note=note or None,
        created_by=user.id,
        created_at=_now(),
    )
    session.add(row)
    ledger.append(
        session,
        f"phrase-draft:{row.id}",
        user.id,
        "PHRASE_DRAFT_REQUESTED",
        {
            "phrase_key": phrase_key,
            "language": language,
            "provider_kind": row.provider_kind,
            "model": row.model,
            "prompt_version": PROMPT_VERSION,
            "prompt_hash": row.prompt_hash,
            "raw_output_sha256": _text_hash(result.raw_text),
            "grounding": [e.ref for e in req.excerpts],
            "decision": row.decision,
            "finding_codes": [f["code"] for f in check["findings"]],
            "rounds": [
                {
                    "no": r["no"],
                    "provider_kind": r["provider_kind"],
                    "decision": r["decision"],
                    "problems": [p["code"] for p in r["problems"]],
                    "raw_output_sha256": _text_hash(r["raw_output"]),
                    "back_verdict": r["back"]["verdict"] if r["back"] else None,
                }
                for r in check["rounds"]
            ],
        },
    )
    session.commit()
    return view(session, row)


def _get(session: Session, draft_id: str) -> m.PhraseDraft:
    row = session.get(m.PhraseDraft, draft_id)
    if row is None:
        raise WorkflowError(404, "NOT_FOUND", f"phrase draft {draft_id!r} not found")
    return row


def _stage(row: m.PhraseDraft, *allowed: str) -> None:
    if row.status not in allowed:
        raise WorkflowError(
            409, "WRONG_STAGE", f"draft is {row.status}; this needs {' or '.join(allowed)}"
        )


def adopt(
    session: Session, ds: Dataset, user: m.User, draft_id: str, text: str | None
) -> dict[str, Any]:
    row = _get(session, draft_id)
    _stage(row, "PROPOSED")
    if row.decision != "NEEDS_REVIEW" or row.proposed_text is None:
        raise WorkflowError(
            409, "NOT_ADOPTABLE", f"the checks gave {row.decision}: only NEEDS_REVIEW is adoptable"
        )
    other = session.scalars(
        select(m.PhraseDraft).where(
            m.PhraseDraft.phrase_key == row.phrase_key,
            m.PhraseDraft.language == row.language,
            m.PhraseDraft.status.in_(ACTIVE),
        )
    ).first()
    if other is not None:
        raise WorkflowError(
            409,
            "ALREADY_ADOPTED",
            f"{other.id} is already {other.status} for {row.phrase_key} {row.language}: "
            "withdraw it first",
            {"draft_id": other.id},
        )
    final = (text if text is not None else row.proposed_text).strip()
    problems = check_text(final, draft_request(ds, row.phrase_key, row.language, ""))
    if problems:
        raise WorkflowError(
            422,
            "TEXT_REJECTED",
            "; ".join(f"{f.code}: {f.detail}" for f in problems),
            {"findings": [f.as_dict() for f in problems]},
        )
    row.status, row.adopted_text = "ADOPTED", final
    row.adopted_text_sha256 = _text_hash(final)
    row.adopted_by, row.adopted_at = user.id, _now()
    ledger.append(
        session,
        f"phrase-draft:{row.id}",
        user.id,
        "PHRASE_DRAFT_ADOPTED",
        {
            "phrase_key": row.phrase_key,
            "language": row.language,
            "text_sha256": row.adopted_text_sha256,
            "edited": final != row.proposed_text,
            "previous_status": row.previous_status,
            "library_status": "DRAFT_PENDING_REVIEW",
        },
    )
    session.commit()
    return view(session, row)


def approve(
    session: Session, user: m.User, draft_id: str, reason: str, text_sha256: str
) -> dict[str, Any]:
    row = _get(session, draft_id)
    _stage(row, "ADOPTED")
    if row.adopted_by == user.id:
        raise WorkflowError(
            409, "SAME_PERSON", "the person who adopted the wording cannot also approve it"
        )
    if text_sha256 != row.adopted_text_sha256:
        raise WorkflowError(
            409,
            "STALE_TEXT",
            "the approval names a different text than the one adopted",
            {"adopted_text_sha256": row.adopted_text_sha256},
        )
    if "claude" in user.display_name.lower():
        raise WorkflowError(409, "AI_REVIEWER", "an AI cannot be recorded as a human reviewer")
    row.status, row.approved_by, row.approved_at = "APPROVED", user.id, _now()
    ledger.append(
        session,
        f"phrase-draft:{row.id}",
        user.id,
        "PHRASE_DRAFT_APPROVED",
        {
            "phrase_key": row.phrase_key,
            "language": row.language,
            "text_sha256": row.adopted_text_sha256,
            "adopted_by": row.adopted_by,
            "reviewer_kind": "human",
            "reason": reason,
            "library_status": "APPROVED_FOR_DEMO",
        },
    )
    session.commit()
    return view(session, row)


def _close(
    session: Session, user: m.User, row: m.PhraseDraft, status: str, event: str, reason: str
) -> dict[str, Any]:
    was = row.status
    row.status, row.closed_by, row.closed_at, row.close_reason = status, user.id, _now(), reason
    ledger.append(
        session,
        f"phrase-draft:{row.id}",
        user.id,
        event,
        {
            "phrase_key": row.phrase_key,
            "language": row.language,
            "was": was,
            "reason": reason,
            "text_sha256": row.adopted_text_sha256,
        },
    )
    session.commit()
    return view(session, row)


def withdraw(session: Session, user: m.User, draft_id: str, reason: str) -> dict[str, Any]:
    row = _get(session, draft_id)
    _stage(row, *ACTIVE)
    return _close(session, user, row, "WITHDRAWN", "PHRASE_DRAFT_WITHDRAWN", reason)


def dismiss(session: Session, user: m.User, draft_id: str, reason: str) -> dict[str, Any]:
    row = _get(session, draft_id)
    _stage(row, "PROPOSED")
    return _close(session, user, row, "DISMISSED", "PHRASE_DRAFT_DISMISSED", reason)
