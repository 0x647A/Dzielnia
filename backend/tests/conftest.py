"""
Pytest configuration and shared fixtures.

Environment variables are set BEFORE any app imports so that load_dotenv()
(which does not override existing vars) uses the test values.
"""
import os

os.environ.setdefault("SECRET_KEY", "test-secret-key-for-tests-exactly-32c")
os.environ.setdefault("DATABASE_URL", "sqlite:///:memory:")
os.environ.setdefault("HTTPS_ONLY", "false")

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from database import Base, get_db
from main import app
import models
import auth as auth_utils


@pytest.fixture
def db():
    """Fresh in-memory SQLite DB for each test.

    StaticPool is required: TestClient runs the ASGI app in a separate thread,
    and SQLite's default SingletonThreadPool would give that thread a different
    (empty) in-memory DB than the one created here.
    """
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=engine)
    Session = sessionmaker(bind=engine)
    session = Session()
    yield session
    session.close()
    Base.metadata.drop_all(bind=engine)


@pytest.fixture
def client(db):
    """TestClient that uses the test DB and maintains session cookies."""
    app.dependency_overrides[get_db] = lambda: db
    with TestClient(app, raise_server_exceptions=False) as c:
        yield c
    app.dependency_overrides.clear()


@pytest.fixture(autouse=True)
def reset_limiter():
    """Clear the in-memory rate-limiter between tests."""
    from limiter import limiter
    storage = getattr(limiter, "_storage", None)
    if storage and hasattr(storage, "reset"):
        storage.reset()
    yield
    if storage and hasattr(storage, "reset"):
        storage.reset()


@pytest.fixture
def admin(db):
    user = models.User(
        name="Admin",
        email="admin@test.local",
        hashed_password=auth_utils.hash_password("AdminPass1!"),
        role=models.UserRole.superuser,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


@pytest.fixture
def user(db):
    u = models.User(
        name="User",
        email="user@test.local",
        hashed_password=auth_utils.hash_password("UserPass1!"),
        role=models.UserRole.user,
    )
    db.add(u)
    db.commit()
    db.refresh(u)
    return u


@pytest.fixture
def item(db):
    i = models.Item(name="Wiertarka", category="tools", available=True)
    db.add(i)
    db.commit()
    db.refresh(i)
    return i
