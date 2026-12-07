"""Propose a synthetic catheter SKU and compare its printed identity with current pouch proofs."""

import re
from datetime import UTC, date, datetime
from typing import Any, Literal
from uuid import uuid4

import pymupdf
from pydantic import BaseModel, ConfigDict
from sqlalchemy import select
from sqlalchemy.orm import Session

from labeltwin.compiler.model import RuleSet, VariantContext
from labeltwin.domain.catalog import GS1_EXAMPLE_PREFIX, PACK_FACTS, ProductFamily, SkuSpec
from labeltwin.domain.enums import LabelRevisionSource
from labeltwin.domain.gs1 import gtin_check_digit
from labeltwin.rules.loader import Dataset
from labeltwin_api.db import models as m
from labeltwin_api.services import ledger
from labeltwin_api.services.base_state import starting_state
from labeltwin_api.services.labels import author
from labeltwin_api.storage import LocalArtifactStore

EVENT = "SIBLING_IMPACT_PROPOSED"
IDENTITY = re.compile(r"(\d+) Fr\s*·\s*(\d+) cm\s*·\s*(\d+)-lumen")


class PouchProposal(BaseModel):
    model_config = ConfigDict(extra="forbid")
    french_size: Literal[8, 9, 10]
    length_cm: Literal[15, 20]
    lumen_count: Literal[1, 3]


def proposed_family(family: ProductFamily, change: PouchProposal, revision: str) -> ProductFamily:
    donor = family.sku(f"CVC-7020-{change.length_cm}-{change.lumen_count}L")
    identity = f"CVC-7020-{change.french_size}F-{change.length_cm}-{change.lumen_count}L"
    facts = family.fact_view(donor.id, revision, "unit")
    # Pack facts come from the pack level, operator facts from the family: neither is a SKU fact.
    sku_facts = {
        k: v for k, v in facts.items() if k not in PACK_FACTS and k not in family.operator_facts
    }
    sku_facts.update(change.model_dump())
    snapshot = {"revision": revision, "facts": sku_facts, "effective_at": datetime.now(UTC)}
    packs = []
    for pack in donor.pack_levels:
        indicator = "0" if pack.level.value == "unit" else "1"
        item = f"{change.french_size:02}{change.length_cm}{change.lumen_count}"
        body = f"{indicator}{GS1_EXAMPLE_PREFIX}{item}"
        packs.append({**pack.model_dump(), "gtin": body + str(gtin_check_digit(body))})
    sku = SkuSpec.model_validate(
        dict(id=identity, catalog_no=identity, pack_levels=packs, snapshots=[snapshot])
    )
    return ProductFamily.model_validate({**family.model_dump(), "skus": [*family.skus, sku]})


def header_spans(page: pymupdf.Page) -> list[dict[str, Any]]:
    """Read consecutive identity lines even when centering splits PDF text blocks."""
    spans: list[dict[str, Any]] = []
    for block in page.get_text("dict", flags=0)["blocks"]:  # type: ignore[no-untyped-call]
        for line in block.get("lines", []):
            for span in line["spans"]:
                if spans and (span["font"], span["size"]) != (spans[0]["font"], spans[0]["size"]):
                    return spans
                spans.append(span)
    return spans


