from alembic import context
from loconomy_api.settings import Settings
from sqlalchemy import create_engine
from sqlalchemy.pool import NullPool

if context.is_offline_mode():
    raise RuntimeError("Use the explicit online migration job for the local environment.")

engine = create_engine(Settings().database_url(), poolclass=NullPool)
try:
    with engine.connect() as connection:
        context.configure(connection=connection)
        with context.begin_transaction():
            context.run_migrations()
finally:
    engine.dispose()
