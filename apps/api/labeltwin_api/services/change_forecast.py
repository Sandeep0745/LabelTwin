"""Paired predictive draws for a five-to-six SKU change on actual Studio proofs."""

import json
from itertools import permutations
from typing import Any, Literal

import numpy as np
import pymupdf
from numpy.typing import NDArray
from pydantic import BaseModel, Field

from labeltwin.domain.hashing import content_hash
from labeltwin.domain.perception import Artwork, DatasetSplit, ModelArtifact
from labeltwin.domain.perception_risk import PairForecast, ShelfChange
from labeltwin.evaluation.artwork_features import VERSION, Measurement, compare, extract
from labeltwin.evaluation.choice_model import COLUMNS, MODEL, pair_vector
from labeltwin_api.storage import LocalArtifactStore


class CandidateRequest(BaseModel):
    model: dict[str, Any]
    layout: dict[str, str] = Field(min_length=6, max_length=6)
    lighting: Literal["bright", "dim", "glare"] = "bright"


def candidate(
    report: dict[str, Any],
    proposal: dict[str, Any],
    store: LocalArtifactStore,
    request: CandidateRequest,
    cached_measurements: dict[tuple[str, str], Measurement] | None = None,
) -> dict[str, Any]:
    saved = request.model
    manifest = ModelArtifact.model_validate(saved["manifest"])
    params = saved["parameters"]
    if (
        saved["status"] != "FITTED"
        or manifest.model_version != MODEL
        or manifest.extractor_version != VERSION
        or params["columns"] != COLUMNS
        or params["renderer"] != pymupdf.VersionBind
        or manifest.digest() != saved["model_hash"]
        or DatasetSplit.model_validate_json(json.dumps(saved["split"])).digest()
        != manifest.dataset_split_hash
        or content_hash(params) != manifest.parameters_hash
    ):
        raise ValueError("incompatible fitted model")
    base = {s["proof"]["sku"]: s["proof"] for s in proposal["siblings"]}
    new = proposal["candidate"]
    if len(base) != 5 or set(request.layout) != set(base) | {new["sku"]}:
        raise ValueError("expected five released siblings and one new SKU")
    gauges = {s: p["french_size"] for s, p in (base | {new["sku"]: new}).items()}
    scope = content_hash(
        [
            report["proposal_id"],
            saved["model_hash"],
            request.lighting,
            {s: p["pdf_hash"] for s, p in base.items()},
        ]
    )
    rng = np.random.default_rng(42004)
    n = len(COLUMNS)
    draws = rng.multivariate_normal(
        np.asarray(params["mean"])[:n],
        np.asarray(params["covariance"])[:n, :n],
        2048,
        method="cholesky",
    )
    # Integrate one unseen participant and one unseen family intercept per paired draw.
    effect = rng.normal(size=2048) + rng.normal(size=2048)

    def shelf(
        proofs: dict[str, dict[str, Any]],
    ) -> tuple[list[Artwork], dict[tuple[str, str], tuple[NDArray[np.float64], float]]]:
        arts = [Artwork(**{k: proofs[s][k] for k in Artwork.model_fields}) for s in sorted(proofs)]
        items = []
        for art in arts:
            key = (art.sku, art.pdf_hash)
            if cached_measurements is None or key not in cached_measurements:
                measured = extract(
                    store.get(art.pdf_hash, "pdf"), art, scope, f"{gauges[art.sku]} Fr"
                )
                if cached_measurements is not None:
                    cached_measurements[key] = measured
            else:
                measured = cached_measurements[key]
            items.append(measured)
        pairs = {frozenset((r["left_hash"], r["right_hash"])): r for r in compare(items)}
        values = {}
        for i, a in enumerate(arts):
            x = np.zeros((len(arts), n))
            for j in range(len(arts)):
                if i == j:
                    continue
                left, right = items[i][0], items[j][0]
                r = pairs[frozenset((left.digest(), right.digest()))]
                x[j] = pair_vector(r, left, right, request.lighting)
            logits = draws @ x.T + effect[:, None] * x[:, 0]
            prob = np.exp(logits - logits.max(axis=1, keepdims=True))
            prob /= prob.sum(axis=1, keepdims=True)
            centered = x[:, 1:] - params["support_mean"]
            dist = np.sqrt(
                np.maximum(
                    0, np.einsum("ij,jk,ik->i", centered, params["support_precision"], centered)
                )
            )
            for j, b in enumerate(arts):
                if i != j:
                    values[a.sku, b.sku] = (prob[:, j], float(dist[j]))
        return arts, values

    selected = {s: report["proofs"][key] for s, key in request.layout.items()}
    if any(p["sku"] != s or p["blocking"] for s, p in selected.items()):
        raise ValueError("invalid candidate artwork")
    _, before = shelf({s: dict(p, variant_id=selected[s]["variant_id"]) for s, p in base.items()})
    arts, after = shelf(selected)
    forecasts = []
    for a, b in permutations(arts, 2):
        key = a.sku, b.sku
        prob, distance = after[key]
        prior = before.get(key)
        change = dict(
            proposal_id=report["proposal_id"],
            before_artwork={s: p["pdf_hash"] for s, p in base.items()},
            before_mean=float(prior[0].mean()) if prior else None,
            paired_increase_lower=float(np.sort(prob - prior[0])[int(0.1 * len(prob))])
            if prior
            else None,
        )
        forecast = PairForecast(
            schema_version="1",
            family_hash=scope,
            pair=(a, b),
            shelf=tuple(arts),
            participant="population-predictive",
            trial=report["proposal_id"],
            condition="variantsafe",
            lighting=request.lighting,
            origin=params["origin"],
            model_hash=manifest.digest(),
            mean=float(prob.mean()),
            q05=float(np.quantile(prob, 0.05)),
            q95=float(np.quantile(prob, 0.95)),
            support_distance=max(distance, prior[1] if prior else distance)
            if request.lighting in params["training_lighting"]
            else None,
            change=ShelfChange.model_validate(change),
        )
        forecasts.append(forecast.model_dump(mode="json"))
    return dict(risk_family_hash=scope, layout=request.layout, forecasts=forecasts)