def proof(
    ds: Dataset,
    family: ProductFamily,
    ctx: VariantContext,
    rules: RuleSet,
    on: date,
    store: LocalArtifactStore,
    source: str,
    revision: m.LabelRevision | None = None,
) -> dict[str, Any]:
    if revision and revision.artifact_hash:
        pdf_hash = revision.artifact_hash
        pdf = store.get(pdf_hash, "pdf")
    else:
        authored = author(ds, family, rules, ctx, on)
        if authored.rendered is None:
            raise ValueError(f"{ctx.sku}: {authored.blocked_reason}")
        pdf = authored.rendered.pdf
        pdf_hash = store.put(pdf, "pdf")

    with pymupdf.open(stream=pdf, filetype="pdf") as doc:  # type: ignore[no-untyped-call]
        page = doc[0]
        spans = header_spans(page)
        header = " ".join(s["text"] for s in spans)
        match = IDENTITY.search(header)
        if match is None:
            raise ValueError(f"Review required: could not read the identity header on {ctx.sku}")
        matrix = pymupdf.Matrix(2, 2)  # type: ignore[no-untyped-call]
        preview = page.get_pixmap(matrix=matrix).tobytes("png")
        # Grayscale range in the rendered header region (0 = flat, 255 = black on white).
        pixels = page.get_pixmap(matrix=matrix, clip=spans[0]["bbox"], colorspace="gray").samples
    return {
        "sku": ctx.sku,
        "source": source,
        "revision_id": revision.id if revision else None,
        "pdf_hash": pdf_hash,
        "png_hash": store.put(preview, "png"),
        "header": header,
        "french_size": int(match[1]),
        "length_cm": int(match[2]),
        "lumen_count": int(match[3]),
        "font_pt": round(spans[0]["size"], 2),
        "origin": list(spans[0]["origin"]),
        "ink_rgb": spans[0]["color"],
        "contrast_range": max(pixels) - min(pixels),
    }


def compare(
    session: Session, ds: Dataset, store: LocalArtifactStore, change: PouchProposal, actor: str
) -> dict[str, Any]:
    on = datetime.now(UTC).date()
    start = starting_state(session, ds, ds.family.product_id, on)
    family = proposed_family(start.point.family, change, ds.baseline.revision)
    sku = family.skus[-1]
    candidate = proof(
        ds,
        family,
        VariantContext(sku.id, "unit", "US", "en"),
        RuleSet.active(start.point.rules),
        on,
        store,
        "Proposed proof",
    )
    siblings: list[dict[str, Any]] = []
    for existing in start.point.family.skus:
        ctx = VariantContext(existing.id, "unit", "US", "en")
        rev = session.get(m.LabelRevision, start.label_revisions.get(ctx.variant_id, ""))
        if rev is None:
            if existing.variant_scope:
                continue  # Newly introduced, still awaiting its first release.
            raise ValueError(f"Missing baseline revision for {ctx.variant_id}")
        if not rev.artifact_hash and rev.source != LabelRevisionSource.BASELINE:
            raise ValueError(f"The released revision {rev.id} has no PDF")
        source = "Released artwork" if rev.artifact_hash else "Reconstructed revision C proof"
        ref = proof(
            ds,
            ds.family,
            ctx,
            RuleSet.active(ds.rules),
            start.point.family.snapshot(existing.id, ds.baseline.revision).effective_at.date(),
            store,
            source,
            rev,
        )
        matches = [
            label
            for key, label in (
                ("french_size", "gauge"),
                ("length_cm", "length"),
                ("lumen_count", "lumen count"),
            )
            if ref[key] == candidate[key]
        ]
        styling = [
            label
            for key, label in (
                ("font_pt", "type size"),
                ("origin", "position"),
                ("ink_rgb", "ink colour"),
                ("contrast_range", "contrast"),
            )
            if ref[key] == candidate[key]
        ]
        siblings.append({"proof": ref, "matching_fields": matches, "matching_style": styling})
    siblings.sort(
        key=lambda s: (-len(s["matching_fields"]), -len(s["matching_style"]), s["proof"]["sku"])
    )
    pid = str(uuid4())
    result = {
        "proposal_id": pid,
        "product_id": family.product_id,
        "proposed_sku": sku.model_dump(mode="json"),
        "candidate": candidate,
        "siblings": siblings,
        "method": "printed-identity-v1",
    }
    ledger.append(session, f"sku-proposal:{pid}", actor, EVENT, result)
    session.commit()
    return result


def saved(session: Session, pid: str) -> dict[str, Any] | None:
    row = session.scalar(
        select(m.AuditEvent).where(
            m.AuditEvent.entity_ref == f"sku-proposal:{pid}", m.AuditEvent.event_type == EVENT
        )
    )
    return dict(row.canonical_payload_json) if row else None
