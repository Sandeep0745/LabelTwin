"""AODCL service: run a curated task, record the candidate, RA review (step [7]) (FR-61…FR-63).

Invariant I-4: nothing here writes a rule file, changes a rule's status or reaches the compiler.
ACCEPT_FOR_DEMO only stores an INCOMPLETE rule draft text for a human to finish through the
normal rule lifecycle (citation verification, fixtures, review, activation).
"""

import secrets
from datetime import UTC, date, datetime
from typing import Any

import yaml
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from labeltwin.ai.corpus import Document, Task
from labeltwin.ai.pipeline import OUTCOME, PROMPT_VERSION, DiffFn, run_task
from labeltwin.ai.provider import AIProvider, FixtureProvider, NullProvider
from labeltwin.compiler.model import RuleSet, VariantContext
from labeltwin.compiler.simulate import compile_variant
from labeltwin.rules.dsl import Predicate
from labeltwin.rules.loader import Dataset
from labeltwin_api.ai_gemini import PLACEHOLDER_MODELS, GeminiProvider, GeminiUnavailable
from labeltwin_api.ai_recorded import (
    RECORDED,
    LiveProvider,
    RecordedProvider,
    RecordingUnavailable,
    ReplayProvider,
)
from labeltwin_api.config import Settings
from labeltwin_api.db import models as m
from labeltwin_api.services import ledger
from labeltwin_api.services.workflow import WorkflowError

REVIEW_DECISIONS = {"ACCEPT_FOR_DEMO", "EDIT", "REJECT", "DEFER"}


ON = date(2026, 11, 25)


def compilation_diff(ds: Dataset) -> DiffFn:
    """Step [6]: where the candidate would apply across today's variants, vs today's rules."""
    rules = RuleSet.active(ds.rules)
    rev = ds.baseline.revision

    def diff(pred: Predicate, element_key: str) -> dict[str, list[str]]:
        out: dict[str, list[str]] = {
            "candidate_only_new": [],
            "shared": [],
            "uncertain": [],
            "not_applicable": [],
        }
        for c in ds.family.variant_contexts():
            ctx = VariantContext(**c)
            facts = ds.family.fact_view(ctx.sku, rev, ctx.pack_level)
            result = OUTCOME[pred.evaluate(facts, c)]
            current = element_key in compile_variant(ds.family, rev, ctx, rules, ON).obligations
            key = (
                "uncertain"
                if result == "UNKNOWN"
                else "not_applicable"
                if result == "NOT_APPLICABLE"
                else "shared"
                if current
                else "candidate_only_new"
            )
            out[key].append(ctx.variant_id)
        return out

    return diff


def fact_types(ds: Dataset) -> dict[str, str]:
    """Value type of every product fact key, for the prompt (aodcl-prompt-2). Types only:
    the prompt never carries the product's values."""
    names = {bool: "boolean", int: "number", float: "number", str: "string", list: "list"}
    out: dict[str, str] = {}
    for c in ds.family.variant_contexts():
        facts = ds.family.fact_view(c["sku"], ds.baseline.revision, c["pack_level"])
        for k, v in facts.items():
            if v is not None and k not in out:
                out[k] = names.get(type(v), "value")
    return {k: out.get(k, "unknown") for k in ds.family.fact_vocabulary}


def live_calls_today(session: Session) -> int:
    """LIVE model calls since midnight UTC, across every AI feature (one shared daily cap)."""
    today = datetime.now(UTC).replace(hour=0, minute=0, second=0, microsecond=0)
    total = 0
    for table in (
        m.AICandidate,
        m.BackTranslation,
        m.LabelPrompt,
        m.ChangePrompt,
    ):
        total += (
            session.scalar(
                select(func.count())
                .select_from(table)
                .where(table.provider_kind == "LIVE", table.created_at >= today)
            )
            or 0
        )
    # One layout suggestion or wording draft can make several calls (ADR-044, ADR-047); rows from
    # before the loops made one.
    layouts = session.scalars(
        select(m.LayoutSuggestion.result_json).where(
            m.LayoutSuggestion.provider_kind == "LIVE", m.LayoutSuggestion.created_at >= today
        )
    )
    drafts = session.scalars(
        select(m.PhraseDraft.check_json).where(
            m.PhraseDraft.provider_kind == "LIVE", m.PhraseDraft.created_at >= today
        )
    )
    return total + sum(int(body.get("live_calls", 1)) for body in [*layouts, *drafts])


