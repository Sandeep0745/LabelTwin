import json
import sqlite3
from contextlib import closing

import numpy as np
import pytest

pytest.importorskip("statsmodels", reason="install the optional analysis dependency group")

from scripts import study_statistics as st
from scripts.confusion_model import fit
from scripts.evaluate_study import evaluate, read_trials
from scripts.multifamily_study import allocate, demo, finish, freeze
from scripts.rendered_features import report


def test_hand_calculations():
    plan = st.power(0.08, 0.05, 40, 0.05)
    assert 1050 < plan["independent_trials_per_arm"] < 1065
    assert plan["participants_per_arm"] == 79
    assert st.ranking([0.1, 0.1, 0.9, 0.8], [0, 1, 1, 0])["auroc"] == 0.625
    assert st.ranking([1, 1], [0, 1])["auroc"] == 0.5
    assert st.holm({"a": 0.01, "b": 0.04, "c": 0.02}) == pytest.approx(
        {"a": 0.03, "b": 0.04, "c": 0.04}
    )
    r = st.calibration([(0.25, 0), (0.25, 1), (0.75, 1), (0.75, 1)], 5)
    assert r["ece"] == 0.25 and r["coverage_risk"][-1]["coverage"] == 0.8
    ratings = [
        dict(event_id=str(i), rater=name, **{"class": label})
        for name, labels in [("1", "AABB"), ("2", "ABBB")]
        for i, label in enumerate(labels)
    ]
    assert st.agreement(ratings)["kappa"] == 0.5
    assert st.agreement(ratings)["class_kappa"]["E"] is None
    assert st.agreement(ratings[:-1])["unpaired"] == 1
    with pytest.raises(ValueError):
        st.agreement(ratings + ratings[:1])


def test_mixed_effect_known_direction():
    rng = np.random.default_rng(71)
    rows = [
        dict(
            person=str(i),
            item=str(j),
            arm=arm,
            light=("bright", "dim")[(i + j) % 2],
            error=int(rng.random() < prob),
        )
        for i in range(12)
        for j in range(8)
        for arm, prob in [("original", 0.65), ("designer", 0.5), ("variantsafe", 0.12)]
    ]
    result = st.mixed(rows)
    assert result["status"] == "FITTED" and result["credible_interval_95"][1] < 1
    assert st.mixed([])["status"] == "UNAVAILABLE"


def test_study_to_analysis(tmp_path):
    src = tmp_path / "src"
    demo(src)
    db = tmp_path / "study.db"
    freeze(src / "study.json", db, 15000)
    features = report(db, {})
    with closing(sqlite3.connect(db)) as conn:
        sessions = []
        for i in range(10):
            person = f"P{i}"
            phase = "training" if i < 4 else "confirmation"
            cfg, plan = allocate(conn, person, phase)
            sessions.append(dict(participant_id=person, phase=phase, allocation=plan))
            for idx, t in enumerate(plan):
                if i == 9 or t["phase"] == "practice":
                    continue
                with conn:
                    conn.execute("insert into trials values (?,?,0,null)", (person, idx))
                if t["task"] == "pick":
                    target = next(
                        j for j, a in enumerate(t["presented"]) if a["sku"] == t["target_sku"]
                    )
                    answer = {"selected_index": (target + int((idx + i) % 3 == 0)) % 6}
                else:
                    answer = {"match_response": t["target_sku"] == t["presented"][0]["sku"]}
                finish(conn, person, idx, t, cfg, 600, **answer)
        obs = [json.loads(r) for (r,) in conn.execute("select result from trials")]
    study = dict(cfg, sessions=sessions, observations=obs)
    wrong = next(
        o
        for o in obs
        if o["participant_id"] == "P4"
        and o["task"] == "pick"
        and o["presented"][o["selected_index"]]["sku"] != o["target_sku"]
    )
    _, _, cleaned, denom = read_trials(
        study, [{"participant_id": "P4", "trial_id": wrong["trial_id"]}]
    )
    assert denom["excluded_below_chance"] == 1 and all(r["person"] != "P4" for r in cleaned)
    model = fit(study, features)
    power = st.power(0.08, 0.05, 40, 0.05)
    r = evaluate(study, features, model, power, [])
    assert r["origin"] == "simulation" and r["information_status"] == "BELOW_PLANNED_SAMPLE"
    assert r["eligibility"]["complete"] == 5
    assert r["held_out"]["calibration"]["forecasted"] == 15
    assert r["held_out"]["rankings"]["model"]["n"] == 75
    assert r["held_out"]["rankings"]["dreamsim_similarity"]["baseline"]["auroc"] is None
    from scripts.pair_risk import forecasts

    from labeltwin.domain.perception_risk import PairForecast

    f = next(
        pair
        for pair in forecasts(model, study, features)
        if pair["family_hash"] == cfg["families"][-1]["digest"] and pair["participant"] == "P4"
    )
    pair = PairForecast.model_validate_json(json.dumps(f))
    event = dict(
        seq=1,
        payload=dict(
            forecast=f,
            result=dict(forecast_hash=pair.digest(), policy_hash="test", verdict="ABSTAIN"),
        ),
    )
    external = [
        dict(
            target_hash=f["pair"][0]["pdf_hash"],
            alternative_hash=f["pair"][1]["pdf_hash"],
            adjacency_score=1,
            dreamsim_similarity=0.75,
            flagged=True,
            match_id="G1",
        )
    ]
    measured = evaluate(study, features, model, power, external, [event])["held_out"]
    assert measured["recorded_decisions"]["abstention_rate"] == 1
    assert measured["recorded_decisions"]["recorded"] == 1
    assert measured["rankings"]["adjacency_score"]["baseline"]["n"] > 0
    json.dumps(r, allow_nan=False)
    empty = dict(cfg, sessions=[], observations=[])
    missing = evaluate(empty, features, fit(empty, features), power, [])
    assert missing["information_status"] == "NO_ANSWERED_PICKS"
    assert missing["held_out"]["calibration"]["ece"] is None
