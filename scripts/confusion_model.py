"""Fit and replay a hierarchical Bayesian choice model on frozen VariantSafe pick trials."""

import argparse
import json
from collections import Counter
from pathlib import Path

import numpy as np

from labeltwin.domain.hashing import content_hash, storable
from labeltwin.domain.perception import DatasetSplit, Family, Features, ModelArtifact, Observation
from labeltwin.evaluation.artwork_features import VERSION
from labeltwin.evaluation.choice_model import COLUMNS, MODEL, pair_vector


def read(path):
    # Windows PowerShell can redirect JSON as UTF-16.
    return json.loads(path.read_bytes())


def prepare(study, report, *, forecast=False):
    protocol = {k: v for k, v in study.items() if k not in {"sessions", "observations"}}
    run = content_hash(protocol)
    if report["run_id"] != run or report["extractor_version"] != VERSION:
        raise ValueError("feature report does not match frozen protocol or extractor")
    families = {}
    for f in study["families"]:
        fam = Family.model_validate_json(json.dumps(f["family"]))
        if fam.digest() != f["digest"]:
            raise ValueError("family digest mismatch")
        families[f["digest"]] = f
    records = {}
    for r in report["records"]:
        feat = Features.model_validate_json(json.dumps(r["record"]))
        if feat.digest() != r["feature_hash"] or feat.extractor_version != VERSION:
            raise ValueError("feature record mismatch")
        records[(feat.family_hash, feat.artwork.variant_id, feat.artwork.pdf_hash)] = feat
    pairs = {}
    for p in report["pairs"]:
        key = tuple(sorted((p["left_hash"], p["right_hash"])))
        if key in pairs:
            raise ValueError("duplicate feature pair")
        pairs[key] = p
    sessions = {s["participant_id"]: s for s in study["sessions"]}
    rows, excluded, seen = [], Counter(), set()
    if len(sessions) != len(study["sessions"]):
        raise ValueError("participant allocated more than once")
    observations = list(study["observations"])
    if forecast:
        recorded = {(o["participant_id"], o["trial_id"]) for o in observations}
        for person, session in sorted(sessions.items()):
            if session["phase"] != "confirmation":
                continue
            for idx, trial in enumerate(session["allocation"], 1):
                if (
                    trial["phase"] == "confirmation"
                    and trial["task"] == "pick"
                    and (person, str(idx)) not in recorded
                ):
                    observations.append(
                        dict(
                            trial,
                            participant_id=person,
                            trial_id=str(idx),
                            outcome="incomplete",
                            origin="simulation" if study["simulated"] else "human",
                        )
                    )
    for raw in observations:
        if not forecast and sessions[raw["participant_id"]]["phase"] == "confirmation":
            continue
        o = Observation.model_validate_json(json.dumps(raw))
        if o.trial_role in ("catch", "filler", "practice"):
            continue
        key = o.participant_id, o.trial_id
        if key in seen:
            raise ValueError("duplicate observation")
        seen.add(key)
        session = sessions[o.participant_id]
        index = int(o.trial_id) - 1
        if not 0 <= index < len(session["allocation"]):
            raise ValueError("unknown allocated trial")
        trial = session["allocation"][index]
        if (
            any(raw[k] != v for k, v in trial.items())
            or o.run_id != run
            or o.origin != ("simulation" if study["simulated"] else "human")
        ):
            raise ValueError("observation differs from frozen allocation or provenance")
        if (
            o.phase == "practice"
            or o.phase == "pilot"
            or o.task != "pick"
            or (o.outcome != "answered" and not (forecast and o.phase == "confirmation"))
        ):
            excluded[f"{o.phase}/{o.task}/{o.outcome}"] += 1
            continue
        f = families[o.family_hash]
        if o.phase != session["phase"] or (f["held_out"] and o.phase != "confirmation"):
            raise ValueError("phase or holdout leakage")
        if len(o.presented) != 6 or len({a.sku for a in o.presented}) != 6:
            raise ValueError("expected a six-SKU shelf")
        target = next(i for i, a in enumerate(o.presented) if a.sku == o.target_sku)
        features = []
        for a in o.presented:
            if a.model_dump() != f["layouts"][o.condition][a.sku]:
                raise ValueError("observation artwork differs from layout")
            features.append(records.get((o.family_hash, a.variant_id, a.pdf_hash)))
        if None in features:
            excluded["unsupported shelf"] += 1
            continue
        x = []
        for i, item in enumerate(features):
            if i == target:
                x.append([0.0] * len(COLUMNS))
                continue
            ref = features[target]
            pair = pairs[tuple(sorted((item.digest(), ref.digest())))]
            x.append(pair_vector(pair, item, ref, o.lighting))
        if not np.isfinite(x).all():
            raise ValueError("nonfinite design values")
        rows.append(dict(obs=o, x=x, target=target, held_out=f["held_out"]))
    return rows, dict(excluded)