def ai_mode(session: Session, settings: Settings) -> str:
    """LIVE, or OFFLINE with what is missing, for the status lines. Never shows the key."""
    if not settings.ai_requests_enabled:
        return "OFFLINE (recorded real answers, else hand-written fixtures, else no suggestion)"
    if not settings.gemini_api_key or settings.gemini_model in PLACEHOLDER_MODELS:
        return "OFFLINE (AI is on, but GEMINI_API_KEY or GEMINI_MODEL is not set in .env)"
    cap = settings.ai_daily_call_cap
    if cap <= 0:
        return "OFFLINE (AI is on, but AI_DAILY_CALL_CAP is 0 in .env)"
    if live_calls_today(session) >= cap:
        return f"OFFLINE (today's limit of {cap} live calls is used up)"
    return "LIVE"


def choose_provider(
    session: Session,
    settings: Settings,
    fallback: AIProvider | None = None,
    unsaved_calls: int = 0,
) -> AIProvider:
    """LIVE only when explicitly enabled, configured and under the daily cap; otherwise a
    RECORDED real answer to exactly this prompt (ADR-040), else the hand-written FIXTURE for the
    task (both labelled as such), else NULL (abstain).
    `unsaved_calls`: LIVE calls this request already made, which have no row yet."""
    used = live_calls_today(session) + unsaved_calls
    if settings.ai_requests_enabled and used < settings.ai_daily_call_cap:
        try:
            return LiveProvider(GeminiProvider(settings.gemini_api_key, settings.gemini_model))
        except GeminiUnavailable:
            pass
    return ReplayProvider(fallback or FixtureProvider())


def run(
    session: Session,
    ds: Dataset,
    docs: dict[str, Document],
    tasks: dict[str, Task],
    settings: Settings,
    user: m.User,
    task_id: str,
    provider: AIProvider | None = None,
) -> dict[str, Any]:
    task = tasks.get(task_id)
    if task is None:
        raise WorkflowError(404, "NOT_FOUND", f"task {task_id!r} not found")
    if provider is None and task.id in RECORDED:
        provider = RecordedProvider()  # ADR-023: replay the committed live response, labelled
    chosen = provider or choose_provider(session, settings)
    vocab, diff = set(ds.family.fact_vocabulary), compilation_diff(ds)
    try:
        report = run_task(task, docs, chosen, vocab, diff, fact_types(ds))
    except RecordingUnavailable as exc:
        raise WorkflowError(409, "RECORDING_UNAVAILABLE", str(exc)) from exc
    except GeminiUnavailable:  # offline fallback: abstain
        report = run_task(task, docs, NullProvider(), vocab, diff, fact_types(ds))
    body = report.as_dict()
    row = m.AICandidate(
        id=f"aic-{secrets.token_hex(6)}",
        task_id=task.id,
        provider_kind=report.provider.kind,
        provider=report.provider.provider,
        model=report.provider.model,
        prompt_version=PROMPT_VERSION,
        prompt_hash=report.prompt_hash,
        snapshot_hashes_json=report.snapshot_hashes,
        raw_output=report.provider.raw_text,
        report_json=body,
        decision=report.decision,
        stage=report.stage,
        created_by=user.id,
    )
    session.add(row)
    ledger.append(
        session,
        f"ai:{row.id}",
        user.id,
        "AI_CANDIDATE_RECORDED",
        {
            "task_id": task.id,
            "provider_kind": row.provider_kind,
            "decision": row.decision,
            "stage": row.stage,
            "prompt_hash": row.prompt_hash,
        },
    )
    session.commit()
    return view(row)


