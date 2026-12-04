"""Login, sessão, papéis e senha do desarme pela API, contra um PostgreSQL real (FT-003)."""

import json
import uuid
from datetime import timedelta

import httpx
import pytest
from sqlalchemy import select

from app.core.db import get_session, utcnow
from app.main import app
from app.modules.auth import deps, service
from app.modules.auth.deps import COOKIE_NAME, get_limiter
from app.modules.auth.limiter import AttemptLimiter
from app.modules.auth.models import AuditEntry, User, UserSession
from app.modules.commands.models import Command
from app.modules.commands.router import get_publisher
from app.modules.devices.models import Device
from tests.integration.conftest import requires_database

pytestmark = requires_database

DEVICE = "central-it"
ADMIN_PW = "senha-do-admin"
MORADOR_PW = "senha-do-morador"


class FakeBroker:
    def __init__(self) -> None:
        self.published: list[tuple[str, str]] = []

    async def publish(self, topic: str, payload: str) -> None:
        self.published.append((topic, payload))


@pytest.fixture
async def env(session_factory, monkeypatch):
    """App ligada ao banco de teste, com broker falso, limite novo e relógio controlável."""
    async with session_factory() as session:
        now = utcnow()
        session.add(Device(id=DEVICE, created_at=now, last_diag={"heap_free": 1}))
        await session.commit()
        await service.create_user(session, username="Ana", password=ADMIN_PW, role="admin",
                                  display_name="Ana", now=now)
        await service.create_user(session, username="bruno", password=MORADOR_PW,
                                  role="morador", display_name=None, now=now)

    async def test_session():
        async with session_factory() as session:
            yield session

    broker = FakeBroker()
    limiter = AttemptLimiter()
    app.dependency_overrides[get_session] = test_session
    app.dependency_overrides[get_publisher] = lambda: broker.publish
    app.dependency_overrides[get_limiter] = lambda: limiter
    clock = {"offset": timedelta()}
    monkeypatch.setattr(deps, "utcnow", lambda: utcnow() + clock["offset"])
    # Cliente de teste fala HTTP, como o ambiente local; o padrão (Secure) tem teste próprio.
    monkeypatch.setattr(deps.get_settings(), "session_cookie_secure", False)
    yield {"factory": session_factory, "broker": broker, "clock": clock}
    app.dependency_overrides.clear()


def client() -> httpx.AsyncClient:
    return httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test")


async def login(c: httpx.AsyncClient, username: str, password: str) -> httpx.Response:
    return await c.post("/api/auth/login", json={"username": username, "password": password})


async def audit_actions(factory) -> list[tuple[str | None, str, bool]]:
    async with factory() as session:
        rows = (await session.scalars(select(AuditEntry).order_by(AuditEntry.id))).all()
        return [(r.username, r.action, r.success) for r in rows]


# --- login e sessão --------------------------------------------------------------------------

async def test_login_sets_protected_cookie_and_opens_the_api(env) -> None:  # CA-2, CA-10
    async with client() as c:
        response = await login(c, "  ANA ", ADMIN_PW)
        assert response.status_code == 200
        assert response.json() == {"username": "ana", "display_name": "Ana", "role": "admin"}
        cookie = response.headers["set-cookie"]
        for attribute in ("HttpOnly", "SameSite=strict", "Path=/api", "Max-Age=43200"):
            assert attribute.lower() in cookie.lower()
        assert "secure" not in cookie.lower().replace("samesite", "")

        assert (await c.get("/api/auth/me")).json()["username"] == "ana"
        assert (await c.get("/api/devices")).status_code == 200
    assert await audit_actions(env["factory"]) == [("ana", "login", True)]


async def test_secure_flag_follows_setting(env, monkeypatch) -> None:  # CA-10
    monkeypatch.setattr(deps.get_settings(), "session_cookie_secure", True)
    async with client() as c:
        cookie = (await login(c, "ana", ADMIN_PW)).headers["set-cookie"]
    assert "; secure" in cookie.lower()


@pytest.mark.parametrize(("username", "password"), [
    ("ana", "senha-errada"), ("ninguem", ADMIN_PW)])
