"""Translation check of EN/DE/FR label text (FR-47, ADR-031). Read-only and advisory.

Which languages a phrase needs, and what each language version of a label contains, come from
planning the label variants exactly as drafting does (today, or as of a change). Nothing is stored
and no ledger event is written: the check reads data, it does not act on it.
"""

from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from labeltwin.rules.loader import Dataset
from labeltwin.verification.translation import (
    TranslationReport,
    check_candidate,
    check_label_set,
    check_library,
    languages_needed,
    load_glossary,
)
from labeltwin_api.db import models as m
from labeltwin_api.services.upload_check import required_content
from labeltwin_api.services.workflow import WorkflowError

NOTICE = (
    "Consistency check, not a translation approval: it compares terms, numbers, units, codes, "
    "coverage and approval status across languages. A fluent but wrong translation that uses the "
    "right terms and figures passes; meaning needs a qualified translator. The glossary was "
    "written by AI and is provisional (review H-8), so its findings go to review."
)


def _answer(report: TranslationReport, **extra: Any) -> dict[str, Any]:
    return {**report.as_dict(), **extra, "glossary": load_glossary().as_dict(), "notice": NOTICE}


def library(session: Session, ds: Dataset) -> dict[str, Any]:
    variants = session.scalars(select(m.LabelVariant.id).order_by(m.LabelVariant.id)).all()
    plans = []
    for vid in variants:
        req = required_content(session, ds, vid, None)
        plans.append((req.context.language, req.plan))
    needed = languages_needed(plans)
    report = check_library(ds.library, load_glossary(), needed)
    return _answer(
        report,
        needed={k: sorted(v) for k, v in sorted(needed.items())},
        variants_planned=len(variants),
    )


def label_set(
    session: Session,
    ds: Dataset,
    sku: str,
    pack_level: str,
    market: str,
    change_id: str | None,
) -> dict[str, Any]:
    if session.get(m.Sku, sku) is None:
        raise WorkflowError(404, "NOT_FOUND", f"SKU {sku!r} not found")
    prefix = f"{sku}:{pack_level}:{market}-"
    variants = session.scalars(
        select(m.LabelVariant.id).where(m.LabelVariant.id.startswith(prefix))
    ).all()
    if not variants:
        raise WorkflowError(404, "NOT_FOUND", f"no {pack_level} labels for {sku} in {market}")
    plans = {}
    on = None
    for vid in variants:
        req = required_content(session, ds, vid, change_id)
        plans[req.context.language] = req.plan
        on = req.on
    report = check_label_set(plans, load_glossary())
    return _answer(
        report,
        sku=sku,
        pack_level=pack_level,
        market=market,
        change_id=change_id,
        requirements_as_of=on.isoformat() if on else None,
    )


def candidate(ds: Dataset, phrase_key: str, language: str, text: str) -> dict[str, Any]:
    phrase = ds.library.phrase(phrase_key)
    if phrase is None:
        raise WorkflowError(404, "NOT_FOUND", f"phrase {phrase_key!r} not found")
    try:
        report = check_candidate(ds.library, load_glossary(), phrase_key, language, text)
    except ValueError as exc:
        raise WorkflowError(422, "CANDIDATE_INVALID", str(exc)) from exc
    current = phrase.translations.get(language)
    return _answer(
        report,
        phrase_key=phrase_key,
        language=language,
        text=text,
        source_text=phrase.translations["en"].text,
        current_text=current.text if current else None,
        current_status=current.status if current else None,
    )
