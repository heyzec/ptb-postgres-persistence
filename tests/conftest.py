from collections.abc import Iterator
from pathlib import Path

import pytest
from pytest_postgresql import factories
from pytest_postgresql.executors import PostgreSQLExecutor
from sqlalchemy import create_engine, text

from ptb_postgres_persistence.persistence import DEFAULT_TABLE_NAME

SCHEMA_PATH = Path(__file__).parent.parent / "schema.sql"

# RAM-based Postgres cluster for test session
postgresql_ram = factories.postgresql_proc(dbname="postgres")  # pyright: ignore[reportUnknownMemberType]


@pytest.fixture(scope="session")
def db_url(postgresql_ram: PostgreSQLExecutor) -> str:
    p = postgresql_ram
    return f"postgresql://{p.user}@{p.host}:{p.port}/{p.dbname}"


@pytest.fixture(autouse=True)
def fresh_table(db_url: str) -> Iterator[None]:
    """Recreate persistence table before every test."""
    engine = create_engine(db_url)
    with engine.begin() as conn:
        conn.execute(text(f"DROP TABLE IF EXISTS {DEFAULT_TABLE_NAME}"))
        conn.execute(text(SCHEMA_PATH.read_text()))
    yield
    engine.dispose()
