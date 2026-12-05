import asyncio
from logging.config import fileConfig

from alembic import context
from sqlalchemy.ext.asyncio import create_async_engine

from app.core.config import get_settings
from app.core.db import Base
from app.modules.auth import models as _auth  # noqa: F401  (registra tabelas)
from app.modules.commands import models as _commands  # noqa: F401
from app.modules.devices import models as _devices  # noqa: F401
from app.modules.events import models as _events  # noqa: F401
from app.modules.incidents import models as _incidents  # noqa: F401
from app.modules.notifications import models as _notifications  # noqa: F401
from app.modules.stats import models as _stats  # noqa: F401

if context.config.config_file_name:
    fileConfig(context.config.config_file_name)

target_metadata = Base.metadata


def _run(connection) -> None:
    context.configure(connection=connection, target_metadata=target_metadata,
                      compare_type=True)
    with context.begin_transaction():
        context.run_migrations()


async def _run_async() -> None:
    engine = create_async_engine(get_settings().database_url)
    async with engine.connect() as connection:
        await connection.run_sync(_run)
    await engine.dispose()


asyncio.run(_run_async())
