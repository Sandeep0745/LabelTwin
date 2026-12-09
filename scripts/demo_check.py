"""Demo rehearsal check (Phase 8 exit test: two clean runs + one deliberate failure, no hidden
manual steps), fully OFFLINE: every socket connection is refused for the whole run.

Each run uses a fresh temporary SQLite database and artifact store (your dev database is never
touched) and drives the real FastAPI app through the 110-second storyboard (PROJECT.md §8.4):
Demo A simulate -> commit -> draft -> verify -> judge fault refused -> RA -> QA -> release ->
trace -> evidence pack -> audit chain. Run 3 is the deliberate failure: phrases back in DRAFT, so
verification must block and release must be refused.

Usage: uv run python scripts/demo_check.py
"""

import dataclasses
import socket
import sys
import tempfile
import uuid
from collections.abc import Iterator
from pathlib import Path
from typing import Any

from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session, sessionmaker

from labeltwin.domain.catalog import PhraseLibrary
from labeltwin.domain.enums import Role
from labeltwin.evidence.pack import verify_pack
from labeltwin.rules.loader import Dataset, load_dataset
from labeltwin_api.auth import hash_password
from labeltwin_api.config import REPO_ROOT, Settings, get_settings
from labeltwin_api.db import models as m
from labeltwin_api.db.session import get_session, make_engine
from labeltwin_api.deps import get_dataset, get_store
from labeltwin_api.main import create_app
from labeltwin_api.seed import seed_demo
from labeltwin_api.storage import LocalArtifactStore

PASSWORD = "rehearsal-only-password"  # noqa: S105  (throwaway accounts in a temp database)
CSRF = {"X-LabelTwin-CSRF": "1"}


def _idem() -> dict[str, str]:
    """Fresh Idempotency-Key for sign/release/commit (ADR-019)."""
    return {"Idempotency-Key": uuid.uuid4().hex}


DEMO_A = {"type": "facts", "skus": "all", "set": {"mri_safety": "MR Conditional"}}


LOOPBACK = {"127.0.0.1", "::1", "localhost"}


def _offline() -> None:
    """Refuse every connection except loopback (Windows' asyncio creates a loopback socket pair
    internally); nothing can leave the machine."""
    real_connect = socket.socket.connect

    def connect(self: socket.socket, address: Any) -> None:
        host = address[0] if isinstance(address, tuple) else str(address)
        if host not in LOOPBACK:
            raise OSError(f"network disabled for the demo check ({host})")
        real_connect(self, address)

    def create_connection(address: Any, *_a: Any, **_k: Any) -> socket.socket:
        raise OSError(f"network disabled for the demo check ({address[0]})")

    socket.socket.connect = connect  # type: ignore[method-assign]
    socket.create_connection = create_connection  # type: ignore[assignment]


def _drafted(ds: Dataset) -> Dataset:
    raw = ds.library.model_dump(mode="json")
    for p in raw["phrases"]:
        for t in p["translations"].values():
            t.update(status="DRAFT_PENDING_REVIEW", reviewed_by=None, reviewer_kind="human")
    return dataclasses.replace(ds, library=PhraseLibrary.model_validate(raw))


def _app(tmp: Path, ds: Dataset) -> tuple[TestClient, Any]:
    url = f"sqlite:///{(tmp / 'demo.db').as_posix()}"
    cfg = Config(str(REPO_ROOT / "alembic.ini"))
    cfg.set_main_option("sqlalchemy.url", url)
    cfg.attributes["configure_logger"] = False
    command.upgrade(cfg, "head")
    engine = make_engine(url)
    factory = sessionmaker(bind=engine, expire_on_commit=False)
    with factory() as s:
        seed_demo(s, load_dataset(), reset=False)
        pw = hash_password(PASSWORD)
        for uid, role in (("engineer", Role.ENGINEER), ("ra", Role.RA), ("qa", Role.QA)):
            s.add(m.User(id=uid, role=role, display_name=f"Demo {uid}", password_hash=pw))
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
    return TestClient(app, headers=CSRF), engine


def storyboard(ds: Dataset, expect_release: bool) -> dict[str, Any]:
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d:
        client, engine = _app(Path(d), ds)
        try:
            with client as c:
                return _walk(c, expect_release)
        finally:
            engine.dispose()  # release the SQLite file so the temp folder can be deleted


