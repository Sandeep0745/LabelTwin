"""Agent run (FR-76, ADR-045): one plain request through impact, writer, designer, checker, audit.

A controlled workflow, not a free agent: this code fixes the order, every step calls the same
service as its own screen, and fixed checks judge every AI answer. The run stops for a person:

WAITING_WORDING   missing wording was drafted; an engineer adopts it and an RA approves it
WAITING_CONFIRM   the person compares old and new values and the affected labels, and confirms
WAITING_LAYOUT    the person picks a layout for the label with the smallest text
WAITING_SIGNATURES  every affected label is drafted and checked; RA and QA sign and release

Nothing here signs, approves wording or releases: those services are not called, and they need the
RA's or QA's own session. Each step writes one AGENT_STEP ledger event, beside the events the
services already write. Before each move the run re-reads the state, so a repeated request after an
interruption continues and never commits or drafts twice.
"""

import secrets
from collections import Counter
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from labeltwin.compiler.changes import parse_change
from labeltwin.compiler.model import RuleSet
from labeltwin.rules.loader import Dataset
from labeltwin_api.config import Settings
from labeltwin_api.db import models as m
from labeltwin_api.deps import product_dataset
from labeltwin_api.services import change_prompts, layout_suggestions, ledger, phrase_drafts
from labeltwin_api.services import governance as gov
from labeltwin_api.services import labels as lsvc
from labeltwin_api.services.changes import DatasetOutOfSync, simulate_and_record
from labeltwin_api.services.phrase_drafts import PROVIDER_LABEL
from labeltwin_api.services.workflow import WorkflowError
from labeltwin_api.storage import LocalArtifactStore

AGENTS: tuple[str, ...] = ("impact", "writer", "designer", "checker", "audit")
WAITING = ("WAITING_WORDING", "WAITING_CONFIRM", "WAITING_LAYOUT")
NOTICE = (
    "The order of the steps is fixed by the program, not chosen by a model. AI reads the request, "
    "drafts missing wording and proposes a layout; fixed rules and checks decide whether each "
    "answer may be used. No agent can approve wording, confirm a change, sign or release a label: "
    "the run stops and waits for a person each time. Synthetic demo data only."
)


def _step(
    agent: str, by: str, result: str, summary: str, inputs: list[str], outputs: list[str]
) -> dict[str, Any]:
    return {
        "agent": agent,
        "by": by,
        "result": result,  # PASSED | WAITING | STOPPED
        "summary": summary,
        "input": inputs,
        "output": outputs,
        "at": datetime.now(UTC).isoformat(),
    }


def _source(kind: str, model: str | None) -> str:
    return PROVIDER_LABEL[kind] + (f" ({model})" if model else "")


def _show(value: Any) -> str:
    return {True: "yes", False: "no", None: "not set"}.get(value, str(value))


def _save(session: Session, row: m.AgentRun, user: m.User, stage: str, *steps: Any) -> None:
    """One step per agent: a repeated one (wording checked again) replaces the older result."""
    new = {s["agent"]: s for s in steps}
    kept = {s["agent"]: s for s in row.steps_json}
    kept.update(new)
    row.steps_json = [kept[a] for a in AGENTS if a in kept]
    row.stage, row.updated_at = stage, datetime.now(UTC)
    for s in steps:
        ledger.append(
            session,
            f"agent-run:{row.id}",
            user.id,
            "AGENT_STEP",
            {k: s[k] for k in ("agent", "by", "result", "summary")} | {"stage": stage},
        )
    session.commit()


def get(session: Session, run_id: str) -> m.AgentRun:
    row = session.get(m.AgentRun, run_id)
    if row is None:
        raise WorkflowError(404, "NOT_FOUND", f"agent run {run_id!r} not found")
    return row


def _labels(session: Session, row: m.AgentRun) -> list[dict[str, Any]]:
    """The drafts of this run with their state now, so the screen follows RA, QA and release."""
    out = []
    for rev_id in row.revisions_json:
        rev = session.get(m.LabelRevision, rev_id)
        if rev is not None:
            out.append(
                {
                    "revision_id": rev.id,
                    "variant_id": rev.variant_id,
                    "status": rev.status,
                    "signed_by": list(
                        session.scalars(
                            select(m.Approval.role)
                            .where(
                                m.Approval.revision_id == rev.id, m.Approval.decision == "APPROVE"
                            )
                            .order_by(m.Approval.signed_at)
                        )
                    ),
                }
            )
    return out


