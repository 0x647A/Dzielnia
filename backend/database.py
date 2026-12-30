import os
from pathlib import Path

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, DeclarativeBase

DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./inventory.db")

# Absolute path so migrations resolve regardless of the current working directory.
_ALEMBIC_INI = Path(__file__).parent / "alembic.ini"

engine = create_engine(
    DATABASE_URL,
    connect_args={"check_same_thread": False} if DATABASE_URL.startswith("sqlite") else {},
)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


class Base(DeclarativeBase):
    pass


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def run_migrations() -> None:
    """Update the database schema to the latest Alembic migration.

    The schema is only created by Alembic migrations. The app and seed.py don't
    use ``Base.metadata.create_all()``, so the database always matches the
    migration files. It is safe to call on every start.
    """
    # Imported here, not at the top: migrations/env.py imports this module,
    # so a top-level import would be circular.
    from alembic.config import Config
    from alembic import command

    cfg = Config(str(_ALEMBIC_INI))
    # Prevent env.py's fileConfig() from reconfiguring the app/uvicorn loggers.
    cfg.attributes["configure_logger"] = False
    command.upgrade(cfg, "head")