def view(row: m.AICandidate) -> dict[str, Any]:
    label = {
        "FIXTURE": "HAND-WRITTEN FIXTURE (not a model output)",
        "NULL": "AI disabled: no proposal",
        "LIVE": "LIVE model output",
        "RECORDED": f"RECORDED LIVE OUTPUT ({row.model}, a real response from a committed run, "
        "replayed: no new call)",
    }[row.provider_kind]
    return {
        "candidate_row_id": row.id,
        "provider_label": label,
        "research_demo_only": True,
        "review": {
            "decision": row.review_decision,
            "reviewer_id": row.reviewer_id,
            "reviewed_at": row.reviewed_at.isoformat() if row.reviewed_at else None,
            "note": row.review_note,
        },
        "draft_rule_yaml": row.draft_rule_yaml,
        **row.report_json,
        "decision": row.decision,
    }


def review(
    session: Session,
    docs: dict[str, Document],
    user: m.User,
    row_id: str,
    decision: str,
    note: str,
) -> dict[str, Any]:
    row = session.get(m.AICandidate, row_id)
    if row is None:
        raise WorkflowError(404, "NOT_FOUND", f"candidate {row_id!r} not found")
    if decision not in REVIEW_DECISIONS:
        raise WorkflowError(
            422, "BAD_DECISION", f"decision must be one of {sorted(REVIEW_DECISIONS)}"
        )
    if row.review_decision is not None:
        raise WorkflowError(409, "ALREADY_REVIEWED", "this candidate was already reviewed")
    stale = [d for d, h in row.snapshot_hashes_json.items() if d not in docs or docs[d].sha256 != h]
    if stale and decision == "ACCEPT_FOR_DEMO":
        row.decision = "STALE"
        ledger.append(
            session, f"ai:{row.id}", user.id, "AI_CANDIDATE_STALE", {"changed_sources": stale}
        )
        session.commit()
        raise WorkflowError(
            409,
            "STALE_SOURCE",
            "the source text changed after this candidate was made: run the task again",
            {"changed_sources": stale},
        )
    if decision == "ACCEPT_FOR_DEMO" and row.decision != "NEEDS_REVIEW":
        raise WorkflowError(
            409, "NOT_REVIEWABLE", f"only NEEDS_REVIEW candidates can be accepted ({row.decision})"
        )
    row.review_decision = decision
    row.reviewer_id = user.id
    row.reviewed_at = datetime.now(UTC)
    row.review_note = note
    if decision == "ACCEPT_FOR_DEMO":
        row.draft_rule_yaml = _draft(row)
    ledger.append(
        session,
        f"ai:{row.id}",
        user.id,
        "AI_CANDIDATE_REVIEWED",
        {"decision": decision, "note": note, "activated": False},
    )
    session.commit()
    return view(row)


def _draft(row: m.AICandidate) -> str:
    """An INCOMPLETE rule draft for a human: it cannot load as an active rule (no verified
    citation, no value source, no review block)."""
    c = row.report_json["candidate"]
    span = c["retrieved_spans"][0]
    draft = {
        "id": f"AI-DRAFT-{row.task_id}",
        "version": "0.1",
        "title": f"DRAFT from AODCL candidate {c['candidate_id']} (task {row.task_id})",
        "status_note": "INCOMPLETE DRAFT: verify citation, add value source, fixtures and review",
        "source": {
            "document_id": span["document_id"],
            "quoted_text": span["quoted_text"],
            "offsets": [span["start"], span["end"]],
            "snapshot_sha256": c["source_snapshot_sha256"],
            "exact_clause": None,
            "verified_by": None,
        },
        "applicability": c["applicability_dsl"],
        "obligations": [{"element_key": c["element_key"], "element_type": c["element_type"]}],
        "fixtures": c["fixture_proposals"],
        "origin": {
            "aodcl_row": row.id,
            "provider_kind": row.provider_kind,
            "reviewer": row.reviewer_id,
        },
    }
    header = "# AODCL draft (NOT a rule): finish it through the normal rule lifecycle (G0).\n"
    return header + yaml.safe_dump(draft, sort_keys=False, allow_unicode=True)
