"""Judge-mode fault injection (system_design.md §6; requirement M-8; FR-72).

The server copies a revision into a `sandbox=true` revision, applies ONE bounded fault (the same
code as the benchmark mutation injector), verifies the result and asks the release gate. Sandbox
revisions can never be signed or released, and a demo reset deletes them.
"""

import secrets
from typing import Any, Literal

from sqlalchemy.orm import Session

from labeltwin.compiler.changes import apply_change
from labeltwin.compiler.model import RuleSet, VariantContext
from labeltwin.domain.gs1 import is_valid_gtin14
from labeltwin.evaluation import mutations as M
from labeltwin.governance.gate import release_allowed
from labeltwin.rules.loader import Dataset
from labeltwin.verification.verify import verify_label
from labeltwin_api.db import models as m
from labeltwin_api.services import governance as gov
from labeltwin_api.services import labels as lsvc
from labeltwin_api.services.ledger import append
from labeltwin_api.services.workflow import WorkflowError
from labeltwin_api.storage import LocalArtifactStore

Fault = Literal[
    "CORRUPT_GTIN",
    "WRONG_DI",
    "DROP_PI",
    "PLAIN_DATAMATRIX",
    "REMOVE_PHRASE",
    "SWAP_FILE",
    "UNKNOWN_FACT",
    "CONFLICT_FACT",
    "WRONG_SYMBOL_IMAGE",
]
FAULTS: tuple[str, ...] = Fault.__args__  # type: ignore[attr-defined]


