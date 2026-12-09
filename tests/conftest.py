"""Shared fixtures: each test gets a fresh, migrated database (SQLite by default; PostgreSQL with
LABELTWIN_TEST_DB=postgres)."""

import os
import uuid
from collections.abc import Iterator
from functools import lru_cache
from pathlib import Path
from typing import Any

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import Engine
from sqlalchemy.orm import Session, sessionmaker

from labeltwin_api.config import REPO_ROOT, Settings, get_settings
from labeltwin_api.db.session import get_session, make_engine

# Tests never call a model, whatever the developer's .env says: on 8 Dec a .env with AI switched on
# made tests call Gemini. Environment variables win over .env, here and in child processes.
os.environ.update(
    AI_REQUESTS_ENABLED="false", GEMINI_API_KEY="", GEMINI_MODEL="", AI_DAILY_CALL_CAP="0"
)
os.environ.update(REGULATION_WATCH_MINUTES="0", REGULATION_FETCH_ENABLED="false")


def alembic_config(url: str) -> Config:
    cfg = Config(str(REPO_ROOT / "alembic.ini"))
    cfg.set_main_option("sqlalchemy.url", url)
    cfg.attributes["configure_logger"] = False
    return cfg


# LABELTWIN_TEST_DB=postgres runs every DB test on a real local PostgreSQL started from the pip
# package `pgserver` (dev-only; Phase 8): one server per session, a fresh database per test.
TEST_DB = os.environ.get("LABELTWIN_TEST_DB", "sqlite")


@pytest.fixture(scope="session")
def _pg_server(tmp_path_factory: pytest.TempPathFactory) -> Iterator[Any]:
    import pgserver

    srv = pgserver.get_server(tmp_path_factory.mktemp("pgdata"), cleanup_mode="stop")
    yield srv


@pytest.fixture
def db_url(tmp_path: Path, request: pytest.FixtureRequest) -> Iterator[str]:
    if TEST_DB != "postgres":
        yield f"sqlite:///{(tmp_path / 'test.db').as_posix()}"
        return
    import psycopg

    base = request.getfixturevalue("_pg_server").get_uri()
    name = f"t_{uuid.uuid4().hex[:12]}"
    with psycopg.connect(base, autocommit=True) as conn:
        conn.execute(f'CREATE DATABASE "{name}"')
    yield base.replace("postgresql://", "postgresql+psycopg://", 1).rsplit("/", 1)[0] + "/" + name
    with psycopg.connect(base, autocommit=True) as conn:
        conn.execute(f'DROP DATABASE IF EXISTS "{name}" WITH (FORCE)')


@pytest.fixture
def migrated_engine(db_url: str) -> Iterator[Engine]:
    command.upgrade(alembic_config(db_url), "head")
    engine = make_engine(db_url)
    yield engine
    engine.dispose()


@pytest.fixture
def client(migrated_engine: Engine, db_url: str) -> Iterator[TestClient]:
    from labeltwin_api.main import create_app

    def _session() -> Iterator[Session]:
        with sessionmaker(bind=migrated_engine, expire_on_commit=False)() as s:
            yield s

    app = create_app()
    app.dependency_overrides[get_settings] = lambda: Settings(database_url=db_url)
    app.dependency_overrides[get_session] = _session
    with TestClient(app) as c:
        yield c


# ---- Phase 4: demo accounts and sign-in for API tests (synthetic, test-only credentials) ----

TEST_PASSWORD = "local-test-password"  # noqa: S105  (synthetic test accounts only)
CSRF = {"X-LabelTwin-CSRF": "1"}


def idem() -> dict[str, str]:
    """A fresh Idempotency-Key header (ADR-019) for sign, release and commit calls."""
    return {"Idempotency-Key": uuid.uuid4().hex}


DEMO_ROLES = {
    "engineer": "ENGINEER",
    "ra": "RA",
    "qa": "QA",
    "qa2": "QA",
    "auditor": "AUDITOR",
    "operator": "OPERATOR",
}


@lru_cache
def _test_hash() -> str:
    from labeltwin_api.auth import hash_password

    return hash_password(TEST_PASSWORD)  # argon2 is slow on purpose: hash once per run


def add_demo_users(session: Session) -> None:
    from labeltwin.domain.enums import Role
    from labeltwin_api.db import models as m

    for uid, role in DEMO_ROLES.items():
        if session.get(m.User, uid) is None:
            session.add(
                m.User(
                    id=uid, role=Role(role), display_name=f"Test {uid}", password_hash=_test_hash()
                )
            )
    session.commit()


def login(c: TestClient, user_id: str, password: str = TEST_PASSWORD) -> None:
    r = c.post("/api/v1/auth/login", json={"user_id": user_id, "password": password}, headers=CSRF)
    assert r.status_code == 200, r.text