def fit(study, features):
    rows, excluded = prepare(study, features)
    train = sorted(
        (r for r in rows if r["obs"].phase == "training"),
        key=lambda r: (r["obs"].participant_id, r["obs"].trial_id),
    )
    people = sorted({r["obs"].participant_id for r in train})
    families = sorted({r["obs"].family_hash for r in train})
    errors = sum(r["obs"].selected_index != r["target"] for r in train)
    counts = dict(
        trials=len(train), participants=len(people), families=len(families), errors=errors
    )
    output = dict(
        status="UNAVAILABLE",
        origin="simulation" if study["simulated"] else "human",
        counts=counts,
        excluded=excluded,
    )
    if len(people) < 3 or len(families) < 2 or len(train) < 12 or errors in (0, len(train)):
        return output | {
            "reason": (
                "requires 12 answered training picks, 3 participants, 2 families "
                "and both correct and wrong picks"
            )
        }
    # Zero target utility identifies the model. Intercepts affect only competing SKUs.
    dim = len(COLUMNS) + len(people) + len(families)
    design = np.zeros((len(train), 6, dim))
    labels = []
    for n, row in enumerate(train):
        o = row["obs"]
        design[n, :, : len(COLUMNS)] = row["x"]
        wrong = design[n, :, 0]
        design[n, :, len(COLUMNS) + people.index(o.participant_id)] = wrong
        design[n, :, len(COLUMNS) + len(people) + families.index(o.family_hash)] = wrong
        labels.append(o.selected_index)
    prior = np.ones(dim)
    prior[: len(COLUMNS)] = 1 / 4  # N(0,2^2) fixed effects, N(0,1) group intercepts.
    beta = np.zeros(dim)

    def posterior(b):
        logits = design @ b
        logits -= logits.max(axis=1, keepdims=True)
        logp = logits - np.log(np.exp(logits).sum(axis=1, keepdims=True))
        probs = np.exp(logp)
        center = design - (probs[:, :, None] * design).sum(axis=1, keepdims=True)
        loss = -logp[np.arange(len(train)), labels].sum() + 0.5 * np.dot(prior * b, b)
        grad = prior * b - center[np.arange(len(train)), labels].sum(axis=0)
        flat = (np.sqrt(probs)[:, :, None] * center).reshape(-1, dim)
        return loss, grad, flat.T @ flat + np.diag(prior)

    for _ in range(80):
        loss, grad, hessian = posterior(beta)
        if np.max(np.abs(grad)) < 1e-7:
            break
        step = np.linalg.solve(hessian, grad)
        scale = 1.0
        while posterior(beta - scale * step)[0] > loss + 1e-12 and scale > 1e-8:
            scale *= 0.5
        beta -= scale * step
    else:
        return output | {"reason": "posterior mode did not converge"}
    split = DatasetSplit(
        schema_version="1",
        observations_hash=content_hash([r["obs"].digest() for r in train]),
        training_families=tuple(
            sorted(f["family"]["family_id"] for f in study["families"] if not f["held_out"])
        ),
        held_out_families=tuple(
            sorted(f["family"]["family_id"] for f in study["families"] if f["held_out"])
        ),
    )
    distractors = design[:, :, 1 : len(COLUMNS)][design[:, :, 0] == 1]
    covariance = np.cov(distractors, rowvar=False) + np.eye(distractors.shape[1]) * 1e-5
    params = dict(
        training_lighting=sorted({r["obs"].lighting for r in train}),
        support_mean=distractors.mean(axis=0).tolist(),
        support_precision=np.linalg.inv(covariance).tolist(),
        columns=COLUMNS,
        people=people,
        families=families,
        mean=beta.tolist(),
        covariance=np.linalg.inv(hessian).tolist(),
        origin=output["origin"],
        run_id=features["run_id"],
        locator_hash=features["locator_hash"],
        renderer=features["renderer"],
    )
    # The model is stored in JSON columns and the ledger; hash the form they read back (no -0.0).
    params = storable(params)
    manifest = ModelArtifact(
        schema_version="1",
        model_version=MODEL,
        extractor_version=VERSION,
        dataset_split_hash=split.digest(),
        training_features_hash=content_hash([r["x"] for r in train]),
        parameters_hash=content_hash(params),
    )
    return output | dict(
        status="FITTED",
        parameters=params,
        manifest=manifest.model_dump(),
        split=split.model_dump(),
        model_hash=manifest.digest(),
    )