def _walk(c: TestClient, expect_release: bool) -> dict[str, Any]:
    steps: list[str] = []

    def step(ok: bool, text: str) -> None:
        steps.append(f"  {'ok ' if ok else 'FAIL'} {text}")
        if not ok:
            print("\n".join(steps))
            raise AssertionError(text)

    def as_user(uid: str) -> None:
        r = c.post("/api/v1/auth/login", json={"user_id": uid, "password": PASSWORD})
        step(r.status_code == 200, f"sign in as {uid}")

    as_user("engineer")
    sim = c.post(
        "/api/v1/changes/simulate",
        json={"change": DEMO_A, "effective_at": "2026-11-25T00:00:00Z"},
    ).json()
    step(len(sim["affected"]) == 8, f"Demo A impact: {len(sim['affected'])}/32 variants")
    cid = sim["change_id"]
    committed = c.post(f"/api/v1/changes/{cid}/commit", headers=_idem())
    step(committed.status_code == 200, "commit impact, ECO")
    revs = c.post(f"/api/v1/changes/{cid}/draft-labels").json()["revisions"]
    step(len(revs) == 8, "8 labels drafted")
    rid = next(r["revision_id"] for r in revs if r["variant_id"].endswith(":unit:US-en"))
    v = c.post(f"/api/v1/labels/{rid}/verify").json()
    step(bool(v["decoded"]), f"verify: {v['verdict']}, barcode {v['decoded']['elements']}")
    inj = c.post("/api/v1/sandbox/inject", json={"revision_id": rid, "fault": "CORRUPT_GTIN"})
    step(inj.json()["gate"]["allowed"] is False, "judge fault CORRUPT_GTIN: release refused")
    if not expect_release:
        step(v["status"] == "NEEDS_CORRECTION", "draft phrases block verification")
        as_user("qa")
        r = c.post(f"/api/v1/labels/{rid}/release", headers=_idem())
        codes = {x["code"] for x in r.json()["error"]["details"]["reasons"]}
        step("UNAPPROVED_PHRASE" in codes, f"release refused: {sorted(codes)}")
        return {"steps": steps, "artifact": v["artifact_hash"]}
    art = v["artifact_hash"]
    # ADR-037: the shelf carton of the same SKU releases together with the pouch.
    unit_vid = next(r["variant_id"] for r in revs if r["revision_id"] == rid)
    shelf = next(
        r["revision_id"] for r in revs if r["variant_id"] == unit_vid.replace(":unit:", ":shelf:")
    )
    shelf_art = c.post(f"/api/v1/labels/{shelf}/verify").json()["artifact_hash"]
    for uid in ("ra", "qa"):
        as_user(uid)
        body = {"decision": "APPROVE", "reason": "demo", "password": PASSWORD}
        for target, digest in ((rid, art), (shelf, shelf_art)):
            r = c.post(
                f"/api/v1/approvals/{target}/decision",
                json={**body, "artifact_hash": digest},
                headers=_idem(),
            )
            step(r.status_code == 200, f"{uid.upper()} signs {digest[:15]}…")
    r = c.post(f"/api/v1/labels/{rid}/release", headers=_idem())
    step(r.json().get("status") == "RELEASED", "release through the gate")
    step(r.json().get("released_with") == [shelf], "shelf carton released together (ADR-037)")
    t = c.get(f"/api/v1/labels/{rid}/trace/MR_CONDITIONS_STATEMENT").json()
    step(t["missing_links"] == [], "trace complete: element > rule > source > fact > approvals")
    pack = c.get(f"/api/v1/evidence/{rid}/download").content
    step(verify_pack(pack) == [], f"evidence pack verifies ({len(pack) // 1024} KB)")
    step(c.get("/api/v1/audit/verify-chain").json()["ok"], "audit chain intact")
    return {"steps": steps, "artifact": art}


def main() -> int:
    _offline()
    ds = load_dataset()
    runs = [
        ("clean run 1", ds, True),
        ("clean run 2", ds, True),
        ("deliberate failure (phrases in DRAFT)", _drafted(ds), False),
    ]
    results = []
    for name, data, release in runs:
        print(name)
        try:
            out = storyboard(data, release)
        except AssertionError as exc:
            print("\n".join(getattr(exc, "steps", [])) or f"  FAIL {exc}")
            return 1
        print("\n".join(out["steps"]))
        results.append(out)
    same = results[0]["artifact"] == results[1]["artifact"]
    print(f"clean runs produced the same artifact hash: {same}")
    print("network: every non-loopback connection was refused for the whole check")
    return 0 if same else 1


if __name__ == "__main__":
    sys.exit(main())
