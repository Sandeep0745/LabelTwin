"""FastAPI entry point. Run: python scripts/dev.py api"""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Annotated, Any

from fastapi import Depends, FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session, sessionmaker

import labeltwin
from labeltwin_api.auth import CsrfGuard, make_password_limiter
from labeltwin_api.config import SAFETY_NOTICE, Settings, get_settings
from labeltwin_api.db import get_session
from labeltwin_api.db.session import get_engine
from labeltwin_api.deps import get_dataset
from labeltwin_api.routes import (
    agent_runs,
    ai,
    benchmarks,
    catalog,
    change_prompts,
    changes,
    compliance,
    forecast,
    governance,
    label_prompts,
    labels,
    layout_suggestions,
    live_scan,
    manufacturing,
    perception_risk,
    phrase_drafts,
    release_risk,
    sources,
    translations,
)
from labeltwin_api.routes.errors import install_error_handlers
from labeltwin_api.services.phrase_drafts import with_overlay
from labeltwin_api.services.source_watch import Watch


@asynccontextmanager
async def _lifespan(_: FastAPI) -> AsyncIterator[None]:
    """Runs the regulation watch (FR-77) while the API is up."""
    settings = get_settings()
    if settings.regulation_watch_minutes <= 0:
        yield
        return
    factory = sessionmaker(bind=get_engine(), expire_on_commit=False)
    watch = Watch(factory, lambda s: with_overlay(s, get_dataset()), settings)
    watch.start()
    try:
        yield
    finally:
        watch.stop()


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title="LabelTwin API",
        version=labeltwin.__version__,
        description=SAFETY_NOTICE,
        lifespan=_lifespan,
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["GET", "POST"],
        allow_headers=["Content-Type", "X-LabelTwin-CSRF", "Idempotency-Key"],
    )
    app.add_middleware(CsrfGuard)
    app.state.password_limiter = make_password_limiter(settings)

    @app.get("/health", tags=["meta"])
    def health(
        session: Annotated[Session, Depends(get_session)],
        cfg: Annotated[Settings, Depends(get_settings)],
    ) -> dict[str, Any]:
        db_status, schema_revision = "ok", None
        try:
            session.execute(text("SELECT 1"))
            schema_revision = session.execute(
                text("SELECT version_num FROM alembic_version")
            ).scalar_one_or_none()
        except SQLAlchemyError:
            db_status = "error"
        return {
            "status": "ok" if db_status == "ok" and schema_revision else "degraded",
            "version": labeltwin.__version__,
            "app_env": cfg.app_env,
            "database": {
                "status": db_status,
                "dialect": session.get_bind().dialect.name,
                "schema_revision": schema_revision,
            },
            "ai_requests_enabled": cfg.ai_requests_enabled,
            "demo_data_only": cfg.demo_data_only,
            "safety_notice": SAFETY_NOTICE,
        }

    install_error_handlers(app)
    app.include_router(catalog.router)
    app.include_router(changes.router)
    app.include_router(labels.router)
    app.include_router(governance.router)
    app.include_router(ai.router)
    app.include_router(benchmarks.router)
    app.include_router(live_scan.router)
    app.include_router(manufacturing.router)
    app.include_router(perception_risk.router)
    app.include_router(compliance.router)
    app.include_router(translations.router)
    app.include_router(sources.router)
    app.include_router(release_risk.router)
    app.include_router(forecast.router)
    app.include_router(phrase_drafts.router)
    app.include_router(label_prompts.router)
    app.include_router(change_prompts.router)
    app.include_router(layout_suggestions.router)
    app.include_router(agent_runs.router)
    web = Path(settings.web_dist_dir) if settings.web_dist_dir else None
    if web is not None and (web / "index.html").is_file():
        # Last, so every API route above wins; "/" and unknown paths get the web app.
        app.mount("/", StaticFiles(directory=web, html=True), name="web")
    return app


app = create_app()
