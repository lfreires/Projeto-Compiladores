"""Validação do corpo do POST de comandos (não depende de banco nem de broker)."""

import uuid

import httpx
import pytest

from app.main import app


@pytest.fixture
async def client():
    transport = httpx.ASGITransport(app=app)  # sem lifespan: não conecta ao broker
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as c:
        yield c


async def test_disarm_without_confirmation_is_rejected(client) -> None:  # CA-2
    response = await client.post("/api/devices/central-01/commands",
                                 json={"cmd_id": str(uuid.uuid4()), "type": "DISARM"})
    assert response.status_code == 422
    assert "confirm" in response.text


@pytest.mark.parametrize("body", [
    {"cmd_id": "não-é-uuid", "type": "ARM"},
    {"cmd_id": str(uuid.uuid4()), "type": "ABRIR"},
    {"cmd_id": str(uuid.uuid4()), "type": "ARM", "extra": 1},
])
async def test_invalid_bodies_are_rejected(client, body) -> None:
    response = await client.post("/api/devices/central-01/commands", json=body)
    assert response.status_code == 422
