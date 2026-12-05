"""Migração 0004: condições já ativas antes da atualização ganham a marca inicial (FT-005)."""

import asyncio
import os
import subprocess
import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit

import asyncpg
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.modules.stats.service import calcular_estatisticas
from tests.integration.conftest import TEST_URL, requires_database

pytestmark = requires_database

BACKEND = Path(__file__).resolve().parents[2]
REPORTED_AT = datetime(2026, 12, 1, 12, 0, tzinfo=UTC)


def _migrations_url() -> str:
    parts = urlsplit(TEST_URL)
    return urlunsplit(parts._replace(path=parts.path + "_migrations"))


def _asyncpg_args(url: str) -> dict:
    parts = urlsplit(url.replace("+asyncpg", ""))
    return {"user": parts.username, "password": parts.password, "host": parts.hostname,
            "port": parts.port or 5432}


async def _recreate(url: str) -> None:
    name = urlsplit(url).path.lstrip("/")
    admin = await asyncpg.connect(database="postgres", **_asyncpg_args(url))
    try:
        await admin.execute(f'DROP DATABASE IF EXISTS "{name}" WITH (FORCE)')
        await admin.execute(f'CREATE DATABASE "{name}"')
    finally:
        await admin.close()


async def _execute(url: str, sql: str, *args) -> list:
    db = await asyncpg.connect(database=urlsplit(url).path.lstrip("/"), **_asyncpg_args(url))
    try:
        return await db.fetch(sql, *args)
    finally:
        await db.close()


def _alembic(url: str, *args: str) -> None:
    subprocess.run([sys.executable, "-m", "alembic", *args], cwd=BACKEND, check=True,
                   env=os.environ | {"DATABASE_URL": url}, capture_output=True)


async def _stats_after_upgrade(url: str):
    engine = create_async_engine(url)
    try:
        async with async_sessionmaker(engine)() as session:
            start = REPORTED_AT + timedelta(minutes=10)
            return await calcular_estatisticas(
                session, device_id="central-up", zone=None, start=start,
                end=start + timedelta(minutes=10), include_test=False,
                now=start + timedelta(days=1))
    finally:
        await engine.dispose()


def test_upgrade_marks_conditions_that_were_already_active() -> None:
    url = _migrations_url()
    asyncio.run(_recreate(url))
    _alembic(url, "upgrade", "0003")
    asyncio.run(_execute(url, """
        INSERT INTO devices (id, created_at, online, degraded, state_test, state_received_at)
        VALUES ('central-up', $1, true, true, false, $1)""", REPORTED_AT))
    asyncio.run(_execute(url, """
        INSERT INTO zone_status (device_id, zone, state, al, deg, fault, updated_at)
        SELECT 'central-up', z, 'VIGIA', false, false, z = 2, $1
        FROM generate_series(1, 4) AS z""", REPORTED_AT))

    _alembic(url, "upgrade", "head")
    rows = asyncio.run(_execute(url, """
        SELECT condition, zone, active, test, at FROM condition_changes ORDER BY condition"""))
    assert [tuple(r) for r in rows] == [("degraded", None, True, False, REPORTED_AT),
                                        ("fault", 2, True, False, REPORTED_AT)]

    # Período inteiro depois da atualização: a condição continua contando (era o defeito).
    result = asyncio.run(_stats_after_upgrade(url))
    assert result.degraded_s == 600 and result.by_zone[1].fault_s == 600

    _alembic(url, "downgrade", "0003")
    _alembic(url, "upgrade", "head")
    _alembic(url, "check")
