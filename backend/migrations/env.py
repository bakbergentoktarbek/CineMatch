from alembic import context
from backend.app.config import Settings
from backend.app.database import Base,make_engine
from backend.app import models

config=context.config
target_metadata=Base.metadata
# Programmatic test/setup URLs take precedence over .env.
url=config.attributes.get('database_url') or Settings().database_url

if context.is_offline_mode():
    context.configure(url=url,target_metadata=target_metadata,literal_binds=True,render_as_batch=True)
    with context.begin_transaction():
        context.run_migrations()
else:
    engine=make_engine(url)
    with engine.connect() as connection:
        context.configure(connection=connection,target_metadata=target_metadata,render_as_batch=True)
        with context.begin_transaction():
            context.run_migrations()
    engine.dispose()
