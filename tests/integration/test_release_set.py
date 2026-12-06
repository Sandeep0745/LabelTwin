"""ADR-037 (a): pack levels of one SKU, market and language drafted by the same change are released
together. A carton cannot go out while its pouch stays on pre-change content (the E8 rehearsal
paired an MR Conditional carton with an MR Unsafe pouch)."""

from sqlalchemy import select

from labeltwin_api.db import models as m
from tests.conftest import idem
from tests.integration.conftest import Env
from tests.integration.test_governance_api import DEMO_A, release
from tests.integration.test_rolling_baseline import A_ON, approve, commit_and_draft, simulate

UNIT = "CVC-7020-20-1L:unit:US-en"
SHELF = "CVC-7020-20-1L:shelf:US-en"


def test_one_pack_level_alone_is_refused_then_both_release_together(env: Env) -> None:
    revs = commit_and_draft(env, simulate(env, DEMO_A, A_ON)["change_id"])
    unit, shelf = revs[UNIT], revs[SHELF]

    approve(env, shelf)
    refused = release(env, shelf)
    assert refused.status_code == 409, refused.text
    error = refused.json()["error"]
    assert error["code"] == "CROSS_LEVEL_NOT_READY"
    assert [p["variant_id"] for p in error["details"]["pending"]] == [UNIT]
    assert error["details"]["pending"][0]["state"] == "AUTHORING"  # drafted, never verified

    env.as_user("qa")
    gate = env.c.get(f"/api/v1/labels/{shelf}/gate").json()
    assert gate["release_set"] == [
        {"revision_id": unit, "variant_id": UNIT, "state": "AUTHORING", "ready": False}
    ]

    approve(env, unit)
    done = release(env, shelf)
    assert done.status_code == 200, done.text
    assert done.json()["released_with"] == [unit]
    with env.db() as s:
        assert s.get(m.LabelRevision, unit).status == "RELEASED"
        assert s.get(m.LabelRevision, shelf).status == "RELEASED"
        refusals = s.scalars(
            select(m.AuditEvent).where(
                m.AuditEvent.entity_ref == f"revision:{shelf}",
                m.AuditEvent.event_type == "RELEASE_REFUSED",
            )
        ).all()
        assert refusals[-1].canonical_payload_json["reasons"] == ["CROSS_LEVEL_NOT_READY"]
    # Releasing the unit afterwards is not a second release: it is already out.
    again = release(env, unit)
    assert again.status_code == 409
    env.as_user("qa")
    assert env.c.get("/api/v1/audit/verify-chain").json()["ok"] is True


def test_a_pack_level_the_change_affects_but_nobody_drafted_blocks_release(env: Env) -> None:
    """Drafting only the pouch for a change (Label Studio, one label) is not enough: the carton
    the same change affects must be drafted and signed too."""
    cid = simulate(env, DEMO_A, A_ON)["change_id"]
    env.as_user("engineer")
    assert env.c.post(f"/api/v1/changes/{cid}/commit", headers=idem()).status_code == 200
    draft = env.c.post("/api/v1/labels/draft", json={"variant_id": UNIT, "change_id": cid})
    assert draft.status_code == 201, draft.text
    unit = draft.json()["revision_id"]
    approve(env, unit)
    env.as_user("qa")
    gate = env.c.get(f"/api/v1/labels/{unit}/gate").json()
    assert gate["release_set"] == [
        {"revision_id": None, "variant_id": SHELF, "state": "NOT_DRAFTED", "ready": False}
    ]
    refused = release(env, unit)
    assert refused.status_code == 409 and refused.json()["error"]["code"] == "CROSS_LEVEL_NOT_READY"
    assert refused.json()["error"]["details"]["pending"] == [
        {
            "revision_id": None,
            "variant_id": SHELF,
            "state": "NOT_DRAFTED",
            "reasons": ["NOT_DRAFTED"],
        }
    ]

    env.as_user("engineer")
    shelf = env.c.post("/api/v1/labels/draft", json={"variant_id": SHELF, "change_id": cid})
    assert shelf.status_code == 201, shelf.text
    approve(env, shelf.json()["revision_id"])
    done = release(env, unit)
    assert done.status_code == 200, done.text
    assert done.json()["released_with"] == [shelf.json()["revision_id"]]


def test_other_skus_and_markets_are_not_part_of_the_set(env: Env) -> None:
    revs = commit_and_draft(env, simulate(env, DEMO_A, A_ON)["change_id"])
    approve(env, revs[UNIT])
    approve(env, revs[SHELF])
    done = release(env, revs[UNIT])
    assert done.status_code == 200, done.text
    assert done.json()["released_with"] == [revs[SHELF]]
    with env.db() as s:
        others = [v for v in revs if not v.startswith("CVC-7020-20-1L:")]
        assert others and all(s.get(m.LabelRevision, revs[v]).status == "AUTHORING" for v in others)