async def test_wrong_credentials_get_one_generic_message(env, username, password) -> None:
    async with client() as c:
        response = await login(c, username, password)
        assert response.status_code == 401
        assert response.json() == {"detail": "Usuário ou senha inválidos."}
        assert "set-cookie" not in response.headers
        assert (await c.get("/api/devices")).status_code == 401
    assert await audit_actions(env["factory"]) == [(username, "login_failed", False)]


async def test_sixth_wrong_attempt_is_blocked(env) -> None:  # CA-3
    async with client() as c:
        for _ in range(5):
            assert (await login(c, "ana", "errada-123")).status_code == 401
        blocked = await login(c, "ana", ADMIN_PW)  # nem a senha certa passa durante o bloqueio
        assert blocked.status_code == 429
        assert 0 < blocked.json()["retry_after_s"] <= 900
        assert blocked.headers["retry-after"] == str(blocked.json()["retry_after_s"])
    assert (await audit_actions(env["factory"]))[-1] == ("ana", "login_blocked", False)


async def test_logout_ends_the_session_on_the_server(env) -> None:  # CA-4
    async with client() as c:
        await login(c, "ana", ADMIN_PW)
        token = c.cookies[COOKIE_NAME]
        response = await c.post("/api/auth/logout")
        assert response.status_code == 204
        assert 'perimeter_session=""' in response.headers["set-cookie"]
        # Mesmo reapresentando o cookie antigo, a sessão não existe mais.
        c.cookies.set(COOKIE_NAME, token)
        assert (await c.get("/api/devices")).status_code == 401
        assert (await c.post("/api/auth/logout")).status_code == 204  # idempotente


async def test_idle_session_expires_after_12_hours(env) -> None:  # CA-5
    async with client() as c:
        await login(c, "ana", ADMIN_PW)
        env["clock"]["offset"] = timedelta(hours=11, minutes=59)
        response = await c.get("/api/auth/me")
        assert response.status_code == 200
        assert "set-cookie" in response.headers  # uso renovou a validade e o cookie
        env["clock"]["offset"] = timedelta(hours=23, minutes=58)  # 11 h 59 min após o último uso
        assert (await c.get("/api/auth/me")).status_code == 200
        env["clock"]["offset"] = timedelta(hours=36)  # 12 h 2 min sem uso
        assert (await c.get("/api/auth/me")).status_code == 401
    async with env["factory"]() as session:
        assert (await session.scalars(select(UserSession))).all() == []


async def test_session_is_not_rewritten_on_every_request(env) -> None:
    async with client() as c:
        await login(c, "ana", ADMIN_PW)
        response = await c.get("/api/auth/me")
        assert "set-cookie" not in response.headers


async def test_password_change_and_disable_end_open_sessions(env) -> None:  # CA-9
    async with client() as admin, client() as morador:
        await login(admin, "ana", ADMIN_PW)
        await login(morador, "bruno", MORADOR_PW)
        async with env["factory"]() as session:
            await service.set_password(session, await service.get_user(session, "ana"),
                                       "senha-nova-123", utcnow())
            await service.set_active(session, await service.get_user(session, "bruno"), False)
        assert (await admin.get("/api/auth/me")).status_code == 401
        assert (await morador.get("/api/auth/me")).status_code == 401
        assert (await login(admin, "ana", ADMIN_PW)).status_code == 401
        assert (await login(admin, "ana", "senha-nova-123")).status_code == 200
        assert (await login(morador, "bruno", MORADOR_PW)).status_code == 401  # desativado


async def test_only_the_hash_is_stored_and_no_password_is_logged(env) -> None:  # CA-8
    async with client() as c:
        await login(c, "ana", "senha-errada-xyz")
        await login(c, "ana", ADMIN_PW)
        await c.post(f"/api/devices/{DEVICE}/commands", json={
            "cmd_id": str(uuid.uuid4()), "type": "DISARM", "confirm": True,
            "password": "outra-errada-xyz"})
    async with env["factory"]() as session:
        user = await service.get_user(session, "ana")
        assert user.password_hash.startswith("$argon2id$")
        audit = json.dumps([(r.username, r.action, r.target, r.detail) for r in
                            (await session.scalars(select(AuditEntry))).all()])
    for secret in (ADMIN_PW, "senha-errada-xyz", "outra-errada-xyz"):
        assert secret not in audit
        assert secret not in user.password_hash


