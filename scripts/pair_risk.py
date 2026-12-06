"""Generate Stage 5 approval inputs from the study, features and saved Stage 4 model."""

import argparse
import json
from pathlib import Path

if __package__:
    from .confusion_model import predictions, read
else:
    from confusion_model import predictions, read

from labeltwin.domain.perception_risk import PairForecast


def forecasts(model, study, features):
    result = predictions(model, study, features)
    scored = {(p["participant"], p["trial"]): p for p in result["predictions"]}
    for session in study["sessions"]:
        if session["phase"] != "confirmation":
            continue
        for idx, trial in enumerate(session["allocation"], 1):
            if trial["phase"] != "confirmation" or trial["task"] != "pick":
                continue
            person = session["participant_id"]
            p = scored.get((person, str(idx)))
            shelf = trial["presented"]
            target = next(a for a in shelf if a["sku"] == trial["target_sku"])
            for j, art in enumerate(shelf):
                if art == target:
                    continue
                raw = dict(
                    schema_version="1",
                    family_hash=trial["family_hash"],
                    pair=[target, art],
                    shelf=shelf,
                    participant=person,
                    trial=str(idx),
                    condition=trial["condition"],
                    lighting=trial["lighting"],
                    origin="simulation" if study["simulated"] else "human",
                    model_hash=result.get("model_hash"),
                    support_distance=max(
                        distance
                        for distance, a in zip(p["support_distance"], shelf, strict=True)
                        if a != target
                    )
                    if p and p["support_distance"] is not None
                    else None,
                    **{k: p[k][j] if p else None for k in ("mean", "q05", "q95")},
                )
                yield PairForecast.model_validate_json(json.dumps(raw)).model_dump(mode="json")


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    for name in ("study", "features", "model"):
        cli.add_argument(name, type=Path)
    args = cli.parse_args()
    print(json.dumps(list(forecasts(read(args.model), read(args.study), read(args.features)))))