def view(session: Session, row: m.AgentRun) -> dict[str, Any]:
    done = {s["agent"] for s in row.steps_json}
    user = session.get(m.User, row.created_by)
    prompt = session.get(m.ChangePrompt, row.change_prompt_id) if row.change_prompt_id else None
    layout = (
        session.get(m.LayoutSuggestion, row.layout_suggestion_id)
        if row.layout_suggestion_id
        else None
    )
    return {
        "id": row.id,
        "request": row.request_text,
        "wish": row.wish_text,
        "stage": row.stage,
        "steps": row.steps_json,
        "not_started": [a for a in AGENTS if a not in done],
        "change_id": row.change_id,
        "change": change_prompts.view(session, prompt) if prompt else None,
        "layout": layout_suggestions.view(session, layout) if layout else None,
        "labels": _labels(session, row),
        "created_by": user.display_name if user else row.created_by,
        "created_at": row.created_at.isoformat(),
        "notice": NOTICE,
    }


def listing(session: Session) -> dict[str, Any]:
    rows = session.scalars(
        select(m.AgentRun).order_by(m.AgentRun.created_at.desc(), m.AgentRun.id).limit(20)
    ).all()
    return {
        "runs": [
            {"id": r.id, "request": r.request_text, "stage": r.stage, "change_id": r.change_id}
            for r in rows
        ],
        "notice": NOTICE,
    }


# ---- impact and writer ----


def start(
    session: Session, ds: Dataset, settings: Settings, user: m.User, text: str, wish: str
) -> dict[str, Any]:
    """Reads the request, computes the impact and looks for missing wording. Changes nothing."""
    read = change_prompts.read(session, ds, settings, user, text)
    now = datetime.now(UTC)
    row = m.AgentRun(
        id=f"run-{secrets.token_hex(6)}",
        request_text=text.strip(),
        wish_text=wish.strip(),
        stage="STOPPED",
        steps_json=[],
        revisions_json=[],
        change_prompt_id=read["id"],
        created_by=user.id,
        created_at=now,
        updated_at=now,
    )
    session.add(row)
    session.flush()
    if read["change"] is None:
        why = [f["detail"] for f in read["findings"] if f["severity"] != "info"]
        _save(
            session,
            row,
            user,
            "STOPPED",
            _step(
                "impact",
                _reader(read),
                "STOPPED",
                f"No clear change in this request ({read['decision']}). Nothing was guessed.",
                [f"Request: {row.request_text}"],
                why or ["Write which product fact gets which new value."],
            ),
        )
        return view(session, row)
    return _impact_and_wording(session, ds, settings, user, row)


def _reader(read: dict[str, Any]) -> str:
    return f"Fixed reading; model: {_source(read['provider_kind'], read['model'])}"


def _impact_and_wording(
    session: Session, ds: Dataset, settings: Settings, user: m.User, row: m.AgentRun
) -> dict[str, Any]:
    prompt = session.get(m.ChangePrompt, row.change_prompt_id)
    assert prompt is not None and prompt.product_id is not None
    read = change_prompts.view(session, prompt)
    change = parse_change(read["change"])
    change_prompts.check_use(session, ds, prompt.id, prompt.product_id, change)
    pds = product_dataset(ds, prompt.product_id)
    try:
        result = simulate_and_record(
            session, pds, prompt.product_id, change, datetime.now(UTC), True, author_id=user.id
        )
    except DatasetOutOfSync as exc:
        raise WorkflowError(409, "DATASET_OUT_OF_SYNC", str(exc)) from exc
    change_prompts.mark_used(session, user, prompt.id, result.change_id)
    row.change_id = result.change_id
    impact = result.response
    affected = [v["variant_id"] for v in impact["affected"]]
    values = [
        f"{r['fact']}: {', '.join(sorted({_show(b) for b in r['before'].values()}))} today, "
        f"{_show(r['after'])} after the change ({', '.join(r['before'])})"
        for r in read["rows"]
    ]
    step = _step(
        "impact",
        f"{_reader(read)}; affected labels: rule engine, no AI",
        "PASSED" if affected else "STOPPED",
        f"{len(affected)} of {impact['variant_count']} labels must change",
        [f"Request: {row.request_text}"],
        [*values, f"Affected: {', '.join(affected) or 'none'}"],
    )
    if not affected:
        _save(session, row, user, "STOPPED", step)
        return view(session, row)
    writer, waiting = _write(session, ds, settings, user, impact)
    _save(session, row, user, "WAITING_WORDING" if waiting else "WAITING_CONFIRM", step, writer)
    return view(session, row)


