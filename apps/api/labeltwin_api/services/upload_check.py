"""Compliance check of an uploaded label: PDF (FR-45, ADR-029) or picture (FR-79, ADR-049).
Advisory only.

What is required comes from the variant's compiled obligations, today or as of a change
(ADR-021 starting point), resolved to wording by the same slot planner as drafting. The file is
never stored and the result cannot sign, approve or release anything; one ledger event records
the file's hash, the variant, the change and the outcome.
"""

import base64
import binascii
from dataclasses import dataclass, replace
from datetime import date
from typing import Any

from sqlalchemy.orm import Session

from labeltwin.authoring.render import LayoutBlocked, RenderedLabel, render_label
from labeltwin.authoring.slots import (
    DEMO_PRODUCTION,
    ProductionData,
    SlotPlan,
    plan_variant,
    resolve_slots,
)
from labeltwin.compiler.model import CompiledSet, RuleSet, VariantContext
from labeltwin.compiler.simulate import compile_variant
from labeltwin.domain.catalog import ProductFamily
from labeltwin.domain.gs1 import GS1Error
from labeltwin.rules.loader import Dataset
from labeltwin.verification.picture import is_picture
from labeltwin.verification.picture_check import check_picture, show_pdf
from labeltwin.verification.upload_check import UploadError, check_upload
from labeltwin_api.db import models as m
from labeltwin_api.deps import variant_dataset
from labeltwin_api.services import ledger
from labeltwin_api.services.labels import _context, _inputs, _scope, gap_findings
from labeltwin_api.services.workflow import WorkflowError

MAX_UPLOAD_BYTES = 8 * 1024 * 1024
ENTITY = "upload-check:"
NOTICE = (
    "Advisory check of an uploaded file: selected checks only, not a compliance determination. "
    "Text is matched in the PDF's text layer, or read by OCR (English model) when there is none; "
    "OCR can confirm text but never proves it missing. Only this project's own symbol drawings are "
    "recognised. On outside artwork, presence is checked, not position."
)
PICTURE_NOTICE = (
    "Advisory check of a picture: selected checks only, not a compliance determination. "
    "The barcode is decoded; text is read by OCR (English model); text and symbols are "
    "compared with the required artwork as pictures. "
    "A picture never passes by itself: a person confirms it."
)


def decode_upload(file_b64: str) -> bytes:
    try:
        data = base64.b64decode(file_b64, validate=True)
    except (binascii.Error, ValueError) as exc:
        raise WorkflowError(422, "BAD_FILE", "file_b64 is not valid base64") from exc
    if not data or len(data) > MAX_UPLOAD_BYTES:
        raise WorkflowError(422, "BAD_FILE", f"the file must be 1 byte to {MAX_UPLOAD_BYTES} bytes")
    return data


def decode_label_file(file_b64: str) -> bytes:
    """A PDF or a picture."""
    data = decode_upload(file_b64)
    if not is_picture(data) and data.lstrip()[:5] != b"%PDF-":
        raise WorkflowError(422, "BAD_FILE", "the file is not a readable PDF, PNG or JPG")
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
    family: ProductFamily
    rules: RuleSet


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
    return Required(
        scoped,
        ctx,
        on,
        compiled,
        facts,
        plan_variant(scoped, family, compiled, facts),
        family,
        rules,
    )


@dataclass(frozen=True)
class _PrintedRun(ProductionData):
    """The lot and use-by date that an uploaded label carries in its barcode."""

    expires: date | None = None

    def expiry(self, shelf_life_months: int) -> date:
        return self.expires or super().expiry(shelf_life_months)


def required_artwork(
    req: Required, lot: str | None = None, expires: date | None = None
) -> RenderedLabel | None:
    """The label as it is required, with this lot and use-by date; None if it cannot be drawn."""
    ctx, template = req.context, req.dataset.templates[req.context.pack_level]
    sku = req.family.sku(ctx.sku)
    plan = resolve_slots(
        req.compiled,
        req.facts,
        req.dataset.library,
        sku.catalog_no,
        template.slot_order,
        _PrintedRun(lot or DEMO_PRODUCTION.lot, expires=expires),
        req.family.header_template,
    )
    if plan.issues:
        return None
    key = _scope(ctx)
    try:
        return render_label(
            plan,
            template,
            key in sku.prominent_headers,
            5 if key in sku.enlarged_header_scopes else 3,
        )
    except (LayoutBlocked, GS1Error):
        return None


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
    data = decode_label_file(file_b64)
    req = required_content(session, ds, variant_id, change_id)
    picture = is_picture(data)
    options: dict[str, Any] = {
        "lot": lot,
        "expiry": expiry,
        "known_symbols": [s.key for s in req.dataset.library.symbols],
        "library": req.dataset.library,
    }

    def draw(lot: str | None, expires: date | None) -> RenderedLabel | None:
        return required_artwork(req, lot, expires)

    try:
        if picture:
            report, shown = check_picture(data, req.plan, req.compiled, req.facts, draw, **options)
        else:
            report = check_upload(data, req.plan, req.compiled, req.facts, **options)
            shown = show_pdf(data, draw)
    except UploadError as exc:
        raise WorkflowError(422, "BAD_FILE", str(exc)) from exc
    gaps = gap_findings(req.dataset, req.family, req.rules, req.context, req.on)
    report = replace(report, findings=report.findings + gaps)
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
            "file_kind": "picture" if picture else "pdf",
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
        "file_kind": "picture" if picture else "pdf",
        "page_png_b64": base64.b64encode(shown.page_png).decode(),
        "marks": [{"element_key": k.element_key, "box": list(k.box)} for k in shown.marks],
        "notice": PICTURE_NOTICE if picture else NOTICE,
    }
