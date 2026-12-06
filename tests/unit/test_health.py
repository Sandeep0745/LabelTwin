from alembic.script import ScriptDirectory
from fastapi.testclient import TestClient

from labeltwin_api.config import SAFETY_NOTICE
from tests.conftest import TEST_DB, alembic_config


def test_health_ok_on_migrated_db(client: TestClient) -> None:
    """Phase 0 exit test: /health reports a reachable DB at the latest schema revision."""
    head = ScriptDirectory.from_config(alembic_config("sqlite://")).get_current_head()
    resp = client.get("/health")
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "ok"
    dialect = "postgresql" if TEST_DB == "postgres" else "sqlite"
    assert body["database"] == {"status": "ok", "dialect": dialect, "schema_revision": head}


def test_health_shows_safety_notice_and_ai_off(client: TestClient) -> None:
    """FR-60, FR-74: AI off by default; the PROJECT.md §0 safety wording is exposed."""
    body = client.get("/health").json()
    assert body["safety_notice"] == SAFETY_NOTICE
    assert body["ai_requests_enabled"] is False
    assert body["demo_data_only"] is True