def _tries(d: dict[str, Any]) -> str:
    answered = [r for r in d["rounds"] if r["provider_kind"] != "NULL"]
    out = f" · {len(answered)} of {d['max_rounds']} tries" if answered else ""
    back = next((r["back"] for r in answered if r["no"] == d["shown_round"]), None)
    if back and back["text"]:
        same = back["verdict"] == "NO_DIFFERENCE_FOUND"
        out += f" · read back as “{back['text']}”" + ("" if same else ": CHECK THE MEANING")
    return out


def _unapproved(session: Session, affected: list[dict[str, Any]]) -> list[m.PhraseDraft]:
    """Adopted wording no RA approved yet that this change would print on an affected label."""
    printed = {
        (v["language"], fields["Printed text"][1])
        for v in affected
        for fields in v["printed_changes"].values()
        if "Printed text" in fields
    }
    adopted = session.scalars(
        select(m.PhraseDraft)
        .where(m.PhraseDraft.status == "ADOPTED")
        .order_by(m.PhraseDraft.phrase_key, m.PhraseDraft.language)
    )
    return [d for d in adopted if (d.language, d.adopted_text) in printed]


def _write(
    session: Session,
    ds: Dataset,
    settings: Settings,
    user: m.User,
    impact: dict[str, Any],
) -> tuple[dict[str, Any], bool]:
    """Drafts each missing phrase once. An open proposal is shown again, not asked for again."""
    missing, unapproved = impact["missing_wording"], _unapproved(session, impact["affected"])
    asked = [f"{w['phrase_key']} in {w['language']}" for w in missing]
    if not missing and not unapproved:
        step = _step(
            "writer",
            "Approved phrase library, no AI needed",
            "PASSED",
            "All wording for the affected labels is already in the library",
            [f"Phrases needed by {len(impact['affected'])} labels"],
            ["No new wording"],
        )
        return step, False
    outputs, sources = [], set()
    for d in unapproved:
        asked.append(f"{d.phrase_key} in {d.language}")
        outputs.append(
            f"{d.phrase_key} ({d.language}): “{d.adopted_text}” · adopted, an RA must approve it"
        )
    for w in missing:
        name = f"{w['phrase_key']} ({w['language']})"
        if w["needs_english_first"]:
            outputs.append(f"{name}: waits for the approved English text")
            continue
        open_draft = session.scalars(
            select(m.PhraseDraft)
            .where(
                m.PhraseDraft.phrase_key == w["phrase_key"],
                m.PhraseDraft.language == w["language"],
                m.PhraseDraft.status == "PROPOSED",
                m.PhraseDraft.decision == "NEEDS_REVIEW",
            )
            .order_by(m.PhraseDraft.created_at.desc())
        ).first()
        try:
            shown = (
                phrase_drafts.view(session, open_draft)
                if open_draft
                else phrase_drafts.request(
                    session, ds, settings, user, w["phrase_key"], w["language"], ""
                )
            )
        except WorkflowError as exc:  # e.g. the English text is adopted but not yet approved
            outputs.append(f"{name}: {exc.message}")
            continue
        sources.add(_source(shown["provider_kind"], shown["model"]))
        text = f"“{shown['proposed_text']}”" if shown["proposed_text"] else "no text"
        outputs.append(f"{name}: {text} · {shown['decision']}{_tries(shown)}")
    step = _step(
        "writer",
        f"{'; '.join(sorted(sources)) or 'No model asked'}; wording checks: fixed, no AI",
        "WAITING",
        "New wording is needed. An engineer adopts it and an RA approves it in the Wording "
        "Assistant, then this run continues",
        asked,
        outputs,
    )
    return step, True


# ---- after the person confirmed: designer ----


