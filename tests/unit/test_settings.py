from labeltwin_api.config import REPO_ROOT, Settings


def test_cors_origins_parsed_from_comma_list() -> None:
    s = Settings(cors_allow_origins="http://localhost:5173, https://example.test ,")
    assert s.cors_origins == ["http://localhost:5173", "https://example.test"]


def test_relative_sqlite_path_resolves_to_repo_root() -> None:
    """ADR-002: the default SQLite file lives in the repo root, whatever the working directory."""
    s = Settings(database_url="sqlite:///./labeltwin.db")
    assert s.resolved_database_url == f"sqlite:///{(REPO_ROOT / 'labeltwin.db').as_posix()}"


def test_postgres_url_passes_through_unchanged() -> None:
    url = "postgresql+psycopg://u:p@db:5432/labeltwin"
    assert Settings(database_url=url).resolved_database_url == url
