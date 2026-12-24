"""Tells Alembic which database to update and what the tables should look like."""

from alembic import context

from app.database.connection import get_engine
from app.database.models import Base


def run(**options) -> None:
    context.configure(target_metadata=Base.metadata, **options)
    with context.begin_transaction():
        context.run_migrations()


test_connection = context.config.attributes.get("connection")

if context.is_offline_mode():
    # "alembic upgrade head --sql" prints the SQL without connecting.
    run(dialect_name="postgresql", literal_binds=True)
elif test_connection is not None:
    run(connection=test_connection)
else:
    with get_engine().connect() as connection:
        run(connection=connection)
