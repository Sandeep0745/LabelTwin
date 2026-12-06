import json

import pytest
from scripts.evaluation_freeze import baselines, compare, form, recall, save, seal, verified


def test_sample_deduplicates_and_separates_practice():
    frame = [
        dict(source="recall", event_id=str(i), stratum="a", narrative="fixture") for i in range(5)
    ]
    plan = dict(seed="42", queries={"recall": "fixture"}, recall_quotas={"a": 2}, practice_count=2)
    rows = frame + [frame[0]]
    result = recall(rows, plan)
    assert result["duplicates"] and result["counts"][0]["eligible"] == 5
    assert {r["event_id"] for r in result["cases"]}.isdisjoint(
        r["event_id"] for r in result["practice"]
    )
    assert recall(list(reversed(rows)), plan)["cases"] == result["cases"]
    with pytest.raises(ValueError, match="conflicting"):
        recall(rows + [dict(frame[0], narrative="changed")], plan)


def test_blind_mapping_and_pin(tmp_path):
    data = [dict(id="R1", constraint_options=["symbol", "text"])]
    one, two = (form(data, r) for r in ("first", "second"))
    for s, c in ((one, "text"), (two, "symbol")):
        s["ratings"][0].update(constraint=c, rationale="fixture")
    result = compare(data, [one, two])
    assert not result["complete"] and result["agreement"]["matches"] == 0
    v = dict(reviewer="third", ratings_hash=result["ratings_hash"], resolutions=one["ratings"])
    assert compare(data, [one, two], v)["final"] == {"R1": "text"}
    with pytest.raises(ValueError):
        compare(data, [one, two], dict(v, reviewer="SECOND"))
    p = tmp_path / "frozen.json"
    obj = seal("mapping", data)
    save(p, obj)
    assert verified(p, obj["pin"], "mapping") == data
    obj["data"][0]["id"] = "other"
    p.write_text(json.dumps(obj))
    with pytest.raises(ValueError):
        verified(p, obj["pin"], "mapping")


def test_baselines_use_complete_preoutcome_cohort():
    layout = {s: dict(sku=s, pdf_hash=s) for s in ("a", "b", "c")}
    study = dict(
        families=[dict(held_out=True, family=dict(family_id="F"), layouts=dict(original=layout))]
    )
    spec = dict(sizes={"F": dict(a=1, b=7, c=9)})
    rows = baselines(study, spec)["rows"]
    assert len(rows) == 6 and sum(r["adjacency_score"] for r in rows) == 4
    with pytest.raises(ValueError):
        baselines(dict(study, observations=[{}]), spec)
    with pytest.raises(ValueError, match="coverage"):
        baselines(
            study,
            dict(
                spec,
                dreamsim=dict(
                    model_version="x", weights_hash="x", preprocessing="x", producer="x", scores=[]
                ),
            ),
        )
