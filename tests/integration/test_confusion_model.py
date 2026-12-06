import json
import sqlite3
from contextlib import closing

import numpy as np
import pytest
from scripts.confusion_model import fit, predictions
from scripts.multifamily_study import allocate, demo, finish, freeze
from scripts.pair_risk import forecasts
from scripts.rendered_features import report

from labeltwin.domain.hashing import canonical_json, content_hash, storable


def fitted_fixture(tmp_path):
    src = tmp_path / "inputs"
    demo(src)
    db = tmp_path / "study.db"
    freeze(src / "study.json", db, 15000)
    features = report(db, {})
    with closing(sqlite3.connect(db)) as conn:
        sessions = []
        for i in range(5):
            person = f"P{i}"
            phase = "training" if i < 4 else "confirmation"
            config, plan = allocate(conn, person, phase)
            sessions.append(dict(participant_id=person, phase=phase, allocation=plan))
            for idx, t in enumerate(plan):
                if phase != "training" or t["phase"] != "training" or t["task"] != "pick":
                    continue
                target = next(
                    k for k, a in enumerate(t["presented"]) if a["sku"] == t["target_sku"]
                )
                with conn:
                    conn.execute("insert into trials values (?,?,0,null)", (person, idx))
                finish(
                    conn,
                    person,
                    idx,
                    t,
                    config,
                    500,
                    selected_index=(target + int(idx % 3 == 0)) % 6,
                )
        observations = [json.loads(row[0]) for row in conn.execute("select result from trials")]
    study = dict(config, sessions=sessions, observations=observations)
    assert fit(study | {"observations": []}, features)["status"] == "UNAVAILABLE"
    model = fit(study, features)
    return model, study, features, plan, person


def test_fitted_parameters_hash_their_stored_form(tmp_path):
    """FR-54: the model's parameters_hash survives JSONB and the ledger (no -0.0, no 1e+16)."""
    model, *_ = fitted_fixture(tmp_path)
    params = model["parameters"]
    assert canonical_json(storable(params)) == canonical_json(params)  # == alone treats -0.0 as 0.0
    stored = storable(json.loads(json.dumps(model)))
    assert content_hash(stored["parameters"]) == model["manifest"]["parameters_hash"]


def test_fit_reload_and_blind_prediction(tmp_path):
    model, study, features, plan, person = fitted_fixture(tmp_path)
    assert model["status"] == "FITTED" and model["counts"]["trials"] == 24
    assert len(model["parameters"]["families"]) == 2 and model["origin"] == "simulation"
    saved = json.loads(json.dumps(model))
    result = predictions(saved, study, features)
    pair_inputs = list(forecasts(saved, study, features))
    assert len(pair_inputs) == 45
    assert all(item["q05"] <= item["q95"] and item["support_distance"] >= 0 for item in pair_inputs)
    assert all(item["origin"] == "simulation" for item in pair_inputs)
    assert result == predictions(model, study, features)
    assert len(result["predictions"]) == 9
    assert sum(p["held_out"] for p in result["predictions"]) == 3
    for p in result["predictions"]:
        assert p["observed_index"] is None
        assert sum(p["mean"]) == pytest.approx(1)
        assert np.all(np.array(p["lower"]) < p["upper"])
    trial = next(
        (idx, t)
        for idx, t in enumerate(plan)
        if t["phase"] == "confirmation" and t["task"] == "pick"
    )
    idx, t = trial
    study["observations"].append(
        dict(
            t,
            participant_id=person,
            trial_id=str(idx + 1),
            origin="simulation",
            outcome="answered",
            elapsed_ms=100,
            selected_index=0,
        )
    )
    assert fit(study, features) == model
    assert [p["mean"] for p in predictions(saved, study, features)["predictions"]] == [
        p["mean"] for p in result["predictions"]
    ]
    saved["parameters"]["mean"][0] += 1
    with pytest.raises(ValueError, match="artifact"):
        predictions(saved, study, features)
