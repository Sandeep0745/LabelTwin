"""Shared FastAPI dependencies."""

from dataclasses import replace
from functools import lru_cache
from pathlib import Path
from typing import Annotated

from fastapi import Depends, Request
from sqlalchemy.orm import Session

from labeltwin.ai.corpus import Document, Task, load_corpus, load_tasks
from labeltwin.domain.catalog import BaselineLabels, ProductFamily
from labeltwin.rules.loader import Dataset, load_dataset, load_yaml
from labeltwin_api.config import REPO_ROOT, get_settings
from labeltwin_api.db import get_session
from labeltwin_api.db import models as m
from labeltwin_api.storage import LocalArtifactStore


@lru_cache
def get_dataset() -> Dataset:
    """The validated data files, loaded once per process. Restart the API after `dev.py seed`.
    The change service checks the DB still matches these files before simulating."""
    return load_dataset()


@lru_cache
def get_store() -> LocalArtifactStore:
    """Content-addressed store under ARTIFACT_DIR/store (relative paths resolve to the repo)."""
    base = Path(get_settings().artifact_dir)
    return LocalArtifactStore((base if base.is_absolute() else REPO_ROOT / base) / "store")


@lru_cache
def get_ai_corpus() -> dict[str, Document]:
    """AODCL curated corpus, re-hashed from the saved snapshots (Phase 6)."""
    return load_corpus()


@lru_cache
def get_ai_tasks() -> dict[str, Task]:
    """Engineering tasks plus blinded cases with a recorded live response (ADR-023)."""
    from labeltwin_api.ai_recorded import recorded_tasks

    return {**load_tasks(), **recorded_tasks()}


def product_dataset(ds: Dataset, product_id: str) -> Dataset:
    if product_id == ds.family.product_id or product_id != "WR-83":
        return ds
    return replace(
        ds,
        family=ProductFamily.model_validate(load_yaml(ds.root / "synthetic_products/wr-83.yaml")),
        baseline=BaselineLabels.model_validate(load_yaml(ds.root / "baseline_labels/wr-83.yaml")),
    )


def variant_dataset(ds: Dataset, session: Session, variant_id: str) -> Dataset:
    variant = session.get(m.LabelVariant, variant_id)
    sku = session.get(m.Sku, variant.sku_id) if variant else None
    return product_dataset(ds, sku.product_id) if sku else ds


def library_dataset(
    ds: Annotated[Dataset, Depends(get_dataset)],
    session: Annotated[Session, Depends(get_session)],
) -> Dataset:
    """The data files plus in-app phrase wording that people adopted or approved (FR-64,
    ADR-034). Every route that drafts, verifies, gates or checks labels uses this, so an adopted
    DRAFT blocks labels everywhere and an approval takes effect everywhere at once."""
    from labeltwin_api.services.phrase_drafts import with_overlay

    return with_overlay(session, ds)


def workflow_dataset(
    request: Request,
    ds: Annotated[Dataset, Depends(library_dataset)],
    session: Annotated[Session, Depends(get_session)],
) -> Dataset:
    if change_id := request.path_params.get("change_id"):
        change = session.get(m.ChangeRequest, change_id)
        return product_dataset(ds, change.product_id) if change else ds
    if rev_id := request.path_params.get("rev_id"):
        revision = session.get(m.LabelRevision, rev_id)
        if revision:
            return variant_dataset(ds, session, revision.variant_id)
    return ds
