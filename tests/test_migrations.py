from alembic import command
from alembic.autogenerate import compare_metadata
from alembic.config import Config
from alembic.migration import MigrationContext

from app.database.models import Base


def test_migrations_build_the_same_tables_as_the_models(empty_engine):
    config = Config("alembic.ini")
    with empty_engine.begin() as connection:
        config.attributes["connection"] = connection
        command.upgrade(config, "head")

        differences = compare_metadata(MigrationContext.configure(connection), Base.metadata)

    assert differences == []
