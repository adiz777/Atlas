"""Shared pytest fixtures for the ATLAS core engine test suite.

The environment is configured *before* any ``atlas`` module is imported so
that the database engine, JWT signing key and settings snapshot all point at
an isolated test database rather than the development ``atlas.db``.
"""

from __future__ import annotations

import os
import tempfile
from collections.abc import Iterator
from pathlib import Path

import pytest
from sqlalchemy import delete

# --- Environment must be configured before importing atlas modules ---
_TEST_DB_DIR = Path(tempfile.mkdtemp(prefix="atlas-tests-"))
_TEST_DB_PATH = _TEST_DB_DIR / "atlas-test.db"

os.environ["ATLAS_ENV"] = "test"
os.environ["ATLAS_SECRET_KEY"] = "test-secret-key-that-is-long-enough-for-hs256"
os.environ["ATLAS_DATABASE_URL"] = f"sqlite:///{_TEST_DB_PATH.as_posix()}"
os.environ["ATLAS_ENABLE_FTS5"] = "1"
os.environ["ATLAS_CORS_ORIGINS"] = ""

from fastapi.testclient import TestClient  # noqa: E402
from sqlmodel import Session, SQLModel  # noqa: E402

from atlas.core.app import create_app  # noqa: E402
from atlas.core.db import base as db_base  # noqa: E402
from atlas.core.db.models import (  # noqa: E402
    ApiKey,
    Content,
    ContentPack,
    CuisinePreference,
    RevokedToken,
    RoleAssignment,
    User,
)
from atlas.core.security.schemas import LoginRequest  # noqa: E402

#: Password used for every user created by the fixtures.
TEST_PASSWORD = "correct-horse-battery-staple"

#: Password used for the "wrong password" negative path.
WRONG_PASSWORD = "definitely-not-the-password"


def _purge_database(session: Session) -> None:
    """Remove every row created by a test.

    Deleting through the ORM keeps the FTS5 ``content_fts`` index in sync
    because the ``content_ad`` trigger fires on row deletion.

    ``ContentPack`` is purged before ``User`` because the pack row holds a
    foreign key to the user that confirmed its download.
    """
    for model in (
        RevokedToken,
        ApiKey,
        RoleAssignment,
        ContentPack,
        CuisinePreference,
        User,
        Content,
    ):
        session.exec(delete(model))
    session.commit()


@pytest.fixture(scope="session", autouse=True)
def _database() -> Iterator[None]:
    """Create the schema once for the whole test session."""
    SQLModel.metadata.create_all(db_base.engine)
    db_base._setup_fts5(db_base.engine)
    yield
    SQLModel.metadata.drop_all(db_base.engine)


@pytest.fixture(scope="session")
def app():
    """Return the FastAPI application under test."""
    return create_app()


@pytest.fixture(scope="session")
def client(app) -> Iterator[TestClient]:
    """Return a synchronous test client bound to the application."""
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture
def db_session() -> Iterator[Session]:
    """Yield a database session; test data is purged afterwards."""
    with Session(db_base.engine) as session:
        try:
            yield session
        finally:
            session.rollback()
            _purge_database(session)


@pytest.fixture
def regular_user(db_session: Session) -> User:
    """Create and return a standard, non-privileged user."""
    user = User(
        username="regular_user",
        email="regular@example.com",
        hashed_password=User.hash_password(TEST_PASSWORD),
        is_active=True,
        is_verified=True,
    )
    db_session.add(user)
    db_session.commit()
    db_session.refresh(user)
    return user


@pytest.fixture
def admin_user(db_session: Session) -> User:
    """Create and return a user with the ``admin`` role."""
    user = User(
        username="admin_user",
        email="admin@example.com",
        hashed_password=User.hash_password(TEST_PASSWORD),
        is_active=True,
        is_verified=True,
        is_superuser=True,
    )
    db_session.add(user)
    db_session.commit()
    db_session.refresh(user)

    db_session.add(RoleAssignment(user_id=user.id or 0, role="admin"))
    db_session.commit()
    db_session.refresh(user)
    return user


@pytest.fixture
def inactive_user(db_session: Session) -> User:
    """Create and return a deactivated user account."""
    user = User(
        username="inactive_user",
        email="inactive@example.com",
        hashed_password=User.hash_password(TEST_PASSWORD),
        is_active=False,
        is_verified=True,
    )
    db_session.add(user)
    db_session.commit()
    db_session.refresh(user)
    return user


def _login(client: TestClient, username: str, password: str) -> str:
    """Authenticate and return the bearer token."""
    response = client.post(
        "/auth/login",
        json=LoginRequest(username=username, password=password).model_dump(),
    )
    assert response.status_code == 200, response.text
    body: dict = response.json()
    token: str = body["access_token"]
    return token


@pytest.fixture
def auth_headers(client: TestClient, regular_user: User) -> dict[str, str]:
    """Return Authorization headers for the standard test user."""
    token = _login(client, regular_user.username, TEST_PASSWORD)
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture
def admin_headers(client: TestClient, admin_user: User) -> dict[str, str]:
    """Return Authorization headers for the admin test user."""
    token = _login(client, admin_user.username, TEST_PASSWORD)
    return {"Authorization": f"Bearer {token}"}
