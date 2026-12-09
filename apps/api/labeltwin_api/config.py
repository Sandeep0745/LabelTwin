"""Application settings from environment variables or a local .env file (deployment.md §4)."""

from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

REPO_ROOT = Path(__file__).resolve().parents[3]

# Exact wording from PROJECT.md §0; shown on every screen and in API metadata.
SAFETY_NOTICE = (
    "Engineering prototype using synthetic/public test data. Checks selected, reviewed rules "
    "only. Not validated for regulated use and does not certify medical-device compliance."
)


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=REPO_ROOT / ".env", env_file_encoding="utf-8", extra="ignore"
    )

    app_env: str = "development"
    demo_data_only: bool = True
    database_url: str = "sqlite:///./labeltwin.db"
    artifact_dir: str = "./artifacts"
    ai_requests_enabled: bool = False
    # Phase 6: a live model is used only if ALL of these are set (user confirms a free model)
    ai_provider: str = "gemini"
    gemini_api_key: str = ""
    gemini_model: str = ""
    ai_daily_call_cap: int = 0
    # Hosted demo (ADR-057): a folder with the built web app (apps/web/dist). The API then serves
    # it at "/", so one container is the whole demo. Empty = off (the dev server serves the web).
    web_dist_dir: str = ""
    # Regulation watch (FR-77): checks the official sources by itself while the API runs. 0 = off.
    regulation_watch_minutes: int = 1440
    # Off: only versions already saved are compared. On: eCFR and the EU Publications Office are
    # asked for a newer text first (read-only public pages; nothing about the products is sent).
    regulation_fetch_enabled: bool = False
    cors_allow_origins: str = "http://localhost:5173"
    ruleset_mode: str = "demo_approved_only"
    allow_public_demo_reset: bool = False
    # Phase 4 auth (ADR-011). Empty/placeholder secret = random per process (development only).
    session_secret: str = ""
    session_ttl_hours: int = 8
    cookie_secure: bool = False  # set true behind HTTPS (Phase 8)
    # Failed-password limiter (ADR-019): login and signing re-entry share one count per user.
    password_max_failures: int = 5
    password_window_minutes: int = 15

    @property
    def cors_origins(self) -> list[str]:
        return [o.strip() for o in self.cors_allow_origins.split(",") if o.strip()]

    @property
    def resolved_database_url(self) -> str:
        """Resolve relative SQLite paths against the repo root, not the current directory."""
        prefix = "sqlite:///./"
        if self.database_url.startswith(prefix):
            rel = self.database_url.removeprefix(prefix)
            return f"sqlite:///{(REPO_ROOT / rel).as_posix()}"
        return self.database_url


@lru_cache
def get_settings() -> Settings:
    return Settings()
