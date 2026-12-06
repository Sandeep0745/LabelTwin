"""Line Check on a fresh demo (judges' run, 6 Dec): scripts/demo_release.py releases the 7 Fr
reference pouch through the real API so a work order can be issued at once.

It must go through the normal gate (draft -> verify -> RA -> QA -> release, every step in the
ledger), say in each sign-off reason that the script made it, skip a label that is already
released, stop before signing anything that does not verify, and leave Demo A unchanged."""

from datetime import date
from typing import Any

import pytest
from scripts.demo_release import REASON, VARIANTS, DemoReleaseError, release_variants

from tests.conftest import TEST_PASSWORD
from tests.integration.conftest import Env

PASSWORDS = {u: TEST_PASSWORD for u in ("engineer", "ra", "qa")}
DEMO_A = {"type": "facts", "skus": "all", "set": {"mri_safety": "MR Conditional"}}


def released(env: Env) -> dict[str, str]:
    rows: list[dict[str, Any]] = env.c.get("/api/v1/labels?limit=200").json()
    return {r["variant_id"]: r["revision_id"] for r in rows if r["status"] == "RELEASED"}


def test_releases_the_reference_pouch_and_line_check_can_issue_a_work_order(env: Env) -> None:
    """Fresh demo: Line Check refuses (NO_RELEASED_ARTWORK) before, issues a work order after."""
    order = {
        "sku": "CVC-7020-20-1L",
        "pack_level": "unit",
        "market": "US",
        "language": "en",
        "lot": "DEMO-LOT-001",
        "effective_date": date.today().isoformat(),
    }
    env.as_user("engineer")
    before = env.c.post("/api/v1/work-orders", json=order)
    assert before.status_code == 409 and before.json()["error"]["code"] == "NO_RELEASED_ARTWORK"

    done = release_variants(env.c, PASSWORDS)
    assert [v for v, _ in done] == list(VARIANTS)
    assert all(rid for _, rid in done)
    assert set(released(env)) == set(VARIANTS)

    env.as_user("engineer")
    assert env.c.post("/api/v1/work-orders", json=order).status_code == 201


def test_sign_offs_say_the_script_made_them_and_the_ledger_has_every_step(env: Env) -> None:
    ((_, rid), *_) = release_variants(env.c, PASSWORDS, VARIANTS[:1])
    env.as_user("qa")
    signed = env.c.get(f"/api/v1/approvals/{rid}").json()
    assert {a["role"] for a in signed} >= {"RA", "QA"}
    assert all(a["reason"] == REASON for a in signed)
    events = [e["event_type"] for e in env.c.get(f"/api/v1/audit/{rid}").json()["events"]]
    for step in ("REVISION_DRAFTED", "VERIFICATION_RESULT", "RELEASED"):
        assert any(step in e for e in events), events


def test_a_released_label_is_skipped_not_released_again(env: Env) -> None:
    first = release_variants(env.c, PASSWORDS)
    again = release_variants(env.c, PASSWORDS)
    assert again == [(v, None) for v in VARIANTS]
    assert released(env) == dict(first)


def test_a_failed_sign_off_stops_and_releases_nothing(env: Env) -> None:
    """A wrong RA password stops the run with a clear error: nothing is released."""
    with pytest.raises(DemoReleaseError, match="ra"):
        release_variants(env.c, {**PASSWORDS, "ra": "wrong-password"}, VARIANTS[:1])
    assert released(env) == {}


def test_demo_a_is_unchanged_after_the_pre_release(env: Env) -> None:
    release_variants(env.c, PASSWORDS)
    env.as_user("engineer")
    sim = env.c.post("/api/v1/changes/simulate", json={"change": DEMO_A}).json()
    assert len(sim["affected"]) == 8
