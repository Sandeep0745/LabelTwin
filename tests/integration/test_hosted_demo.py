"""Hosted demo (phase 6, ADR-057): the API serves the built web app when asked to, and only then."""

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from labeltwin_api.config import get_settings
from labeltwin_api.main import create_app


@pytest.fixture
def web(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    (tmp_path / "index.html").write_text("<html><body>LabelTwin web</body></html>", "utf-8")
    (tmp_path / "app.js").write_text("console.log(1)", "utf-8")
    monkeypatch.setenv("WEB_DIST_DIR", str(tmp_path))
    get_settings.cache_clear()
    yield tmp_path
    get_settings.cache_clear()


def test_the_api_serves_the_web_app_and_keeps_its_own_routes(web: Path) -> None:
    with TestClient(create_app()) as client:
        assert "LabelTwin web" in client.get("/").text
        assert client.get("/app.js").text == "console.log(1)"
        health = client.get("/health")
        assert health.headers["content-type"].startswith("application/json")
        assert health.json()["app_env"]
        assert client.get("/api/v1/nothing-here").status_code == 404
        assert "LabelTwin web" not in client.get("/api/v1/nothing-here").text


def test_without_the_setting_nothing_is_served_at_root(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("WEB_DIST_DIR", raising=False)
    get_settings.cache_clear()
    with TestClient(create_app()) as client:
        assert client.get("/").status_code == 404
    get_settings.cache_clear()
