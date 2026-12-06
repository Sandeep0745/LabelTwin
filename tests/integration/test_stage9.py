import pytest
from scripts.family_benchmark import benchmark
from scripts.recall_review import form, reconcile


def test_recall_resolution():
    cases = [dict(event_id="1", source="Recall", narrative="Sample")]
    a, b = (form(cases, r) for r in ["one", "two"])
    for sheet, category in ((a, "A"), (b, "B")):
        sheet["ratings"][0].update(
            category=category, visual_cause="possible", rationale="sample reason"
        )
    first = reconcile(cases, a, b)
    assert not first["complete"] and first["agreement"]["matches"] == 0
    d = dict(reviewer="three", ratings_hash=first["ratings_hash"], resolutions=[a["ratings"][0]])
    result = reconcile(cases, a, b, d)
    assert result["prevalence"]["Recall"]["category"]["A"]["x"] == 1
    with pytest.raises(ValueError):
        reconcile(cases, a, b, dict(d, reviewer="ONE"))
    with pytest.raises(ValueError):
        reconcile(cases, a, b, dict(d, ratings_hash="old"))
    with pytest.raises(ValueError):
        reconcile(cases, a, a)


def test_family_benchmark():
    result = benchmark()
    assert result["passed"] == len(result["cases"]) == 18
    assert {r["result"]["status"] for r in result["cases"]} == {"RECOMMEND", "ESCALATE"}
    assert result["suite_hash"] == (
        "sha256:46c2938e3ba51a6298b328d9ee250345c97945834a99236a48b09b6a8b250f28"
    )
