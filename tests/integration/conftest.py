"""Shared integration fixtures: a seeded app with demo users, a temp artifact store and helpers
to act as a given user (used by the Phase 4, 5 and 6 API tests)."""

import dataclasses
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine
from sqlalchemy.orm import Session, sessionmaker

from labeltwin.rules.loader import Dataset, load_dataset
from labeltwin_api.config import Settings, get_settings
from labeltwin_api.deps import get_dataset, get_store
from labeltwin_api.main import create_app
from labeltwin_api.seed import seed_demo
from labeltwin_api.storage import LocalArtifactStore
from tests.conftest import CSRF, add_demo_users, login


@pytest.fixture(scope="module")
def base_ds() -> Dataset:
    return load_dataset()


@dataclasses.dataclass
class Env:
    c: TestClient
    app: Any
    factory: sessionmaker[Session]
    store_root: Path

    def use(self, ds: Dataset) -> None:
        self.app.dependency_overrides[get_dataset] = lambda: ds

    def as_user(self, uid: str) -> None:
        login(self.c, uid)

    def db(self) -> Session:
        return self.factory()


@pytest.fixture
def no_recordings(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    """Only the hand-written fixtures answer, not the real answers in artifacts/ai_runs."""
    from labeltwin_api.ai_recorded import ReplayProvider
    from labeltwin_api.services import aodcl

    monkeypatch.setattr(aodcl, "ReplayProvider", lambda f: ReplayProvider(f, tmp_path / "none"))


@pytest.fixture
def env(migrated_engine: Engine, base_ds: Dataset, tmp_path: Path) -> Iterator[Env]:
    from labeltwin_api.db.session import get_session

    factory = sessionmaker(bind=migrated_engine, expire_on_commit=False)
    with factory() as s:
        seed_demo(s, base_ds, reset=False)
        add_demo_users(s)

    def _session() -> Iterator[Session]:
        with factory() as sess:
            yield sess

    app = create_app()
    app.dependency_overrides[get_session] = _session
    app.dependency_overrides[get_dataset] = lambda: base_ds
    app.dependency_overrides[get_store] = lambda: LocalArtifactStore(tmp_path / "store")
    app.dependency_overrides[get_settings] = lambda: Settings(app_env="test")
    with TestClient(app, headers=CSRF) as c:
        yield Env(c, app, factory, tmp_path / "store")