# --- comandos --------------------------------------------------------------------------------

async def test_disarm_requires_the_users_password(env) -> None:  # CA-6
    cmd_id = str(uuid.uuid4())
    body = {"cmd_id": cmd_id, "type": "DISARM", "confirm": True}
    async with client() as c:
        await login(c, "bruno", MORADOR_PW)
        wrong = await c.post(f"/api/devices/{DEVICE}/commands",
                             json={**body, "password": ADMIN_PW})  # senha de outra pessoa
        assert wrong.status_code == 403
        assert wrong.json() == {"detail": "Senha incorreta."}
        assert env["broker"].published == []
        async with env["factory"]() as session:
            assert await session.get(Command, uuid.UUID(cmd_id)) is None

        ok = await c.post(f"/api/devices/{DEVICE}/commands",
                          json={**body, "password": MORADOR_PW})
        assert ok.status_code == 201
        assert ok.json()["requested_by"] == "bruno"
        assert len(env["broker"].published) == 1
        assert MORADOR_PW not in env["broker"].published[0][1]

        again = await c.post(f"/api/devices/{DEVICE}/commands",
                             json={**body, "password": MORADOR_PW})  # reenvio idempotente
        assert again.status_code == 200
    actions = await audit_actions(env["factory"])
    assert ("bruno", "disarm_password_failed", False) in actions
    assert actions[-1] == ("bruno", "command", True)


async def test_arm_does_not_need_password(env) -> None:
    async with client() as c:
        await login(c, "ana", ADMIN_PW)
        response = await c.post(f"/api/devices/{DEVICE}/commands",
                                json={"cmd_id": str(uuid.uuid4()), "type": "ARM"})
    assert response.status_code == 201
    assert response.json()["requested_by"] == "ana"


async def test_wrong_disarm_passwords_hit_the_attempt_limit(env) -> None:
    async with client() as c:
        await login(c, "ana", ADMIN_PW)
        body = {"type": "DISARM", "confirm": True, "password": "errada-123"}
        for _ in range(5):
            response = await c.post(f"/api/devices/{DEVICE}/commands",
                                    json={**body, "cmd_id": str(uuid.uuid4())})
            assert response.status_code == 403
        response = await c.post(f"/api/devices/{DEVICE}/commands",
                                json={**body, "password": ADMIN_PW, "cmd_id": str(uuid.uuid4())})
        assert response.status_code == 429
    assert env["broker"].published == []


# --- papéis ----------------------------------------------------------------------------------

async def test_roles_diag_and_audit(env) -> None:  # CA-7
    async with client() as admin, client() as morador:
        await login(admin, "ana", ADMIN_PW)
        await login(morador, "bruno", MORADOR_PW)

        assert (await admin.get(f"/api/devices/{DEVICE}")).json()["diag"] == {"heap_free": 1}
        assert (await morador.get(f"/api/devices/{DEVICE}")).json()["diag"] is None
        assert (await morador.get("/api/devices")).json()[0]["diag"] is None

        assert (await morador.get("/api/audit")).status_code == 403
        entries = (await admin.get("/api/audit?limit=2")).json()
        assert [e["action"] for e in entries] == ["login", "login"]
        assert entries[0]["username"] == "bruno"  # mais recente primeiro

        arm = await morador.post(f"/api/devices/{DEVICE}/commands",
                                 json={"cmd_id": str(uuid.uuid4()), "type": "ARM"})
        assert arm.status_code == 201  # morador arma e desarma (D-022)


async def test_users_are_unique_and_validated(env) -> None:
    async with env["factory"]() as session:
        for kwargs in ({"username": "ANA"}, {"username": "x"}, {"username": "com espaço"},
                       {"username": "novo", "role": "visitante"},
                       {"username": "novo", "password": "curta"}):
            params = {"password": "senha-valida", "role": "morador", **kwargs}
            with pytest.raises(service.UserError):
                await service.create_user(session, display_name=None, now=utcnow(), **params)
        count = len((await session.scalars(select(User))).all())
    assert count == 2
