import pytest

from labeltwin.domain.hashing import content_hash
from labeltwin.domain.perception_risk import PairForecast, PairPolicy, assess

SHELF = [dict(sku=f"S{i}", variant_id=f"V{i}", pdf_hash=content_hash(i)) for i in range(6)]
F = dict(
    schema_version="1",
    family_hash=content_hash("family"),
    pair=SHELF[:2],
    shelf=SHELF,
    participant="P",
    trial="1",
    condition="original",
    lighting="bright",
    origin="simulation",
    model_hash=content_hash("model"),
    q05=0.1,
    q95=0.25,
    mean=0.2,
    support_distance=2.0,
)
P = dict(
    schema_version="1",
    family_hash=F["family_hash"],
    target_sku="S0",
    alternative_sku="S1",
    policy_version="test-v1",
    severity=4,
    co_exposure=0.5,
    tau=0.5,
    delta=0.1,
    max_support_distance=2.0,
    basis="synthetic test",
)


@pytest.mark.parametrize(
    ("forecast", "policy", "expected"),
    [
        ({}, {}, "ACCEPT"),
        ({}, {"tau": 0.4}, "REVIEW"),
        ({}, {"tau": 0.05}, "REVIEW"),
        ({"support_distance": 2.1}, {}, "ABSTAIN"),
        ({"q95": None}, {}, "ABSTAIN"),
        ({"constraint_conflicts": ["missing text"]}, {}, "ABSTAIN"),
        ({}, {"target_sku": "S2"}, "ABSTAIN"),
    ],
)
def test_boundaries(forecast, policy, expected):
    r = assess(
        PairForecast.model_validate(F | forecast), PairPolicy.model_validate(P | policy), "ra", "qa"
    )
    assert r["verdict"] == expected
    assert r["mean"] == pytest.approx(0.4)


def test_authenticated_approvals_and_revocation(env):
    url = "/api/v1/perception-risk"
    env.as_user("engineer")
    inputs = dict(policy=P, forecast=F)

    def decision():
        res = env.c.post(url + "/decisions", json=inputs)
        assert res.status_code == 200, res.text
        return res.json()

    assert decision()["verdict"] == "ABSTAIN"
    action = dict(action="approve", reason="simulation")
    assert env.c.post(url + "/policies", json=dict(policy=P, **action)).status_code == 403
    env.as_user("ra")
    assert env.c.post(url + "/policies", json=dict(policy=P, **action)).status_code == 200
    assert decision()["verdict"] == "ABSTAIN"
    env.as_user("qa")
    assert env.c.post(url + "/model-use", json=dict(forecast=F, **action)).status_code == 200
    assert decision()["verdict"] == "ACCEPT"
    inputs["policy"] = P | {"tau": 0.51}
    assert "POLICY_UNAPPROVED" in decision()["reasons"]
    inputs["policy"] = P
    assert (
        env.c.post(
            url + "/model-use", json=dict(forecast=F, action="revoke", reason="withdraw")
        ).status_code
        == 200
    )
    assert "MODEL_USE_UNAPPROVED" in decision()["reasons"]
    history = env.c.get(url + "/families/" + F["family_hash"] + "/decisions").json()
    assert len(history) == 5


def test_paired_change_can_trigger_review_below_absolute_threshold():
    f = PairForecast.model_validate(
        F
        | {
            "change": dict(
                proposal_id="change",
                before_artwork={a["sku"]: a["pdf_hash"] for a in SHELF[:5]},
                before_mean=0.01,
                paired_increase_lower=0.15,
            )
        }
    )
    p = PairPolicy.model_validate(P | {"delta": 0.01, "tau": 5.0})
    result = assess(f, p, "ra", "qa")
    assert result["verdict"] == "REVIEW" and "PAIRED_RISK_INCREASE" in result["reasons"]
