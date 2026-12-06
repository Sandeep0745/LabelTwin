"""Security hardening (ADR-019): idempotency keys on sign / release / commit (PROJECT.md §6.1,
gap M-12) and the shared failed-password limiter on login and signing re-entry (FR-51)."""

from typing import Any

from sqlalchemy import func, select

from labeltwin_api.auth import PasswordLimiter
from labeltwin_api.db import models as m
from tests.conftest import TEST_PASSWORD, idem
from tests.integration.conftest import Env
from tests.integration.test_governance_api import (
    DEMO_A,
    release,
    to_approved,
    to_pending_ra,
)

KEY = "retry-key-0000000001"
WRONG = "wrong-password"  # noqa: S105  (deliberately wrong, test-only)


def _sign(e: Env, rid: str, art: str, key: str, **kw: Any) -> Any:
    body = {
        "decision": "APPROVE",
        "reason": "checked for the demo",
        "password": TEST_PASSWORD,
        "artifact_hash": art,
        **kw,
    }
    return e.c.post(
        f"/api/v1/approvals/{rid}/decision", json=body, headers={"Idempotency-Key": key}
    )


def _count(e: Env, model: Any, *where: Any) -> int:
    with e.db() as s:
        return s.scalar(select(func.count()).select_from(model).where(*where)) or 0


def _keys(e: Env) -> int:
    return _count(e, m.IdempotencyKey)


def _fake_clock(e: Env, max_failures: int = 5, window_s: float = 900) -> list[float]:
    now = [1000.0]
    e.app.state.password_limiter = PasswordLimiter(max_failures, window_s, clock=lambda: now[0])
    return now


# ---- idempotency keys ----


def test_sign_release_and_commit_require_a_key(env: Env) -> None:
    """PROJECT.md §6.1: keys are enforced; a missing or malformed key changes nothing."""
    cid, rid, art = to_pending_ra(env)
    env.as_user("ra")
    body = {"decision": "APPROVE", "reason": "ok", "password": TEST_PASSWORD, "artifact_hash": art}
    r = env.c.post(f"/api/v1/approvals/{rid}/decision", json=body)
    assert r.status_code == 400 and r.json()["error"]["code"] == "IDEMPOTENCY_KEY_REQUIRED"
    r = _sign(env, rid, art, "short")
    assert r.status_code == 400 and r.json()["error"]["code"] == "IDEMPOTENCY_KEY_INVALID"
    r = _sign(env, rid, art, "bad key with spaces!!")
    assert r.status_code == 400 and r.json()["error"]["code"] == "IDEMPOTENCY_KEY_INVALID"
    assert _count(env, m.Approval, m.Approval.revision_id == rid) == 0
    env.as_user("qa")
    r = env.c.post(f"/api/v1/labels/{rid}/release")
    assert r.status_code == 400 and r.json()["error"]["code"] == "IDEMPOTENCY_KEY_REQUIRED"
    env.as_user("engineer")
    r = env.c.post(f"/api/v1/changes/{cid}/commit")
    assert r.status_code == 400 and r.json()["error"]["code"] == "IDEMPOTENCY_KEY_REQUIRED"
    assert _keys(env) == 1  # only the successful setup commit stored a key


def test_retried_signature_replays_instead_of_signing_twice(env: Env) -> None:
    """FR-52 + §6.1: a retry with the same key returns the stored signature; no second approval,
    no new ledger entry, and the password is not needed again for the replay."""
    _, rid, art = to_pending_ra(env)
    env.as_user("ra")
    first = _sign(env, rid, art, KEY)
    assert first.status_code == 200, first.text
    assert "Idempotent-Replayed" not in first.headers
    events = _count(env, m.AuditEvent)
    again = _sign(env, rid, art, KEY)
    assert again.status_code == 200, again.text
    assert again.headers["Idempotent-Replayed"] == "true"
    assert again.json() == first.json()
    assert _count(env, m.Approval, m.Approval.revision_id == rid) == 1
    assert _count(env, m.AuditEvent) == events
    # The password is not part of the fingerprint: a replay with a different one still replays.
    assert _sign(env, rid, art, KEY, password=WRONG).json() == first.json()
    # Without the key, the same request is a NEW attempt and the state machine refuses it.
    r = _sign(env, rid, art, "another-key-000000001")
    assert r.status_code == 409 and r.json()["error"]["code"] == "WRONG_STAGE"


def test_reusing_a_key_for_a_different_request_is_refused(env: Env) -> None:
    _, rid, art = to_pending_ra(env)
    env.as_user("ra")
    assert _sign(env, rid, art, KEY).status_code == 200
    r = _sign(env, rid, art, KEY, reason="a different reason")
    assert r.status_code == 422 and r.json()["error"]["code"] == "IDEMPOTENCY_KEY_REUSED"
    env.as_user("qa")
    r = env.c.post(f"/api/v1/labels/{rid}/release", headers={"Idempotency-Key": KEY})
    # Keys are per user: QA has never used KEY, so this is QA's own first use (gate refuses).
    assert r.status_code == 409 and r.json()["error"]["code"] == "GATE_BLOCKED"


def test_failed_actions_leave_no_key(env: Env) -> None:
    """A failed sign or a refused release stores no key, so the client may retry with it. The
    refused release still keeps its RELEASE_REFUSED ledger entry (FR-54)."""
    _, rid, art = to_pending_ra(env)
    env.as_user("ra")
    keys = _keys(env)
    r = _sign(env, rid, art, KEY, password=WRONG)
    assert r.status_code == 401 and r.json()["error"]["code"] == "SIGNATURE_FAILED"
    assert _keys(env) == keys
    assert _sign(env, rid, art, KEY).status_code == 200  # same key, now succeeds

    env.as_user("qa")
    refused = _count(env, m.AuditEvent, m.AuditEvent.event_type == "RELEASE_REFUSED")
    r = env.c.post(f"/api/v1/labels/{rid}/release", headers={"Idempotency-Key": KEY})
    assert r.status_code == 409 and r.json()["error"]["code"] == "GATE_BLOCKED"
    assert _count(env, m.AuditEvent, m.AuditEvent.event_type == "RELEASE_REFUSED") == refused + 1
    with env.db() as s:
        assert s.get(m.IdempotencyKey, ("qa", KEY)) is None