def inject(
    session: Session,
    ds: Dataset,
    store: LocalArtifactStore,
    user: m.User,
    rev_id: str,
    fault: str,
    value: str | None,
) -> dict[str, Any]:
    src = lsvc._revision(session, rev_id)
    if src.sandbox or not src.artifact_hash:
        raise WorkflowError(422, "BAD_SOURCE", "inject into a rendered, non-sandbox revision")
    family, rules, on = lsvc._inputs(ds, session, src.change_request_id)
    ctx = lsvc._context(session, src.variant_id)
    a = lsvc.author(ds, family, rules, ctx, on, lsvc.layout_of(src))
    if a.rendered is None:
        raise WorkflowError(422, "BAD_SOURCE", f"source cannot be re-derived: {a.blocked_reason}")
    original = store.get(src.artifact_hash, "pdf")
    hri = next(s.text for s in a.plan.slots if s.kind == "barcode")
    expected_hash: str | None = None
    plan, layout, compiled, facts = a.plan, a.rendered.layout, a.compiled, a.facts
    phrase_keys = [s.element_key for s in a.plan.slots if s.kind == "phrase"]

    if fault == "CORRUPT_GTIN":
        pdf = M.corrupt_gtin(original, layout, hri)
    elif fault == "WRONG_DI":
        if value is None or not (len(value) == 14 and value.isdigit() and is_valid_gtin14(value)):
            raise WorkflowError(422, "BAD_VALUE", "WRONG_DI needs a valid 14-digit GTIN")
        pdf = M.wrong_di(original, layout, hri, value)
    elif fault == "DROP_PI":
        pdf = M.drop_pi(original, layout, hri)
    elif fault == "PLAIN_DATAMATRIX":
        pdf = M.plain_datamatrix(original, layout, hri)
    elif fault == "REMOVE_PHRASE":
        key = value or (phrase_keys[0] if phrase_keys else None)
        if key not in phrase_keys:
            raise WorkflowError(
                422, "BAD_VALUE", "choose a phrase element", {"choices": phrase_keys}
            )
        pdf = M.remove_element(original, layout, key)
    elif fault == "SWAP_FILE":
        other = next(
            (
                c
                for c in (VariantContext(**d) for d in family.variant_contexts())
                if c.sku != ctx.sku
                and (c.pack_level, c.market, c.language)
                == (ctx.pack_level, ctx.market, ctx.language)
            ),
            None,
        )
        if other is None:
            raise WorkflowError(422, "BAD_SOURCE", "no comparable variant to swap with")
        swapped = lsvc.author(ds, family, rules, other, on).rendered
        assert swapped is not None
        pdf, expected_hash = swapped.pdf, src.artifact_hash
    elif fault == "WRONG_SYMBOL_IMAGE":
        # Another symbol's picture in the first symbol box; the caption stays as approved.
        slot = next((s for s in a.plan.slots if s.kind == "symbol" and s.symbol_key), None)
        if slot is None:
            raise WorkflowError(422, "BAD_SOURCE", "this label has no symbol")
        choices = sorted(s.key for s in ds.library.symbols if s.key != slot.symbol_key)
        swap_to = value or choices[0]
        if swap_to not in choices:
            raise WorkflowError(422, "BAD_VALUE", "choose another symbol", {"choices": choices})
        pdf = M.wrong_symbol_image(original, layout, slot.element_key, swap_to)
    elif fault in {"UNKNOWN_FACT", "CONFLICT_FACT"}:
        fact_keys = sorted({k for ob in a.compiled.obligations.values() for k in ob.fact_keys})
        if fault == "UNKNOWN_FACT":
            key = value or (fact_keys[0] if fact_keys else "")
            if key not in fact_keys:
                raise WorkflowError(422, "BAD_VALUE", "choose a fact", {"choices": fact_keys})
            change = M.unknown_fact(key, ctx.sku)
        else:
            change = M.conflict_fact(ctx.sku)
        bad_family, _ = apply_change(family, list(rules.rules), ds.baseline.revision, change)
        b = lsvc.author(ds, bad_family, RuleSet.active(list(rules.rules)), ctx, on)
        compiled, facts, plan = b.compiled, b.facts, b.plan
        if b.rendered is None:
            pdf = original
        else:
            pdf, layout = b.rendered.pdf, b.rendered.layout
    else:
        raise WorkflowError(422, "BAD_FAULT", f"fault must be one of {list(FAULTS)}")

    pdf_ref = store.put(pdf, "pdf")
    sbx = m.LabelRevision(
        id=f"rev-sbx-{secrets.token_hex(5)}",
        variant_id=src.variant_id,
        revision=f"sbx-{secrets.token_hex(4)}",
        source=src.source,
        status="AUTHORING",
        artifact_uri=f"store:{pdf_ref}.pdf",
        artifact_hash=pdf_ref,
        preview_hash=src.preview_hash,
        product_snapshot_hash=compiled.facts_hash,
        facts_hash=compiled.facts_hash,
        ruleset_hash=compiled.ruleset_hash,
        phrase_hash=src.phrase_hash,
        renderer_version=src.renderer_version,
        template_hash=src.template_hash,
        font_size=src.font_size,
        layout_json=src.layout_json,
        change_request_id=src.change_request_id,
        content_hash=src.content_hash,
        sandbox=True,
    )
    session.add(sbx)
    session.flush()
    for e in src.elements:
        session.add(
            m.LabelElementRow(
                id=f"{sbx.id}:{e.stable_key}",
                revision_id=sbx.id,
                stable_key=e.stable_key,
                element_type=e.element_type,
                value_json=e.value_json,
                bbox_json=e.bbox_json,
                linked_fact_keys_json=e.linked_fact_keys_json,
                justification_json=e.justification_json,
                approved_exception_id=e.approved_exception_id,
            )
        )
    append(
        session,
        f"revision:{sbx.id}",
        user.id,
        "SANDBOX_INJECTED",
        {"source_revision": src.id, "fault": fault, "value": value},
    )
    report = verify_label(
        pdf,
        plan,
        layout,
        compiled,
        facts,
        lsvc.PRODUCTION,
        expected_artifact_hash=expected_hash or pdf_ref,
        known_symbols=[s.key for s in ds.library.symbols],
    )
    authored = lsvc.Authored(ctx, compiled, facts, plan, None, None)
    lsvc._record_run(session, sbx, report, authored, user.id)  # commits
    snap = gov.gate_snapshot(session, ds, store, sbx)
    gate_result = release_allowed(snap)
    return {
        "sandbox_revision_id": sbx.id,
        "source_revision_id": src.id,
        "fault": fault,
        "status": sbx.status,
        "verdict": report.verdict,
        "blocking": [f.as_dict() for f in report.blocking()],
        "decoded": report.decoded,
        "gate": gate_result.as_dict(),
        "note": "Sandbox copy: it can never be signed or released, and a demo reset deletes it.",
    }
