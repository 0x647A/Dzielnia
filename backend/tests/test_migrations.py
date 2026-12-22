"""Alembic is the source of truth for the schema, so check that the
migrations create the same tables and columns as the ORM models."""
from pathlib import Path

from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, inspect

from database import Base

ALEMBIC_INI = Path(__file__).resolve().parent.parent / "alembic.ini"


def test_migrations_match_models(tmp_path, monkeypatch):
    db_url = f"sqlite:///{tmp_path / 'migrated.db'}"
    monkeypatch.setenv("DATABASE_URL", db_url)

    cfg = Config(str(ALEMBIC_INI))
    cfg.attributes["configure_logger"] = False
    command.upgrade(cfg, "head")

    inspector = inspect(create_engine(db_url))
    for table in Base.metadata.sorted_tables:
        migrated = {col["name"] for col in inspector.get_columns(table.name)}
        assert migrated == {col.name for col in table.columns}, table.name
