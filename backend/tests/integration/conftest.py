"""Banco PostgreSQL real para os testes de integração.

Executam somente com TEST_DATABASE_URL definido, por exemplo:
  $env:TEST_DATABASE_URL = "postgresql+asyncpg://perimeter:<senha>@localhost:5432/perimeter_test"
O banco de teste é criado se não existir e as tabelas são recriadas a cada teste.
"""

import os
from collections.abc import AsyncIterator
from urllib.parse import urlsplit

import asyncpg
import pytest
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.core.db import Base
from app.modules.auth import models as _auth  # noqa: F401  (registra tabelas)
from app.modules.commands import models as _commands  # noqa: F401
from app.modules.devices import models as _devices  # noqa: F401
from app.modules.events import models as _events  # noqa: F401
from app.modules.incidents import models as _incidents  # noqa: F401
from app.modules.notifications import models as _notifications  # noqa: F401
from app.modules.stats import models as _stats  # noqa: F401

TEST_URL = os.environ.get("TEST_DATABASE_URL")
requires_database = pytest.mark.skipif(not TEST_URL, reason="TEST_DATABASE_URL não definido")


async def _ensure_database(url: str) -> None:
    parts = urlsplit(url.replace("+asyncpg", ""))
    name = parts.path.lstrip("/")
    admin = await asyncpg.connect(user=parts.username, password=parts.password,
                                  host=parts.hostname, port=parts.port or 5432,
                                  database="postgres")
    try:
        exists = await admin.fetchval("SELECT 1 FROM pg_database WHERE datname = $1", name)
        if not exists:
            await admin.execute(f'CREATE DATABASE "{name}"')
    finally:
        await admin.close()


@pytest.fixture
async def session_factory() -> AsyncIterator[async_sessionmaker[AsyncSession]]:
    await _ensure_database(TEST_URL)
    engine = create_async_engine(TEST_URL)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
        await conn.run_sync(Base.metadata.create_all)
    yield async_sessionmaker(engine, expire_on_commit=False)
    await engine.dispose()
