"""Change forecast for the labels in effect (FR-80, ADR-050). Read-only: nothing is recorded."""

from datetime import UTC, datetime
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from labeltwin.compiler.forecast import Row, forecast
from labeltwin.rules.loader import Dataset, DatasetError, load_proposed_rule, proposed_rule_files
from labeltwin.rules.schema import Rule
from labeltwin_api.db import models as m
from labeltwin_api.deps import product_dataset
from labeltwin_api.services.base_state import starting_state
from labeltwin_api.services.changes import check_in_sync, missing_wording
from labeltwin_api.services.workflow import WorkflowError

NOTICE = (
    "Calculated with the rules that check the labels today, against the labels in effect. It says "
    "what would happen if the change came, not how likely the change is. No machine learning, no "
    "probability. Nothing is changed or recorded."
)


def _row(row: Row, ds: Dataset) -> dict[str, Any]:
    return {
        "id": row.id,
        "kind": row.kind,
        "title": row.title,
        "rules": list(row.rules),
        "market": row.market,
        "citations": list(row.citations),
        "change": row.change,
        "fails": row.count("FAILS"),
        "review": row.count("REVIEW"),
        "same": row.count("SAME"),
        "cells": {vid: c.as_dict() for vid, c in row.cells.items() if c.state != "SAME"},
        "missing_wording": missing_wording(row.report, ds) if row.report else [],
    }


def run(session: Session, ds: Dataset, product: str) -> dict[str, Any]:
    products = list(session.scalars(select(m.Product.id).order_by(m.Product.id)))
    if product not in products:
        raise WorkflowError(404, "NOT_FOUND", f"product {product!r} not found")
    pds = product_dataset(ds, product)
    if problems := check_in_sync(session, pds):
        raise WorkflowError(409, "DATASET_OUT_OF_SYNC", problems[0])
    today = datetime.now(UTC).date()
    proposed: list[tuple[str, Rule]] = []
    skipped: list[tuple[str, str]] = []
    for name in proposed_rule_files():
        try:
            proposed.append((name, load_proposed_rule(name)))
        except DatasetError as exc:
            skipped.append((name, str(exc)))
    state = starting_state(session, pds, product, today)
    result = forecast(pds, state.point, state.labels, proposed, today)
    return {
        "as_of": today.isoformat(),
        "product": product,
        "products": products,
        "labels": [
            {"variant_id": vid, **state.labels[vid].variant.as_dict()} for vid in result.today
        ],
        "today": {vid: c.as_dict() for vid, c in result.today.items() if c.state != "SAME"},
        "rows": [_row(r, pds) for r in result.rows],
        "skipped": [{"title": t, "reason": why} for t, why in (*skipped, *result.skipped)],
        "notice": NOTICE,
    }
