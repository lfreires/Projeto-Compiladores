"""Casos da revisão da FT-003: senha em 422, tentativas simultâneas, cookie e pool no SSE."""

import asyncio
import socket
import uuid
from collections.abc import AsyncIterator
from contextlib import AsyncExitStack, asynccontextmanager
from datetime import timedelta

import httpx
import pytest
import uvicorn
from sqlalchemy import select
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.core.db import get_session
from app.main import app
from app.modules.auth.deps import COOKIE_NAME
from app.modules.auth.models import AuditEntry, UserSession
from app.modules.commands.models import Command
from tests.integration import test_auth_api
from tests.integration.conftest import TEST_URL, requires_database
from tests.integration.test_auth_api import ADMIN_PW, DEVICE, client, login

pytestmark = requires_database
env = test_auth_api.env  # mesma app ligada ao banco de teste

MARKER = "marcador-de-senha-ficticio"


# --- 422 não devolve a senha (CA-8) ----------------------------------------------------------

@pytest.mark.parametrize("body", [
    {"type": "DISARM", "password": MARKER},  # sem confirm: erro no modelo inteiro
    {"type": "DISARM", "confirm": True, "password": MARKER, "extra": 1},  # campo a mais
    {"type": "DISARM", "confirm": True, "password": MARKER + "x" * 129},  # senha longa
])
async def test_disarm_validation_error_never_echoes_the_password(env, body) -> None:
    async with client() as c:
        await login(c, "ana", ADMIN_PW)
        response = await c.post(f"/api/devices/{DEVICE}/commands",
                                json={"cmd_id": str(uuid.uuid4()), **body})
    assert response.status_code == 422
    assert MARKER not in response.text
    for error in response.json()["detail"]:
        assert set(error) == {"type", "loc", "msg"}


async def test_login_validation_error_never_echoes_the_password(env) -> None:
    async with client() as c:
        long_password = await login(c, "ana", MARKER + "x" * 129)
        bad_user = await c.post("/api/auth/login",
                                json={"username": "", "password": MARKER})
    for response in (long_password, bad_user):
        assert response.status_code == 422
        assert MARKER not in response.text


# --- tentativas simultâneas (CA-3) -----------------------------------------------------------

async def test_concurrent_wrong_logins_cannot_pass_the_limit(env) -> None:
    async with client() as c:
        results = await asyncio.gather(*(login(c, "ana", "errada-123") for _ in range(12)))
        later = await login(c, "ana", "errada-123")
    statuses = sorted(r.status_code for r in results)
    assert statuses == [401] * 5 + [429] * 7
    assert later.status_code == 429
    assert later.json()["retry_after_s"] > 1  # já é a janela das 5 falhas
    async with env["factory"]() as session:
        actions = (await session.scalars(select(AuditEntry.action))).all()
    assert actions.count("login_failed") == 5
    assert actions.count("login_blocked") == 8


async def test_concurrent_wrong_disarm_passwords_cannot_pass_the_limit(env) -> None:
    async with client() as c:
        await login(c, "ana", ADMIN_PW)
        results = await asyncio.gather(*(
            c.post(f"/api/devices/{DEVICE}/commands", json={
                "cmd_id": str(uuid.uuid4()), "type": "DISARM", "confirm": True,
                "password": "errada-123"})
            for _ in range(8)))
    assert sorted(r.status_code for r in results) == [403] * 5 + [429] * 3
    async with env["factory"]() as session:
        assert (await session.scalars(select(Command))).first() is None


# --- renovação chega ao cookie em qualquer resposta (D-020) ----------------------------------

async def _expires_at(factory):
    async with factory() as session:
        return (await session.scalars(select(UserSession))).one().expires_at


@pytest.mark.parametrize(("body", "expected"), [
    ({"type": "DISARM", "confirm": True, "password": "errada-123"}, 403),  # JSONResponse própria
    ({"type": "ARM"}, 201),  # resposta normal
])
async def test_renewal_reaches_the_cookie_of_custom_responses(env, body, expected) -> None:
    async with client() as c:
        await login(c, "ana", ADMIN_PW)
        before = await _expires_at(env["factory"])
        env["clock"]["offset"] = timedelta(minutes=2)
        response = await c.post(f"/api/devices/{DEVICE}/commands",
                                json={"cmd_id": str(uuid.uuid4()), **body})
    assert response.status_code == expected
    assert await _expires_at(env["factory"]) > before
    cookie = response.headers.get("set-cookie", "")
    assert cookie.startswith(f"{COOKIE_NAME}=") and "Max-Age=43200" in cookie


async def test_renewal_reaches_the_cookie_of_error_responses(env) -> None:
    async with client() as c:
        await login(c, "ana", ADMIN_PW)
        env["clock"]["offset"] = timedelta(minutes=2)
        response = await c.get(f"/api/commands/{uuid.uuid4()}")
    assert response.status_code == 404
    assert response.headers.get("set-cookie", "").startswith(f"{COOKIE_NAME}=")


async def test_no_cookie_when_nothing_was_renewed(env) -> None:
    async with client() as c:
        await login(c, "ana", ADMIN_PW)
        response = await c.get(f"/api/commands/{uuid.uuid4()}")
    assert "set-cookie" not in response.headers


# --- stream SSE não segura conexão do banco --------------------------------------------------

@asynccontextmanager
async def live_server() -> AsyncIterator[str]:
    """Uvicorn de verdade: o cliente ASGI do httpx não entrega respostas em fluxo."""
    sock = socket.socket()
    sock.bind(("127.0.0.1", 0))
    sock.listen()
    sock.setblocking(False)
    server = uvicorn.Server(uvicorn.Config(app, lifespan="off", log_level="critical"))
    task = asyncio.create_task(server.serve(sockets=[sock]))
    try:
        async with asyncio.timeout(5):
            while not server.started:
                await asyncio.sleep(0.01)
        yield f"http://127.0.0.1:{sock.getsockname()[1]}"
    finally:
        server.should_exit = True
        await asyncio.wait_for(task, 5)
        sock.close()


async def test_open_streams_do_not_hold_database_connections(env) -> None:
    async with client() as c:
        cookie = (await login(c, "ana", ADMIN_PW)).headers["set-cookie"].split(";", 1)[0]
    engine = create_async_engine(TEST_URL, pool_size=1, max_overflow=0, pool_timeout=0.5)
    factory = async_sessionmaker(engine, expire_on_commit=False)

    async def small_pool_session():
        async with factory() as session:
            yield session

    app.dependency_overrides[get_session] = small_pool_session
    env["clock"]["offset"] = timedelta(minutes=2)  # o handshake também renova
    try:
        async with live_server() as url, httpx.AsyncClient(
                base_url=url, timeout=3, headers={"Cookie": cookie}) as c, \
                AsyncExitStack() as streams:
            opened = [await streams.enter_async_context(c.stream("GET", "/api/stream"))
                      for _ in range(3)]
            assert [s.status_code for s in opened] == [200] * 3
            assert opened[0].headers.get("set-cookie", "").startswith(f"{COOKIE_NAME}=")
            assert engine.pool.checkedout() == 0
            assert (await c.get("/api/auth/me")).status_code == 200
    finally:
        await engine.dispose()
