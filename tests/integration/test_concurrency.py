"""Concurrency (PROJECT.md §5.3, §6.1; ADR-019; invariant I-6): requests that really run in
parallel threads, each with its own client and DB session, against one app and one database.

Whatever the interleaving, a revision is released or signed at most once, a key is acted on at
most once, and every refusal leaves the ledger chain intact. The tests assert outcomes that hold
under any scheduling, so they are not timing-dependent; they do not prove the absence of every
race (SQLite serialises writers; PostgreSQL runs are `scripts/dev.py test-pg`)."""

import threading
from collections import Counter
from collections.abc import Callable
from typing import Any

from fastapi.testclient import TestClient
from sqlalchemy import func, select

from labeltwin_api.db import models as m
from tests.conftest import CSRF, TEST_PASSWORD, idem, login
from tests.integration.conftest import Env
from tests.integration.test_governance_api import to_approved, to_pending_ra

N = 6


def _parallel(e: Env, uid: str, call: Callable[[TestClient, int], Any]) -> list[Any]:
    """Run `call` N times at once, each on its own signed-in client; return the responses."""
    clients = []
    for _ in range(N):
        c = TestClient(e.app, headers=CSRF)
        c.__enter__()
        login(c, uid)
        clients.append(c)
    start = threading.Barrier(N)
    out: list[Any] = [None] * N

    def run(i: int) -> None:
        start.wait()
        try:
            out[i] = call(clients[i], i)
        except Exception as exc:  # noqa: BLE001  (surfaced by the assertions below)
            out[i] = exc

    threads = [threading.Thread(target=run, args=(i,)) for i in range(N)]
    for t in threads:
        t.start()
    for t in threads:
        t.join(timeout=120)
    for c in clients:
        c.__exit__(None, None, None)
    assert all(not isinstance(r, Exception) for r in out), out
    return out


def _count(e: Env, model: Any, *where: Any) -> int:
    with e.db() as s:
        return s.scalar(select(func.count()).select_from(model).where(*where)) or 0


def _chain_ok(e: Env) -> None:
    e.as_user("qa")
    r = e.c.get("/api/v1/audit/verify-chain")
    assert r.status_code == 200 and r.json()["ok"] is True, r.text


def test_parallel_releases_with_different_keys_release_once(env: Env) -> None:
    """Six QA clicks at once (fresh keys): one RELEASED, the rest refused, one RELEASED event."""
    _, rid, _ = to_approved(env)
    rs = _parallel(env, "qa", lambda c, _: c.post(f"/api/v1/labels/{rid}/release", headers=idem()))
    codes = Counter(r.status_code for r in rs)
    assert codes[200] == 1, [(r.status_code, r.text[:200]) for r in rs]
    assert codes[200] + codes[409] == N
    with env.db() as s:
        assert s.get(m.LabelRevision, rid).status == "RELEASED"
    # The pouch/carton pair releases together (ADR-037): one RELEASED event per revision.
    per_rev = _count(
        env,
        m.AuditEvent,
        m.AuditEvent.event_type == "RELEASED",
        m.AuditEvent.entity_ref == f"revision:{rid}",
    )
    assert per_rev == 1
    _chain_ok(env)


def test_parallel_releases_with_one_key_act_once(env: Env) -> None:
    """A retry storm on one key: one action; the others replay it or report in progress."""
    _, rid, _ = to_approved(env)
    key = "storm-key-000000000001"
    rs = _parallel(
        env,
        "qa",
        lambda c, _: c.post(f"/api/v1/labels/{rid}/release", headers={"Idempotency-Key": key}),
    )
    ok = [r for r in rs if r.status_code == 200]
    assert ok and all(r.json()["status"] == "RELEASED" for r in ok)
    fresh = [r for r in ok if r.headers.get("Idempotent-Replayed") != "true"]
    assert len(fresh) == 1, [(r.status_code, r.headers, r.text[:120]) for r in rs]
    for r in rs:
        if r.status_code != 200:
            assert r.status_code == 409, r.text
            assert r.json()["error"]["code"] in {"IDEMPOTENCY_IN_PROGRESS", "WRONG_STAGE"}
    assert _count(env, m.IdempotencyKey, m.IdempotencyKey.key == key) == 1
    _chain_ok(env)


def test_parallel_signatures_record_one_approval(env: Env) -> None:
    """RA signs from six tabs at once: exactly one approval and one stage move."""
    _, rid, art = to_pending_ra(env)
    body = {
        "decision": "APPROVE",
        "reason": "checked for the demo",
        "password": TEST_PASSWORD,
        "artifact_hash": art,
    }
    rs = _parallel(
        env,
        "ra",
        lambda c, _: c.post(f"/api/v1/approvals/{rid}/decision", json=body, headers=idem()),
    )
    assert Counter(r.status_code for r in rs)[200] == 1, [r.text[:160] for r in rs]
    assert all(r.status_code in (200, 409) for r in rs)
    assert _count(env, m.Approval, m.Approval.revision_id == rid) == 1
    with env.db() as s:
        assert s.get(m.LabelRevision, rid).status == "PENDING_QA"
    _chain_ok(env)


def test_parallel_conflicting_decisions_cannot_both_win(env: Env) -> None:
    """APPROVE and REJECT at the same moment: one wins; the revision ends in that one's state."""
    _, rid, art = to_pending_ra(env)

    def decide(c: TestClient, i: int) -> Any:
        body = {
            "decision": "APPROVE" if i % 2 == 0 else "REJECT",
            "reason": "parallel decision test",
            "password": TEST_PASSWORD,
            "artifact_hash": art,
        }
        return c.post(f"/api/v1/approvals/{rid}/decision", json=body, headers=idem())

    rs = _parallel(env, "ra", decide)
    winners = [r for r in rs if r.status_code == 200]
    assert len(winners) == 1, [r.text[:160] for r in rs]
    assert _count(env, m.Approval, m.Approval.revision_id == rid) == 1
    with env.db() as s:
        assert s.get(m.LabelRevision, rid).status == winners[0].json()["status"]
    _chain_ok(env)
