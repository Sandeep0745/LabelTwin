"""Scorecard phase 7 (FR-82): the change simulation also reports the IFU documents it reaches."""

from tests.integration.conftest import Env
from tests.integration.test_governance_api import DEMO_A


def test_simulate_reports_the_ifu_impact_beside_the_labels(env: Env) -> None:
    env.as_user("engineer")
    r = env.c.post(
        "/api/v1/changes/simulate",
        json={"change": DEMO_A, "effective_at": "2026-11-25T00:00:00Z"},
    )
    assert r.status_code == 201, r.text
    body = r.json()
    assert body["affected"]  # the label impact is still there
    docs = {d["document"]: d for d in body["ifu_impact"]}
    assert sorted(docs) == ["EU-de", "EU-en", "EU-fr", "US-en"]
    assert all(d["created"] == ["MR_CONDITIONS"] for d in docs.values())
    assert all(d["retired"] == ["MR_UNSAFE_WARNING"] for d in docs.values())
