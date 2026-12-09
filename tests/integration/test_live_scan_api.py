"""Live scanner API: test labels are judged against the approved artwork, nothing stored."""

from collections.abc import Iterator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine, func, select
from sqlalchemy.orm import Session, sessionmaker

from labeltwin.rules.loader import load_dataset
from labeltwin_api.db import models as m
from labeltwin_api.db.session import get_session
from labeltwin_api.deps import get_store
from labeltwin_api.main import create_app
from labeltwin_api.seed import seed_demo
from labeltwin_api.storage import LocalArtifactStore
from tests.conftest import CSRF, add_demo_users, idem, login

JPEG = {"Content-Type": "image/jpeg"}


@pytest.fixture
def env(migrated_engine: Engine, tmp_path: Path) -> Iterator[tuple[TestClient, Session, str]]:
    """A pouch label drafted for a shelf-life change, so there is a label from before the change."""
    factory = sessionmaker(bind=migrated_engine, expire_on_commit=False)
    with factory() as s:
        seed_demo(s, load_dataset(), reset=False)
        add_demo_users(s)

    def _session() -> Iterator[Session]:
        with factory() as sess:
            yield sess

    app = create_app()
    app.dependency_overrides[get_session] = _session
    app.dependency_overrides[get_store] = lambda: LocalArtifactStore(tmp_path / "store")
    with TestClient(app, headers=CSRF) as c, factory() as s:
        login(c, "engineer")
        change = {"type": "facts", "skus": ["CVC-7020-15-3L"], "set": {"shelf_life_months": 30}}
        sim = c.post(
            "/api/v1/changes/simulate",
            json={"change": change, "effective_at": "2026-11-25T00:00:00Z"},
        ).json()
        cid = sim["change_id"]
        assert c.post(f"/api/v1/changes/{cid}/commit", headers=idem()).status_code == 200
        revs = c.post(f"/api/v1/changes/{cid}/draft-labels").json()["revisions"]
        rev = next(r["revision_id"] for r in revs if r["variant_id"].endswith(":unit:EU-de"))
        yield c, s, rev


def test_every_test_label_gets_the_right_answer_and_nothing_is_recorded(
    env: tuple[TestClient, Session, str],
) -> None:
    c, s, rev = env
    login(c, "operator")
    target = c.get(f"/api/v1/live-scan/{rev}").json()
    assert target["codes"]["17"] == "290530" and "not line clearance" in target["notice"]
    assert next(e for e in target["elements"] if e["key"] == "BARCODE_TEXT")["text"]
    events = s.scalar(select(func.count()).select_from(m.AuditEvent))
    wrong = {
        "match": set(),
        "previous": {"UDI_DI", "BARCODE_TEXT"},
        "missing": {"SINGLE_USE_STATEMENT"},
        "symbol": {"STERILE_INDICATION"},
        "lot": {"BARCODE_TEXT"},
    }
    assert [t["id"] for t in target["tests"]] == list(wrong)
    for kind, expected in wrong.items():
        photo = c.get(f"/api/v1/live-scan/{rev}/test-photo/{kind}")
        assert photo.headers["content-type"] == "image/jpeg"
        seen = c.post(f"/api/v1/live-scan/{rev}/frame", content=photo.content, headers=JPEG).json()
        assert seen["step"] == "CHECKED" and seen["other_product"] is None
        red = {e["key"] for e in seen["elements"] if e["state"] == "DIFFERENT"}
        assert red == expected, kind
        dates = [(d["expected"], d["seen"]) for d in seen["code_differences"]]
        assert dates == ([("290530", "281130")] if kind == "previous" else [])
    sheet = c.get(f"/api/v1/live-scan/{rev}/test-sheet.pdf")
    assert sheet.content.startswith(b"%PDF")
    s.expire_all()
    assert s.scalar(select(func.count()).select_from(m.AuditEvent)) == events


def test_another_pack_is_named_and_bad_requests_are_refused(
    env: tuple[TestClient, Session, str],
) -> None:
    c, s, rev = env
    shelf = s.scalars(
        select(m.LabelRevision.id).where(
            m.LabelRevision.variant_id == "CVC-7020-15-3L:shelf:EU-de",
            m.LabelRevision.artifact_hash.is_not(None),
        )
    ).one()
    photo = c.get(f"/api/v1/live-scan/{shelf}/test-photo/match").content
    seen = c.post(f"/api/v1/live-scan/{rev}/frame", content=photo, headers=JPEG).json()
    assert seen["other_product"] == "CVC-7020-15-3L shelf box"
    assert next(e for e in seen["elements"] if e["key"] == "UDI_DI")["state"] == "DIFFERENT"

    frame = f"/api/v1/live-scan/{rev}/frame"
    assert c.post(frame, content=b"no picture", headers=JPEG).status_code == 422
    assert c.post(frame, content=b"x" * (4 * 1024 * 1024 + 1), headers=JPEG).status_code == 422
    assert c.get(f"/api/v1/live-scan/{rev}/test-photo/nothing").status_code == 404
    assert c.get("/api/v1/live-scan/rev-missing").status_code == 404
    c.post("/api/v1/auth/logout")
    assert c.get(f"/api/v1/live-scan/{rev}").status_code == 401
    assert c.post(frame, content=photo, headers=JPEG).status_code == 401
