"""Validação do corpo do POST de comandos (não depende de banco nem de broker)."""

import uuid

import httpx
import pytest

from app.main import app
from app.modules.auth.deps import current_user
from app.modules.auth.models import User


@pytest.fixture
async def client():
    app.dependency_overrides[current_user] = lambda: User(
        id=1, username="ana", display_name="Ana", role="admin", password_hash="-", active=True)
    transport = httpx.ASGITransport(app=app)  # sem lifespan: não conecta ao broker
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as c:
        yield c
    app.dependency_overrides.clear()


async def test_disarm_without_confirmation_is_rejected(client) -> None:  # FT-002 CA-2
    response = await client.post("/api/devices/central-01/commands",
                                 json={"cmd_id": str(uuid.uuid4()), "type": "DISARM",
                                       "password": "segredo-123"})
    assert response.status_code == 422
    assert "confirm" in response.text


async def test_disarm_without_password_is_rejected(client) -> None:  # FT-003 CA-6
    response = await client.post("/api/devices/central-01/commands",
                                 json={"cmd_id": str(uuid.uuid4()), "type": "DISARM",
                                       "confirm": True})
    assert response.status_code == 422
    assert "password" in response.text


@pytest.mark.parametrize("body", [
    {"cmd_id": "não-é-uuid", "type": "ARM"},
    {"cmd_id": str(uuid.uuid4()), "type": "ABRIR"},
    {"cmd_id": str(uuid.uuid4()), "type": "ARM", "extra": 1},
    {"cmd_id": str(uuid.uuid4()), "type": "DISARM", "confirm": True, "password": ""},
    {"cmd_id": str(uuid.uuid4()), "type": "DISARM", "confirm": True, "password": "x" * 129},
])
async def test_invalid_bodies_are_rejected(client, body) -> None:
    response = await client.post("/api/devices/central-01/commands", json=body)
    assert response.status_code == 422
