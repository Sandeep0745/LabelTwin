from alembic import command
from alembic.script import ScriptDirectory
from sqlalchemy import create_engine, inspect, text

from tests.conftest import alembic_config


def test_migrations_up_down(db_url: str) -> None:
    """Phase 0 exit test / CI gate: migrations apply to a clean DB and roll back fully."""
    cfg = alembic_config(db_url)
    head = ScriptDirectory.from_config(cfg).get_current_head()

    command.upgrade(cfg, "head")
    engine = create_engine(db_url)
    with engine.connect() as conn:
        assert conn.execute(text("SELECT version_num FROM alembic_version")).scalar_one() == head

    command.downgrade(cfg, "base")
    with engine.connect() as conn:
        rows = conn.execute(text("SELECT count(*) FROM alembic_version")).scalar_one()
    assert rows == 0
    assert set(inspect(engine).get_table_names()) <= {"alembic_version"}
    engine.dispose()


def test_migrations_apply_to_a_populated_database(db_url: str) -> None:
    """Regression: a table rebuild failed on a SEEDED database (FK enforcement during DROP) while
    fresh test databases passed. Seed at head, downgrade past the rebuild, upgrade again: both
    directions rebuild label_revisions while 200 label_elements rows reference it."""
    from sqlalchemy.orm import sessionmaker

    from labeltwin.rules.loader import load_dataset
    from labeltwin_api.db.session import make_engine
    from labeltwin_api.seed import seed_demo

    cfg = alembic_config(db_url)
    command.upgrade(cfg, "head")
    engine = make_engine(db_url)
    with sessionmaker(bind=engine)() as s:
        seed_demo(s, load_dataset(), reset=False)
    command.downgrade(cfg, "0004")
    command.upgrade(cfg, "head")
    head = ScriptDirectory.from_config(cfg).get_current_head()
    with engine.connect() as conn:
        assert conn.execute(text("SELECT version_num FROM alembic_version")).scalar_one() == head
        assert conn.execute(text("SELECT count(*) FROM label_elements")).scalar_one() == 200
        if engine.dialect.name == "sqlite":  # PostgreSQL enforces foreign keys on every write
            assert conn.exec_driver_sql("PRAGMA foreign_key_check").fetchall() == []
    engine.dispose()
