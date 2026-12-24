"""Shared test setup.

Database tests use a throwaway in-memory SQLite database, so they run without
Docker. To run them on PostgreSQL instead, set TEST_DATABASE_URL to a database
whose name ends in "_test". Its tables are deleted after every test.
"""

import os
from collections.abc import Iterator

import pytest
from sqlalchemy import Engine, create_engine, event, make_url
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.database.models import Base


@pytest.fixture
def empty_engine() -> Iterator[Engine]:
    """A database with no tables."""
    url = os.environ.get("TEST_DATABASE_URL")
    if url:
        if not (make_url(url).database or "").endswith("_test"):
            raise RuntimeError('TEST_DATABASE_URL must name a database ending in "_test"')
        engine = create_engine(url)
    else:
        # StaticPool shares one connection, because every new connection to an
        # in-memory SQLite database would otherwise see a different, empty one.
        engine = create_engine(
            "sqlite://",
            poolclass=StaticPool,
            connect_args={"check_same_thread": False},
        )

        @event.listens_for(engine, "connect")
        def enforce_foreign_keys(connection, _record):
            connection.execute("PRAGMA foreign_keys=ON")

    yield engine
    Base.metadata.drop_all(engine)
    with engine.begin() as connection:
        connection.exec_driver_sql("DROP TABLE IF EXISTS alembic_version")
    engine.dispose()


@pytest.fixture
def session(empty_engine: Engine) -> Iterator[Session]:
    Base.metadata.create_all(empty_engine)
    with Session(empty_engine) as open_session:
        yield open_session
