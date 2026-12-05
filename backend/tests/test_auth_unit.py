"""Partes puras da autenticação: hash de senha, limite de tentativas e rotas sem sessão."""

import httpx
import pytest

from app.main import app
from app.modules.auth import passwords
from app.modules.auth.limiter import AttemptLimiter


class Clock:
    def __init__(self) -> None:
        self.now = 1000.0

    def __call__(self) -> float:
        return self.now


# --- senha -----------------------------------------------------------------------------------

def test_hash_is_argon2id_and_never_the_password() -> None:  # CA-8
    hashed = passwords.hash_password("segredo-123")
    assert hashed.startswith("$argon2id$")
    assert "segredo-123" not in hashed
    assert passwords.verify_password(hashed, "segredo-123")
    assert not passwords.verify_password(hashed, "segredo-124")


def test_missing_or_broken_hash_never_verifies() -> None:
    assert not passwords.verify_password(None, "usuario-inexistente")
    assert not passwords.verify_password("não-é-hash", "qualquer")


@pytest.mark.parametrize("password", ["", "1234567", "x" * 129])
def test_new_password_rules(password: str) -> None:
    with pytest.raises(ValueError):
        passwords.check_new_password(password)


def test_new_password_minimum_is_accepted() -> None:
    passwords.check_new_password("12345678")


# --- limite de tentativas --------------------------------------------------------------------

def test_sixth_attempt_is_blocked_until_window_passes() -> None:  # CA-3
    clock = Clock()
    limiter = AttemptLimiter(max_failures=5, window_s=900, clock=clock)
    for _ in range(5):
        assert limiter.retry_after("user:ana") == 0
        limiter.record_failure("user:ana")
        clock.now += 10
    assert limiter.retry_after("user:ana") == 900 - 50
    clock.now += 900 - 50
    assert limiter.retry_after("user:ana") == 0


def test_window_slides_one_failure_at_a_time() -> None:
    clock = Clock()
    limiter = AttemptLimiter(max_failures=2, window_s=100, clock=clock)
    limiter.record_failure("k")
    clock.now += 60
    limiter.record_failure("k")
    assert limiter.retry_after("k") == 40
    clock.now += 40
    assert limiter.retry_after("k") == 0
    limiter.record_failure("k")
    assert limiter.retry_after("k") == 60


def test_keys_are_independent_and_any_blocked_key_blocks() -> None:
    limiter = AttemptLimiter(max_failures=1, window_s=100, clock=Clock())
    limiter.record_failure("user:ana", "ip:10.0.0.1")
    assert limiter.retry_after("user:bia", "ip:10.0.0.2") == 0
    assert limiter.retry_after("user:bia", "ip:10.0.0.1") > 0
    limiter.reset("user:ana")
    assert limiter.retry_after("user:ana") == 0
    assert limiter.retry_after("ip:10.0.0.1") > 0


def test_checks_in_flight_count_against_the_limit() -> None:  # CA-3, pedidos simultâneos
    limiter = AttemptLimiter(max_failures=2, window_s=100, clock=Clock())
    assert limiter.begin("k") == 0
    assert limiter.begin("k") == 0
    assert limiter.begin("k") > 0  # duas conferências em andamento já ocupam o limite
    limiter.end("k", failed=True)
    limiter.end("k", failed=True)
    assert limiter.begin("k") == 100  # agora é a janela das falhas


def test_successful_check_releases_its_reservation() -> None:
    limiter = AttemptLimiter(max_failures=1, window_s=100, clock=Clock())
    assert limiter.begin("user:ana", "ip:1") == 0
    limiter.end("user:ana", "ip:1", failed=False)
    assert limiter.begin("user:ana", "ip:1") == 0


# --- rotas sem sessão (não tocam no banco: sem cookie, recusa antes) -------------------------

@pytest.fixture
async def client():
    transport = httpx.ASGITransport(app=app)  # sem lifespan: não conecta ao broker
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as c:
        yield c


PROTECTED = [
    ("GET", "/api/devices"),
    ("GET", "/api/devices/central-01"),
    ("GET", "/api/events"),
    ("GET", "/api/incidents"),
    ("GET", "/api/devices/central-01/commands"),
    ("GET", "/api/commands/6f1c2b9e-3d4a-4b8e-9a51-2c7d8e9f0a12"),
    ("POST", "/api/devices/central-01/commands"),
    ("GET", "/api/stream"),
    ("GET", "/api/auth/me"),
    ("GET", "/api/audit"),
    ("GET", "/api/stats"),
]


@pytest.mark.parametrize(("method", "path"), PROTECTED)
async def test_every_route_requires_a_session(client, method: str, path: str) -> None:  # CA-1
    body = {"cmd_id": "x", "type": "ABRIR"} if method == "POST" else None
    response = await client.request(method, path, json=body)
    assert response.status_code == 401
    assert response.json() == {"detail": "não autenticado"}


def test_route_list_is_complete() -> None:
    """Rota nova precisa entrar em PROTECTED (ou ser pública de propósito)."""
    public = {"/api/health", "/api/auth/login", "/api/auth/logout"}
    paths = set(app.openapi()["paths"])
    templated = {p for _, p in PROTECTED} | {"/api/devices/{device_id}",
                                             "/api/devices/{device_id}/commands",
                                             "/api/commands/{cmd_id}"}
    assert paths - public <= templated