def test_retried_release_replays(env: Env) -> None:
    _, rid, _ = to_approved(env)
    env.as_user("qa")
    first = env.c.post(f"/api/v1/labels/{rid}/release", headers={"Idempotency-Key": KEY})
    assert first.status_code == 200 and first.json()["status"] == "RELEASED", first.text
    events = _count(env, m.AuditEvent)
    again = env.c.post(f"/api/v1/labels/{rid}/release", headers={"Idempotency-Key": KEY})
    assert again.status_code == 200 and again.headers["Idempotent-Replayed"] == "true"
    assert again.json() == first.json()
    assert _count(env, m.AuditEvent) == events
    assert release(env, rid).status_code == 409  # a NEW release attempt is still refused


def test_retried_commit_replays(env: Env) -> None:
    """Own environment: a second open change would be CHANGE_IN_FLIGHT (ADR-021 d)."""
    env.as_user("engineer")
    sim = env.c.post("/api/v1/changes/simulate", json={"change": DEMO_A}).json()
    cid = sim["change_id"]
    one = env.c.post(f"/api/v1/changes/{cid}/commit", headers={"Idempotency-Key": KEY})
    two = env.c.post(f"/api/v1/changes/{cid}/commit", headers={"Idempotency-Key": KEY})
    assert one.status_code == two.status_code == 200 and one.json() == two.json()
    assert _count(env, m.EcoRecord, m.EcoRecord.change_request_id == cid) == 1


def test_interrupted_key_reports_in_progress(env: Env) -> None:
    """A key stored with no reply (action committed, reply lost) is never re-run."""
    _, rid, art = to_pending_ra(env)
    env.as_user("ra")
    from labeltwin_api.idempotency import fingerprint

    payload = {"decision": "APPROVE", "reason": "checked for the demo", "artifact_hash": art}
    with env.db() as s:
        s.add(
            m.IdempotencyKey(
                user_id="ra",
                key=KEY,
                scope=f"approval.decision:{rid}",
                request_hash=fingerprint(f"approval.decision:{rid}", payload),
            )
        )
        s.commit()
    r = _sign(env, rid, art, KEY)
    assert r.status_code == 409 and r.json()["error"]["code"] == "IDEMPOTENCY_IN_PROGRESS"
    assert _count(env, m.Approval, m.Approval.revision_id == rid) == 0


def test_demo_reset_clears_keys(env: Env) -> None:
    to_pending_ra(env)
    assert _keys(env) > 0
    env.as_user("operator")
    assert env.c.post("/api/v1/demo/seed").status_code == 200
    assert _keys(env) == 0


# ---- failed-password limiter (login + signing share one count per user) ----


def _login(e: Env, uid: str, password: str) -> Any:
    return e.c.post("/api/v1/auth/login", json={"user_id": uid, "password": password})


def test_login_locks_after_five_failures_then_recovers(env: Env) -> None:
    """FR-51: the 6th attempt is refused even with the right password, with Retry-After;
    after the window it works again."""
    now = _fake_clock(env)
    for _ in range(5):
        assert _login(env, "ra", "wrong").json()["error"]["code"] == "LOGIN_FAILED"
    r = _login(env, "ra", TEST_PASSWORD)
    assert r.status_code == 429 and r.json()["error"]["code"] == "TOO_MANY_ATTEMPTS"
    assert r.headers["Retry-After"] == "900"
    now[0] += 600
    assert _login(env, "ra", TEST_PASSWORD).headers["Retry-After"] == "300"
    now[0] += 301
    assert _login(env, "ra", TEST_PASSWORD).status_code == 200
    assert _login(env, "qa", TEST_PASSWORD).status_code == 200  # other users never affected


def test_unknown_user_ids_lock_the_same_way(env: Env) -> None:
    """No user enumeration: an unknown ID answers exactly like a real one."""
    _fake_clock(env)
    for uid in ("ra", "nobody"):
        for _ in range(5):
            assert _login(env, uid, "wrong").status_code == 401
        assert _login(env, uid, "wrong").status_code == 429


def test_success_resets_the_count(env: Env) -> None:
    _fake_clock(env)
    for _ in range(4):
        _login(env, "ra", "wrong")
    assert _login(env, "ra", TEST_PASSWORD).status_code == 200
    for _ in range(4):
        _login(env, "ra", "wrong")
    assert _login(env, "ra", TEST_PASSWORD).status_code == 200


def test_signing_password_failures_share_the_login_limit(env: Env) -> None:
    """FR-51/FR-52: password re-entry at signing cannot be used to guess passwords."""
    _, rid, art = to_pending_ra(env)
    env.as_user("ra")
    _fake_clock(env)
    for i in range(5):
        r = _sign(env, rid, art, f"wrong-pw-attempt-{i:04d}", password=WRONG)
        assert r.json()["error"]["code"] == "SIGNATURE_FAILED"
    r = _sign(env, rid, art, idem()["Idempotency-Key"])  # right password, still locked
    assert r.status_code == 429 and r.json()["error"]["code"] == "TOO_MANY_ATTEMPTS"
    assert _count(env, m.Approval, m.Approval.revision_id == rid) == 0
    env.c.cookies.clear()
    assert _login(env, "ra", TEST_PASSWORD).status_code == 429
