"""As fixtures da API (usadas pelo painel) obedecem aos modelos de resposta do backend."""

import json
from pathlib import Path

import pytest
from pydantic import TypeAdapter

from app.modules.auth.router import AuditOut, LoginIn, TooManyAttempts, UserOut
from app.modules.commands.router import CommandConflict, CommandCreate, CommandOut
from app.modules.devices.router import DeviceOverview
from app.modules.events.router import EventOut
from app.modules.incidents.router import IncidentOut
from app.modules.stats.schemas import StatsOut

EXAMPLES = Path(__file__).resolve().parents[2] / "contracts" / "api" / "examples"

MODELS = {
    "device.alarm.json": TypeAdapter(DeviceOverview),
    "device.offline_stale.json": TypeAdapter(DeviceOverview),
    "device.never_reported.json": TypeAdapter(DeviceOverview),
    "device.maintenance.json": TypeAdapter(DeviceOverview),
    "events.faults.json": TypeAdapter(list[EventOut]),
    "events.list.json": TypeAdapter(list[EventOut]),
    "incidents.list.json": TypeAdapter(list[IncidentOut]),
    "health.json": TypeAdapter(dict[str, object]),
    "commands/create.disarm.request.json": TypeAdapter(CommandCreate),
    "commands/command.forwarded.json": TypeAdapter(CommandOut),
    "commands/command.confirmed.json": TypeAdapter(CommandOut),
    "commands/command.refused.json": TypeAdapter(CommandOut),
    "commands/command.no_response.json": TypeAdapter(CommandOut),
    "commands/commands.list.json": TypeAdapter(list[CommandOut]),
    "commands/error.conflict_pending.json": TypeAdapter(CommandConflict),
    "commands/error.wrong_password.json": TypeAdapter(dict[str, str]),
    "auth/login.request.json": TypeAdapter(LoginIn),
    "auth/me.admin.json": TypeAdapter(UserOut),
    "auth/me.morador.json": TypeAdapter(UserOut),
    "auth/audit.list.json": TypeAdapter(list[AuditOut]),
    "auth/error.unauthenticated.json": TypeAdapter(dict[str, str]),
    "auth/error.invalid_credentials.json": TypeAdapter(dict[str, str]),
    "auth/error.too_many_attempts.json": TypeAdapter(TooManyAttempts),
    "stats/stats.week.json": TypeAdapter(StatsOut),
    "stats/stats.zone.json": TypeAdapter(StatsOut),
    "stats/stats.only_test.json": TypeAdapter(StatsOut),
}


def test_every_api_example_is_covered() -> None:
    found = {p.relative_to(EXAMPLES).as_posix() for p in EXAMPLES.rglob("*.json")}
    assert found == set(MODELS)


@pytest.mark.parametrize("name", MODELS)
def test_api_example_matches_response_model(name: str) -> None:
    payload = json.loads((EXAMPLES / name).read_text(encoding="utf-8"))
    MODELS[name].validate_python(payload, strict=False)


def test_overview_zones_are_zero_or_four_and_ordered() -> None:
    for name in ("device.alarm.json", "device.offline_stale.json", "device.never_reported.json",
                 "device.maintenance.json"):
        zones = json.loads((EXAMPLES / name).read_text(encoding="utf-8"))["zones"]
        assert len(zones) in (0, 4)
        assert [z["zone"] for z in zones] == sorted(z["zone"] for z in zones)


def test_command_fixtures_report_terminal_consistently() -> None:
    """`terminal` nas fixtures bate com a regra do backend (status final ou não)."""
    for name in ("command.forwarded.json", "command.confirmed.json", "command.refused.json",
                 "command.no_response.json"):
        raw = json.loads((EXAMPLES / "commands" / name).read_text(encoding="utf-8"))
        assert CommandOut.model_validate(raw).terminal is raw["terminal"], name


def test_error_fixtures_match_backend_messages() -> None:
    """As mensagens das fixtures são as mesmas que o backend devolve."""
    from app.modules.auth.router import INVALID_CREDENTIALS

    def load(name: str) -> dict:
        return json.loads((EXAMPLES / name).read_text(encoding="utf-8"))

    assert load("auth/error.invalid_credentials.json")["detail"] == INVALID_CREDENTIALS
    assert load("auth/error.unauthenticated.json")["detail"] == "não autenticado"
    assert load("commands/error.wrong_password.json")["detail"] == "Senha incorreta."