def predictions(saved, study, features):
    if saved["status"] != "FITTED":
        return {"status": "UNAVAILABLE", "reason": saved["reason"], "predictions": []}
    manifest = ModelArtifact.model_validate(saved["manifest"])
    split = DatasetSplit.model_validate_json(json.dumps(saved["split"]))
    p = saved["parameters"]
    if (
        manifest.digest() != saved["model_hash"]
        or manifest.parameters_hash != content_hash(p)
        or manifest.dataset_split_hash != split.digest()
        or manifest.model_version != MODEL
        or manifest.extractor_version != VERSION
        or p["columns"] != COLUMNS
        or p["renderer"] != features["renderer"]
        or p["locator_hash"] != features["locator_hash"]
        or p["run_id"] != features["run_id"]
    ):
        raise ValueError("model artifact or protocol mismatch")
    rows, excluded = prepare(study, features, forecast=True)
    rng = np.random.default_rng(42004)
    draws = rng.multivariate_normal(p["mean"], p["covariance"], size=2048, method="cholesky")

    def unseen_effect(group, identifier):
        # Stable if a later export includes additional confirmation participants.
        seed = int(content_hash([manifest.digest(), group, identifier]).split(":")[1], 16)
        return np.random.default_rng(seed).normal(size=len(draws))

    new_people, new_families = {}, {}
    results = []
    for r in sorted(rows, key=lambda row: (row["obs"].participant_id, row["obs"].trial_id)):
        o = r["obs"]
        if o.phase != "confirmation":
            continue
        if o.participant_id in p["people"]:
            raise ValueError("training participant in confirmation")
        if o.participant_id not in new_people:
            new_people[o.participant_id] = unseen_effect("participant", o.participant_id)
        effect = new_people[o.participant_id]
        if o.family_hash in p["families"]:
            effect = (
                effect
                + draws[:, len(COLUMNS) + len(p["people"]) + p["families"].index(o.family_hash)]
            )
        else:
            if o.family_hash not in new_families:
                new_families[o.family_hash] = unseen_effect("family", o.family_hash)
            effect = effect + new_families[o.family_hash]
        x = np.array(r["x"])
        logits = draws[:, : len(COLUMNS)] @ x.T + effect[:, None] * x[:, 0]
        prob = np.exp(logits - logits.max(axis=1, keepdims=True))
        prob /= prob.sum(axis=1, keepdims=True)
        distances = None
        if "support_precision" in p and o.lighting in p.get("training_lighting", []):
            centered = x[:, 1:] - np.asarray(p["support_mean"])
            distances = np.sqrt(
                np.maximum(0, np.einsum("ij,jk,ik->i", centered, p["support_precision"], centered))
            ).tolist()
        results.append(
            dict(
                participant=o.participant_id,
                trial=o.trial_id,
                family_hash=o.family_hash,
                held_out=r["held_out"],
                target=o.target_sku,
                skus=[a.sku for a in o.presented],
                presented=[a.model_dump() for a in o.presented],
                condition=o.condition,
                lighting=o.lighting,
                support_distance=distances,
                q05=np.quantile(prob, 0.05, axis=0).tolist(),
                q95=np.quantile(prob, 0.95, axis=0).tolist(),
                observed_index=o.selected_index,
                mean=prob.mean(axis=0).tolist(),
                lower=np.quantile(prob, 0.025, axis=0).tolist(),
                upper=np.quantile(prob, 0.975, axis=0).tolist(),
            )
        )
    return dict(
        status="FITTED",
        origin=p["origin"],
        model_hash=manifest.digest(),
        predictions=results,
        excluded=excluded,
    )


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    sub = cli.add_subparsers(dest="command", required=True)
    for cmd in ("train", "predict"):
        parser = sub.add_parser(cmd)
        parser.add_argument("study", type=Path)
        parser.add_argument("features", type=Path)
        parser.add_argument("model", type=Path)
    args = cli.parse_args()
    study, features = read(args.study), read(args.features)
    if args.command == "train":
        result = fit(study, features)
        with args.model.open("x", encoding="utf-8") as stream:
            json.dump(result, stream, allow_nan=False)
        print(result["status"])
    else:
        print(json.dumps(predictions(read(args.model), study, features), allow_nan=False))


if __name__ == "__main__":
    main()
