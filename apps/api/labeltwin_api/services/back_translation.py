"""AI back-translation of DE/FR phrase text (FR-65, ADR-035). Advisory: it records what a model
read in the translated text and how that compares with the reviewed English; it never changes the
library, a label or a gate.

The provider is LIVE Gemini only when AI requests are enabled and under the daily cap shared with
the other AI features; otherwise a HAND-WRITTEN fixture labelled FIXTURE, else no proposal (NULL).
The text compared is the one in effect (library file plus adopted wording, FR-64).
"""

import secrets
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from labeltwin.ai.back_translation import (
    PROMPT_VERSION,
    BackAnswer,
    BackRequest,
    build_prompt,
    parse_response,
    task_id,
)
from labeltwin.ai.corpus import CORPUS_DIR
from labeltwin.ai.phrase_draft import prompt_hash
from labeltwin.ai.provider import AIProvider, FixtureProvider, NullProvider
from labeltwin.domain.hashing import sha256_hex
from labeltwin.rules.loader import Dataset
from labeltwin.verification.back_translation import compare_back
from labeltwin.verification.translation import load_glossary
from labeltwin_api.ai_gemini import GeminiUnavailable
from labeltwin_api.config import Settings
from labeltwin_api.db import models as m
from labeltwin_api.services import ledger
from labeltwin_api.services.aodcl import choose_provider
from labeltwin_api.services.phrase_drafts import PROVIDER_LABEL
from labeltwin_api.services.workflow import WorkflowError

FIXTURES = CORPUS_DIR / "back_translation_fixtures"
NOTICE = (
    "Advisory. The model reads only the translated text, never the English, and its English is "
    "compared with the reviewed source by fixed checks (numbers, units, codes, glossary terms, "
    "negations). No difference found does not mean the translation is right: a model can "
    "silently correct an error or invent one. It never approves, blocks or changes anything; "
    "meaning still needs a qualified translator."
)


def _hash(text: str) -> str:
    return "sha256:" + sha256_hex(text.encode("utf-8"))


def _texts(ds: Dataset, phrase_key: str, language: str) -> tuple[Any, Any, str]:
    phrase = ds.library.phrase(phrase_key)
    if phrase is None:
        raise WorkflowError(404, "NOT_FOUND", f"phrase {phrase_key!r} not found")
    english = phrase.translations.get("en")
    target = phrase.translations.get(language)
    if english is None or target is None:
        raise WorkflowError(
            409, "NO_TEXT", f"{phrase_key} has no {'English' if english is None else language} text"
        )
    return english, target, phrase.purpose


def view(
    session: Session, row: m.BackTranslation, current: dict[tuple[str, str], str]
) -> dict[str, Any]:
    r = row.result_json
    user = session.get(m.User, row.created_by)
    return {
        "id": row.id,
        "phrase_key": row.phrase_key,
        "language": row.language,
        "source_text": row.source_text,
        "source_status": row.source_status,
        "english_text": row.english_text,
        "provider_kind": row.provider_kind,
        "provider_label": PROVIDER_LABEL[row.provider_kind],
        "model": row.model,
        "prompt_version": row.prompt_version,
        "prompt_hash": row.prompt_hash,
        "decision": row.decision,
        "back_translation": row.back_text,
        "notes": r.get("notes", ""),
        "findings": r.get("findings", []),
        "comparison": r.get("comparison"),
        "stale": current.get((row.phrase_key, row.language)) != row.source_text_sha256,
        "created_by": user.display_name if user else row.created_by,
        "created_at": row.created_at.isoformat(),
    }


def _current_hashes(ds: Dataset) -> dict[tuple[str, str], str]:
    return {
        (p.key, lang): _hash(t.text)
        for p in ds.library.phrases
        for lang, t in p.translations.items()
    }


def request(
    session: Session,
    ds: Dataset,
    settings: Settings,
    user: m.User,
    phrase_key: str,
    language: str,
    provider: AIProvider | None = None,
) -> dict[str, Any]:
    if language == "en":
        raise WorkflowError(422, "ENGLISH_IS_SOURCE", "English is the source text")
    english, target, purpose = _texts(ds, phrase_key, language)
    req = BackRequest(phrase_key, purpose, language, target.text)
    prompt = build_prompt(req)
    chosen = provider or choose_provider(session, settings, FixtureProvider(FIXTURES))
    try:
        result = chosen.propose(task_id(req), prompt)
    except GeminiUnavailable:
        result = NullProvider().propose(task_id(req), prompt)
    if result.kind == "NULL":
        answer = BackAnswer(
            "ABSTAINED",
            None,
            "",
            (
                {
                    "code": "NO_PROPOSAL",
                    "severity": "info",
                    "detail": "AI requests are off or the model was unavailable, and there is no "
                    "recorded answer or hand-written fixture for this phrase and language",
                },
            ),
        )
    else:
        answer = parse_response(result.raw_text)
    comparison = (
        compare_back(english.text, answer.text, language, load_glossary()).as_dict()
        if answer.text
        else None
    )
    row = m.BackTranslation(
        id=f"bt-{secrets.token_hex(6)}",
        phrase_key=phrase_key,
        language=language,
        source_text=target.text,
        source_text_sha256=_hash(target.text),
        source_status=target.status,
        english_text=english.text,
        provider_kind=result.kind,
        provider=result.provider,
        model=result.model,
        prompt_version=PROMPT_VERSION,
        prompt_hash=prompt_hash(prompt),
        raw_output=result.raw_text,
        decision=answer.decision,
        back_text=answer.text,
        result_json={**answer.as_dict(), "comparison": comparison},
        created_by=user.id,
        created_at=datetime.now(UTC),
    )
    session.add(row)
    ledger.append(
        session,
        f"back-translation:{row.id}",
        user.id,
        "BACK_TRANSLATION_RECORDED",
        {
            "phrase_key": phrase_key,
            "language": language,
            "source_text_sha256": row.source_text_sha256,
            "provider_kind": row.provider_kind,
            "model": row.model,
            "prompt_version": PROMPT_VERSION,
            "prompt_hash": row.prompt_hash,
            "raw_output_sha256": _hash(result.raw_text),
            "decision": row.decision,
            "verdict": comparison["verdict"] if comparison else None,
            "finding_codes": [f["check_id"] for f in comparison["findings"]] if comparison else [],
        },
    )
    session.commit()
    return {**view(session, row, _current_hashes(ds)), "notice": NOTICE}


def listing(
    session: Session, ds: Dataset, phrase_key: str | None, language: str | None
) -> dict[str, Any]:
    q = select(m.BackTranslation)
    if phrase_key:
        q = q.where(m.BackTranslation.phrase_key == phrase_key)
    if language:
        q = q.where(m.BackTranslation.language == language)
    rows = session.scalars(
        q.order_by(m.BackTranslation.created_at.desc(), m.BackTranslation.id).limit(50)
    ).all()
    current = _current_hashes(ds)
    return {
        "back_translations": [view(session, r, current) for r in rows],
        "current": {
            p.key: {
                lang: {"text": t.text, "status": t.status} for lang, t in p.translations.items()
            }
            for p in ds.library.phrases
        },
        "notice": NOTICE,
    }
