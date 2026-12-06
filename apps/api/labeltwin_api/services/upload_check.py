"""Compliance check of an uploaded label PDF (FR-45, ADR-029). Advisory only.

What is required comes from the variant's compiled obligations, today or as of a change
(ADR-021 starting point), resolved to wording by the same slot planner as drafting. The file is
never stored and the result cannot sign, approve or release anything; one ledger event records
the file's hash, the variant, the change and the outcome.
"""

import base64
import binascii
from dataclasses import dataclass
from datetime import date
from typing import Any

from sqlalchemy.orm import Session

from labeltwin.authoring.slots import SlotPlan, plan_variant
from labeltwin.compiler.model import CompiledSet, VariantContext
from labeltwin.compiler.simulate import compile_variant
from labeltwin.rules.loader import Dataset
from labeltwin.verification.upload_check import UploadError, check_upload
from labeltwin_api.db import models as m
from labeltwin_api.deps import variant_dataset
from labeltwin_api.services import ledger
from labeltwin_api.services.labels import _context, _inputs
from labeltwin_api.services.workflow import WorkflowError

MAX_UPLOAD_BYTES = 8 * 1024 * 1024
ENTITY = "upload-check:"
NOTICE = (
    "Advisory check of an uploaded file: selected checks only, not a compliance determination. "
    "Text is matched in the PDF's text layer (no OCR); symbol pictures are read only for this "
    "project's schematic placeholders; on outside artwork, presence is checked, not position."
)


def decode_upload(file_b64: str) -> bytes:
    try:
        data = base64.b64decode(file_b64, validate=True)
    except (binascii.Error, ValueError) as exc:
        raise WorkflowError(422, "BAD_FILE", "file_b64 is not valid base64") from exc
    if not data or len(data) > MAX_UPLOAD_BYTES:
        raise WorkflowError(422, "BAD_FILE", f"the PDF must be 1 byte to {MAX_UPLOAD_BYTES} bytes")
    return data


@dataclass(frozen=True)
class Required:
    """What a variant requires (today, or as of a change), planned like drafting."""

    dataset: Dataset
    context: VariantContext
    on: date
    compiled: CompiledSet
    facts: dict[str, Any]
    plan: SlotPlan


def required_content(
    session: Session, ds: Dataset, variant_id: str, change_id: str | None
) -> Required:
    ctx = _context(session, variant_id)  # 404 if the variant does not exist
    scoped = variant_dataset(ds, session, variant_id)
    if change_id is not None:
        change = session.get(m.ChangeRequest, change_id)
        if change is None:
            raise WorkflowError(404, "NOT_FOUND", f"change {change_id!r} not found")
        if change.product_id != scoped.family.product_id:
            raise WorkflowError(
                422, "CHANGE_INVALID", "the change is for another product than this variant"
            )
    family, rules, on = _inputs(scoped, session, change_id)
    compiled = compile_variant(family, scoped.baseline.revision, ctx, rules, on)
    facts = family.fact_view(ctx.sku, scoped.baseline.revision, ctx.pack_level)
    return Required(scoped, ctx, on, compiled, facts, plan_variant(scoped, family, compiled, facts))


def check(
    session: Session,
    ds: Dataset,
    user: m.User,
    variant_id: str,
    file_b64: str,
    change_id: str | None = None,
    lot: str | None = None,
    expiry: date | None = None,
) -> dict[str, Any]:
    data = decode_upload(file_b64)
    req = required_content(session, ds, variant_id, change_id)
    try:
        report = check_upload(
            data,
            req.plan,
            req.compiled,
            req.facts,
            lot=lot,
            expiry=expiry,
            known_symbols=[s.key for s in req.dataset.library.symbols],
            library=req.dataset.library,
        )
    except UploadError as exc:
        raise WorkflowError(422, "BAD_FILE", str(exc)) from exc
    result = report.as_dict()
    ledger.append(
        session,
        f"{ENTITY}{variant_id}",
        user.id,
        "UPLOAD_CHECKED",
        {
            "file_sha256": report.file_sha256,
            "variant_id": variant_id,
            "change_id": change_id,
            "requirements_as_of": req.on.isoformat(),
            "ruleset_hash": req.compiled.ruleset_hash,
            "facts_hash": req.compiled.facts_hash,
            "verdict": report.verdict,
            "checker_version": report.checker_version,
            "finding_codes": sorted({f["check_id"] for f in result["findings"]}),
            "lot_supplied": lot is not None,
            "expiry_supplied": expiry is not None,
        },
    )
    session.commit()
    return {
        "variant_id": variant_id,
        "change_id": change_id,
        "requirements_as_of": req.on.isoformat(),
        "context": {
            "sku": req.context.sku,
            "pack_level": req.context.pack_level,
            "market": req.context.market,
            "language": req.context.language,
        },
        **result,
        "notice": NOTICE,
    }
