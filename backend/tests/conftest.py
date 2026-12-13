import os
from collections.abc import Iterator

import psycopg
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import NullPool

from app.core.database import get_db
from app.core.security import create_access_token, hash_password
from app.main import app
from app.models import Base
from app.models.user import User

TEST_DATABASE_URL = os.environ.get(
    "TEST_DATABASE_URL",
    "postgresql+psycopg://jobhunter:jobhunter_dev@localhost:5432/jobhunter_test",
)


def _ensure_test_database() -> None:
    url = make_url(TEST_DATABASE_URL)

    if not url.database or not url.database.endswith("_test"):
        raise RuntimeError(
            "TEST_DATABASE_URL must point to a database ending in '_test'."
        )

    with psycopg.connect(
        host=url.host,
        port=url.port or 5432,
        user=url.username,
        password=url.password,
        dbname="postgres",
        autocommit=True,
    ) as connection:
        exists = connection.execute(
            "SELECT 1 FROM pg_database WHERE datname = %s",
            (url.database,),
        ).fetchone()

        if not exists:
            connection.execute(f'CREATE DATABASE "{url.database}"')


@pytest.fixture(scope="session")
def db_engine():
    _ensure_test_database()

    engine = create_engine(TEST_DATABASE_URL, poolclass=NullPool)
    Base.metadata.create_all(engine)

    yield engine

    Base.metadata.drop_all(engine)
    engine.dispose()


@pytest.fixture()
def db_session(db_engine) -> Iterator[Session]:
    testing_session = sessionmaker(
        bind=db_engine,
        autoflush=False,
        autocommit=False,
    )
    session = testing_session()

    try:
        yield session
    finally:
        session.close()

        with db_engine.begin() as connection:
            for table in reversed(Base.metadata.sorted_tables):
                connection.execute(table.delete())


@pytest.fixture()
def client(db_session: Session) -> Iterator[TestClient]:
    def override_get_db() -> Iterator[Session]:
        yield db_session

    app.dependency_overrides[get_db] = override_get_db

    yield TestClient(app)

    app.dependency_overrides.clear()


@pytest.fixture()
def user(db_session: Session) -> User:
    created = User(
        email="user@example.com",
        hashed_password=hash_password("password123"),
    )
    db_session.add(created)
    db_session.commit()
    db_session.refresh(created)

    return created


@pytest.fixture()
def admin_user(db_session: Session) -> User:
    created = User(
        email="admin@example.com",
        hashed_password=hash_password("password123"),
        is_admin=True,
    )
    db_session.add(created)
    db_session.commit()
    db_session.refresh(created)

    return created


@pytest.fixture()
def auth_headers(user: User) -> dict[str, str]:
    return {"Authorization": f"Bearer {create_access_token(str(user.id))}"}


@pytest.fixture()
def admin_headers(admin_user: User) -> dict[str, str]:
    return {
        "Authorization": f"Bearer {create_access_token(str(admin_user.id))}"
    }