def _confirm(
    session: Session,
    ds: Dataset,
    settings: Settings,
    store: LocalArtifactStore,
    user: m.User,
    row: m.AgentRun,
) -> dict[str, Any]:
    assert row.change_id is not None
    cr = session.get(m.ChangeRequest, row.change_id)
    assert cr is not None
    if cr.status == "SIMULATED":  # else: already confirmed, and the step after it was interrupted
        gov.commit_change(session, ds, user, row.change_id)
    family, rules, on = lsvc._inputs(ds, session, row.change_id)
    target = _hardest_to_read(session, ds, family, rules, on, row.change_id)
    if target is None:
        step = _step(
            "designer",
            "No AI",
            "PASSED",
            "The design of these labels is fixed by a family design review",
            ["Affected labels"],
            ["Standard layout for every label"],
        )
        _save(session, row, user, "WAITING_LAYOUT", step)
        return view(session, row)
    variant, size, others = target
    s = layout_suggestions.suggest(
        session, settings, ds, store, user, variant, row.change_id, row.wish_text
    )
    row.layout_suggestion_id = s["id"]
    model = [o for o in s["options"] if o["round"] is not None]
    ok = [o for o in model if o["accepted"]]
    tries = sum(r["provider_kind"] != "NULL" for r in s["rounds"])
    step = _step(
        "designer",
        f"{_source(s['provider_kind'], s['model'])}; fixed search and layout checks: no AI",
        "WAITING",
        f"{len(ok)} AI layout(s) passed the checks, {len(model) - len(ok)} refused, "
        f"{tries} of {s['max_rounds']} tries. Pick the layout for this label",
        [f"Label with the smallest text: {variant} ({size:g} pt)", f"Wish: {s['wish']}"],
        [
            *(
                f"{o['name']}: {'accepted' if o['accepted'] else 'refused'}"
                + (f", text {o['measured']['font_pt']:g} pt" if o["measured"] else "")
                for o in s["options"]
            ),
            f"The other {others} labels keep the standard layout",
        ],
    )
    _save(session, row, user, "WAITING_LAYOUT", step)
    return view(session, row)


def _hardest_to_read(
    session: Session, ds: Dataset, family: Any, rules: RuleSet, on: Any, change_id: str
) -> tuple[str, float, int] | None:
    """The affected label that the standard layout prints smallest: there a layout helps most."""
    variants = lsvc.impacted_variants(session, change_id)
    sizes = []
    for vid in variants:
        ctx = lsvc._context(session, vid)
        try:
            lsvc.check_layout_free(session, family, ctx, change_id)
        except WorkflowError:
            continue
        a = lsvc.author(ds, family, rules, ctx, on)
        if a.rendered is not None:
            sizes.append((a.rendered.layout.font_size, vid))
    if not sizes:
        return None
    size, vid = min(sizes)
    return vid, size, len(variants) - 1


# ---- after the person picked a layout: drafts, checker, audit ----


def _draft_and_check(
    session: Session,
    ds: Dataset,
    store: LocalArtifactStore,
    user: m.User,
    row: m.AgentRun,
    option: int | None,
) -> dict[str, Any]:
    assert row.change_id is not None
    row.revisions_json = _draft(session, ds, store, user, row, option)
    session.commit()
    verdicts: Counter[str] = Counter()
    problems: list[str] = []
    for rev_id in row.revisions_json:
        rev = session.get(m.LabelRevision, rev_id)
        assert rev is not None
        if rev.artifact_hash is None:
            verdicts["BLOCKED"] += 1
            problems.append(f"{rev.variant_id}: {rev.blocked_reason}")
            continue
        if rev.status not in lsvc.VERIFIABLE:  # signed while this run was interrupted
            run = gov._latest_run(session, rev_id)
            verdicts[run.verdict if run else "BLOCKED"] += 1
            continue
        report = lsvc.verify_revision(session, ds, store, rev_id, user.id)
        verdicts[report["verdict"]] += 1
        problems += [
            f"{rev.variant_id}: {f['message']}"
            for f in report["findings"]
            if f["severity"] == "blocking"
        ]
    total, blocked = len(row.revisions_json), verdicts["BLOCKED"]
    checker = _step(
        "checker",
        "Fixed checks on the finished files, no AI",
        "STOPPED" if blocked else "PASSED",
        f"{total - blocked} of {total} labels have no blocking problem",
        [f"{total} drafted label files", "Today's rules, facts and approved phrases"],
        [
            f"Passed the selected checks: {verdicts['SELECTED_CHECKS_PASSED']}",
            f"Points for a person to look at: {verdicts['REVIEW_REQUIRED']}",
            f"Blocked: {blocked}",
            *problems[:10],
        ],
    )
    stage = "STOPPED" if blocked else "WAITING_SIGNATURES"
    _save(session, row, user, stage, *_chosen(session, row), checker)
    _save(session, row, user, stage, _audit(session, row))
    return view(session, row)


