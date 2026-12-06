from logging.config import fileConfig

from alembic import context

from labeltwin_api.config import get_settings
from labeltwin_api.db import models  # noqa: F401  (registers tables for autogenerate)
from labeltwin_api.db.base import Base
from labeltwin_api.db.session import make_engine

config = context.config
if config.config_file_name is not None and config.attributes.get("configure_logger", True):
    fileConfig(config.config_file_name, disable_existing_loggers=False)

target_metadata = Base.metadata


def _url() -> str:
    return config.get_main_option("sqlalchemy.url") or get_settings().resolved_database_url


def run_migrations_offline() -> None:
    url = _url()
    context.configure(
        url=url,
        target_metadata=target_metadata,
        literal_binds=True,
        render_as_batch=url.startswith("sqlite"),
    )
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    engine = make_engine(_url())
    with engine.connect() as connection:
        sqlite = connection.dialect.name == "sqlite"
        if sqlite:
            # Batch mode rebuilds tables (copy, drop, rename). With FK enforcement on, dropping a
            # table that other rows reference fails on a POPULATED database, leaving a half-applied
            # migration (SQLite DDL is not transactional). Disable during migration, verify after.
            connection.exec_driver_sql("PRAGMA foreign_keys=OFF")
            # SQLAlchemy 2 autobegins on execute; SQLite ignores this PRAGMA inside a transaction
            # and Alembic would not commit inside ours. End it before migrating.
            connection.commit()
        context.configure(
            connection=connection,
            target_metadata=target_metadata,
            render_as_batch=sqlite,
        )
        with context.begin_transaction():
            context.run_migrations()
        if sqlite:
            broken = connection.exec_driver_sql("PRAGMA foreign_key_check").fetchall()
            if broken:
                raise RuntimeError(f"foreign key violations after migration: {broken[:5]}")
            connection.exec_driver_sql("PRAGMA foreign_keys=ON")
            connection.commit()
    engine.dispose()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
