"""Released labels are the starting point for the next change (review fix 1, 22 Nov).

Reproduces the judge's finding: release every label change A affects, submit A again with a later
effective date, and LabelTwin must report nothing new. A different change B must start from A's
released artwork, a replay dated before A must still see the original state, and in a partial
release each variant must resolve to its own effective artwork (FR-23, FR-24, FR-25, FR-30).
"""

from typing import Any

from sqlalchemy import select

from labeltwin.domain.enums import LabelRevisionSource
from labeltwin_api.db import models as m
from tests.conftest import idem
from tests.integration.conftest import Env
from tests.integration.test_governance_api import DEMO_A, US_UNIT, release, sign

DEMO_B = {"type": "facts", "skus": "all", "set": {"rx_device": False}}
A_ON = "2026-11-20T00:00:00Z"  # in the past, so "today" is after A
LATER = "2026-12-01T00:00:00Z"
BEFORE_A = "2026-11-19T00:00:00Z"


def simulate(e: Env, change: dict[str, Any], on: str) -> dict[str, Any]:
    e.as_user("engineer")
    r = e.c.post("/api/v1/changes/simulate", json={"change": change, "effective_at": on})
    assert r.status_code == 201, r.text
    body: dict[str, Any] = r.json()
    return body


def commit_and_draft(e: Env, cid: str) -> dict[str, str]:
    """Commit, draft every affected variant. Returns variant_id -> revision_id."""
    e.as_user("engineer")
    assert e.c.post(f"/api/v1/changes/{cid}/commit", headers=idem()).status_code == 200
    revs = e.c.post(f"/api/v1/changes/{cid}/draft-labels").json()["revisions"]
    return {r["variant_id"]: r["revision_id"] for r in revs}


def approve(e: Env, rid: str) -> None:
    """Verify, then RA and QA sign: the revision is APPROVED (not yet released)."""
    e.as_user("engineer")
    v = e.c.post(f"/api/v1/labels/{rid}/verify").json()
    assert v["status"] == "PENDING_RA", v
    assert sign(e, "ra", rid, v["artifact_hash"]).json()["status"] == "PENDING_QA"
    assert sign(e, "qa", rid, v["artifact_hash"]).json()["status"] == "APPROVED"


def approve_and_release(e: Env, *rids: str) -> None:
    """Approve every given revision, then release them. ADR-037: a pack level releases together
    with the other levels of its SKU/market/language from the same change, so pass them all."""
    for rid in rids:
        approve(e, rid)
    released: set[str] = set()
    for rid in rids:
        if rid in released:
            continue
        r = release(e, rid)
        assert r.status_code == 200, r.text
        released |= {rid, *r.json()["released_with"]}


def affected_ids(report: dict[str, Any]) -> set[str]:
    return {v["variant_id"] for v in report["affected"]}


def shape(report: dict[str, Any]) -> dict[str, tuple[list[str], list[str], list[str]]]:
    return {
        v["variant_id"]: (v["created"], v["retired"], v["value_changed"])
        for v in report["affected"]
    }


def release_all_of_a(e: Env) -> tuple[dict[str, Any], dict[str, str]]:
    first = simulate(e, DEMO_A, A_ON)
    assert len(first["affected"]) == 8, affected_ids(first)
    revs = commit_and_draft(e, first["change_id"])
    approve_and_release(e, *revs.values())
    with e.db() as s:
        assert s.get(m.ChangeRequest, first["change_id"]).status == "RELEASED"
    return first, revs


def test_repeating_a_released_change_affects_nothing(env: Env) -> None:
    """FR-23/FR-24: A affects eight labels; once all eight are released, A again affects zero."""
    release_all_of_a(env)
    again = simulate(env, DEMO_A, LATER)
    assert again["affected"] == [], affected_ids(again)