def _draft(
    session: Session,
    ds: Dataset,
    store: LocalArtifactStore,
    user: m.User,
    row: m.AgentRun,
    option: int | None,
) -> list[str]:
    """Drafts each affected label once: labels this change already has (an interrupted run) stay."""
    assert row.change_id is not None
    have = {
        r.variant_id: r
        for r in session.scalars(
            select(m.LabelRevision)
            .where(
                m.LabelRevision.change_request_id == row.change_id,
                m.LabelRevision.sandbox.is_(False),
            )
            .order_by(m.LabelRevision.created_at, m.LabelRevision.id)
        )
    }
    picked = row.layout_suggestion_id
    if picked is not None:
        s = layout_suggestions.get(session, picked)
        if s.used_revision_id is None:
            if option is None:
                raise WorkflowError(422, "LAYOUT_NEEDED", "pick a layout option first")
            chosen = layout_suggestions.check_use(
                session, picked, option, s.variant_id, row.change_id
            )
            old = have.get(s.variant_id)
            if old is not None and old.artifact_hash == chosen.artifact_hash:
                rev_id = old.id
            else:
                (first,) = lsvc.draft(
                    session, ds, store, [s.variant_id], row.change_id, user.id, chosen
                )
                rev_id = first["revision_id"]
            layout_suggestions.mark_used(session, user, picked, option, rev_id)
            s = layout_suggestions.get(session, picked)
        assert s.used_revision_id is not None
        picked_rev = session.get(m.LabelRevision, s.used_revision_id)
        assert picked_rev is not None
        have[s.variant_id] = picked_rev
    variants = lsvc.impacted_variants(session, row.change_id)
    missing = [v for v in variants if v not in have]
    ids = {v: r.id for v, r in have.items()}
    if missing:
        new = lsvc.draft(session, ds, store, missing, row.change_id, user.id)
        ids |= {r["variant_id"]: r["revision_id"] for r in new}
    return [ids[v] for v in variants]


def _chosen(session: Session, row: m.AgentRun) -> list[dict[str, Any]]:
    """The designer step, now that the person picked one of its layouts."""
    if row.layout_suggestion_id is None:
        return []
    s = layout_suggestions.get(session, row.layout_suggestion_id)
    name = next(o["name"] for o in s.result_json["options"] if o["no"] == s.used_option)
    step = next(x for x in row.steps_json if x["agent"] == "designer")
    return [{**step, "result": "PASSED", "summary": f"The engineer chose “{name}”"}]


def _audit(session: Session, row: m.AgentRun) -> dict[str, Any]:
    refs = [
        f"agent-run:{row.id}",
        f"change-prompt:{row.change_prompt_id}",
        f"change:{row.change_id}",
        f"layout-suggestion:{row.layout_suggestion_id}",
        *(f"revision:{r}" for r in row.revisions_json),
    ]
    events = ledger.events_for(session, refs)
    chain = ledger.verify(session)
    return _step(
        "audit",
        "Hash-chained audit ledger, no AI",
        "PASSED" if chain.ok else "STOPPED",
        f"{len(events)} events of this run are recorded; the audit chain is "
        f"{'intact' if chain.ok else 'BROKEN'}",
        ["The events of this run, its change, its layout choice and its labels"],
        [f"{n} x {kind}" for kind, n in sorted(Counter(e["event_type"] for e in events).items())],
    )


def proceed(
    session: Session,
    ds: Dataset,
    settings: Settings,
    store: LocalArtifactStore,
    user: m.User,
    run_id: str,
    stage: str,
    option: int | None,
) -> dict[str, Any]:
    """The person's click. `stage` is the one they saw, so an old page cannot skip a step."""
    row = get(session, run_id)
    if row.stage != stage or stage not in WAITING:
        raise WorkflowError(
            409, "WRONG_STAGE", f"this run is at {row.stage}: reload it", {"stage": row.stage}
        )
    if stage == "WAITING_WORDING":
        return _impact_and_wording(session, ds, settings, user, row)
    cr = session.get(m.ChangeRequest, row.change_id)
    assert cr is not None
    pds = product_dataset(ds, cr.product_id)
    if stage == "WAITING_CONFIRM":
        return _confirm(session, pds, settings, store, user, row)
    return _draft_and_check(session, pds, store, user, row, option)
