"""Measure the Phase 4 API latencies honestly (performance_review.md §1).

Happy path (excluding human think time): simulate -> commit -> draft 8 variants -> verify ->
RA sign -> QA sign -> release -> evidence pack, through the real FastAPI app on a fresh,
seeded temporary SQLite database per run. Signing includes argon2 password re-checks.
Usage: uv run python scripts/perf_probe_api.py [--runs 5]
"""

import argparse
import os
import platform
import statistics
import tempfile
import time
import uuid
from collections.abc import Iterator
from pathlib import Path

from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session, sessionmaker

from labeltwin.domain.enums import Role
from labeltwin.rules.loader import load_dataset
from labeltwin_api.auth import hash_password
from labeltwin_api.config import REPO_ROOT, Settings, get_settings
from labeltwin_api.db import models as m
from labeltwin_api.db.session import get_session, make_engine
from labeltwin_api.deps import get_dataset, get_store
from labeltwin_api.main import create_app
from labeltwin_api.seed import seed_demo
from labeltwin_api.storage import LocalArtifactStore

PASSWORD = "probe-only-password"  # noqa: S105  (throwaway accounts in a temp database)
CSRF = {"X-LabelTwin-CSRF": "1"}


def _idem() -> dict[str, str]:
    """Fresh Idempotency-Key for sign/release/commit (ADR-019)."""
    return {"Idempotency-Key": uuid.uuid4().hex}


DEMO_A = {"type": "facts", "skus": "all", "set": {"mri_safety": "MR Conditional"}}


def one_run(tmp: Path, ds: object, pw_hash: str) -> tuple[float, float]:
    url = f"sqlite:///{(tmp / 'probe.db').as_posix()}"
    cfg = Config(str(REPO_ROOT / "alembic.ini"))
    cfg.set_main_option("sqlalchemy.url", url)
    cfg.attributes["configure_logger"] = False
    command.upgrade(cfg, "head")
    engine = make_engine(url)
    factory = sessionmaker(bind=engine, expire_on_commit=False)
    with factory() as s:
        seed_demo(s, ds, reset=False)  # type: ignore[arg-type]
        for uid, role in (("engineer", Role.ENGINEER), ("ra", Role.RA), ("qa", Role.QA)):
            s.add(m.User(id=uid, role=role, display_name=uid, password_hash=pw_hash))
        s.commit()

    def _session() -> Iterator[Session]:
        with factory() as sess:
            yield sess

    app = create_app()
    app.dependency_overrides[get_session] = _session
    app.dependency_overrides[get_dataset] = lambda: ds
    app.dependency_overrides[get_store] = lambda: LocalArtifactStore(tmp / "store")
    app.dependency_overrides[get_settings] = lambda: Settings(
        app_env="test", ai_requests_enabled=False
    )
    with TestClient(app, headers=CSRF) as c:

        def as_user(uid: str) -> None:
            c.post("/api/v1/auth/login", json={"user_id": uid, "password": PASSWORD})

        t0 = time.perf_counter()
        as_user("engineer")
        cid = c.post("/api/v1/changes/simulate", json={"change": DEMO_A}).json()["change_id"]
        c.post(f"/api/v1/changes/{cid}/commit", headers=_idem())
        revs = c.post(f"/api/v1/changes/{cid}/draft-labels").json()["revisions"]
        rid = next(r["revision_id"] for r in revs if r["variant_id"].endswith(":unit:US-en"))
        # ADR-037 (6 Dec): the shelf carton of the same SKU is verified, signed and released
        # with the pouch, so this path now covers two labels (earlier probe runs: one label).
        unit_vid = next(r["variant_id"] for r in revs if r["revision_id"] == rid)
        shelf = next(
            r["revision_id"]
            for r in revs
            if r["variant_id"] == unit_vid.replace(":unit:", ":shelf:")
        )
        art = c.post(f"/api/v1/labels/{rid}/verify").json()["artifact_hash"]
        shelf_art = c.post(f"/api/v1/labels/{shelf}/verify").json()["artifact_hash"]
        for uid in ("ra", "qa"):
            as_user(uid)
            body = {"decision": "APPROVE", "reason": "probe", "password": PASSWORD}
            for target, digest in ((rid, art), (shelf, shelf_art)):
                r = c.post(
                    f"/api/v1/approvals/{target}/decision",
                    json={**body, "artifact_hash": digest},
                    headers=_idem(),
                )
                assert r.status_code == 200, r.text
        rel = c.post(f"/api/v1/labels/{rid}/release", headers=_idem())
        assert rel.json()["status"] == "RELEASED"
        t1 = time.perf_counter()
        pack = c.get(f"/api/v1/evidence/{rid}/download")
        t2 = time.perf_counter()
        assert pack.status_code == 200
    engine.dispose()
    return (t2 - t0) * 1000, (t2 - t1) * 1000


def report(name: str, ms: list[float]) -> None:
    print(
        f"{name:44} n={len(ms):2}  p50={statistics.median(ms):8.1f} ms  max={max(ms):8.1f} ms"
        + (f"  p95={statistics.quantiles(ms, n=20)[18]:8.1f} ms" if len(ms) >= 20 else "")
    )


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--runs", type=int, default=5)
    runs = ap.parse_args().runs
    ds = load_dataset()
    pw_hash = hash_password(PASSWORD)
    print(
        f"machine: {platform.platform()} | {platform.processor()} | {os.cpu_count()} logical CPUs"
        f" | Python {platform.python_version()} | fresh temp SQLite DB per run, in-process client"
    )
    happy, pack = [], []
    for _ in range(runs):
        with tempfile.TemporaryDirectory() as d:
            h, p = one_run(Path(d), ds, pw_hash)
        happy.append(h)
        pack.append(p)
    report("happy path incl. 8-variant draft + evidence", happy)
    report("evidence pack export", pack)
    from perf_probe import peak_memory_mb

    mem = peak_memory_mb()
    print(
        f"peak resident memory (API app in this process, after {runs} happy paths): "
        + (f"{mem:.0f} MB" if mem else "n/a")
    )


if __name__ == "__main__":
    main()