def test_next_change_starts_from_the_released_artwork(env: Env) -> None:
    """FR-30: a different change B is drafted and redlined against A's released revision."""
    _, a_revs = release_all_of_a(env)
    b = simulate(env, DEMO_B, LATER)
    variant = next(v for v in a_revs if v.endswith(US_UNIT))
    b_variant = next(v for v in b["affected"] if v["variant_id"] == variant)
    # A's statement is already on the released label: B must not report it as missing.
    assert "MR_CONDITIONS_STATEMENT" not in b_variant["created"]
    assert "UNMET" not in b_variant["closure_after"], b_variant["closure_after"]

    b_revs = commit_and_draft(env, b["change_id"])
    red = env.c.get(f"/api/v1/labels/{b_revs[variant]}/redline").json()
    assert red["against"] == a_revs[variant]
    assert "RX_STATEMENT" in red["removed"]
    assert "MR_CONDITIONS_STATEMENT" in red["unchanged"]
    assert "MR_CONDITIONS_STATEMENT" not in red["added"]


def test_replay_before_a_returns_the_original_state(env: Env) -> None:
    """Historical replay: a simulation dated before A's effective date ignores A's release."""
    first, _ = release_all_of_a(env)
    replay = simulate(env, DEMO_A, BEFORE_A)
    assert shape(replay) == shape(first)


def test_partial_release_resolves_each_variant_to_its_own_artwork(env: Env) -> None:
    """One SKU released under A (pouch and carton together, ADR-037), another still awaiting
    approval: each resolves correctly."""
    first = simulate(env, DEMO_A, A_ON)
    revs = commit_and_draft(env, first["change_id"])
    released_v = next(v for v in revs if v.endswith(US_UNIT))
    sku = released_v.split(":")[0] + ":"
    released_set = {v for v in revs if v.startswith(sku)}
    pending_v = next(v for v in revs if not v.startswith(sku))
    approve_and_release(env, *(revs[v] for v in released_set))

    again = simulate(env, DEMO_A, LATER)
    assert released_v not in affected_ids(again)
    assert released_v not in {o["variant_id"] for o in again["outstanding"]}
    # The variants still awaiting A's revision are shown as outstanding, not hidden.
    outstanding = {o["variant_id"]: o for o in again["outstanding"]}
    assert set(revs) - released_set <= set(outstanding) | affected_ids(again)
    assert outstanding[pending_v]["base_revision"].endswith("@C")

    with env.db() as s:
        baseline_of_pending = s.scalars(
            select(m.LabelRevision.id).where(
                m.LabelRevision.variant_id == pending_v,
                m.LabelRevision.source == LabelRevisionSource.BASELINE,
            )
        ).one()
    env.as_user("engineer")
    for variant, expected_against in (
        (released_v, revs[released_v]),
        (pending_v, baseline_of_pending),
    ):
        d = env.c.post("/api/v1/labels/draft", json={"variant_id": variant})
        assert d.status_code == 201, d.text
        red = env.c.get(f"/api/v1/labels/{d.json()['revision_id']}/redline").json()
        assert red["against"] == expected_against, variant


def _commit(e: Env, cid: str) -> Any:
    e.as_user("engineer")
    return e.c.post(f"/api/v1/changes/{cid}/commit", headers=idem())


def test_commit_refused_while_another_change_is_open(env: Env) -> None:
    """ADR-021 (d): one open change per product; dry-run simulation stays allowed."""
    a = simulate(env, DEMO_A, A_ON)
    assert _commit(env, a["change_id"]).status_code == 200
    b = simulate(env, DEMO_B, LATER)
    r = _commit(env, b["change_id"])
    assert r.status_code == 409 and r.json()["error"]["code"] == "CHANGE_IN_FLIGHT", r.text


def test_commit_refused_before_a_prior_change(env: Env) -> None:
    """ADR-021 (e): no commit dated before a committed change; replay of that date still works."""
    release_all_of_a(env)
    early = simulate(env, DEMO_B, BEFORE_A)
    r = _commit(env, early["change_id"])
    assert r.status_code == 409, r.text
    assert r.json()["error"]["code"] == "EFFECTIVE_BEFORE_PRIOR_CHANGE"
