"""As fixtures da API (usadas pelo painel) obedecem aos modelos de resposta do backend."""

import json
from pathlib import Path

import pytest
from pydantic import TypeAdapter

from app.modules.commands.router import CommandConflict, CommandCreate, CommandOut
from app.modules.devices.router import DeviceOverview
from app.modules.events.router import EventOut
from app.modules.incidents.router import IncidentOut

EXAMPLES = Path(__file__).resolve().parents[2] / "contracts" / "api" / "examples"

MODELS = {
    "device.alarm.json": TypeAdapter(DeviceOverview),
    "device.offline_stale.json": TypeAdapter(DeviceOverview),
    "device.never_reported.json": TypeAdapter(DeviceOverview),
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
}


def test_every_api_example_is_covered() -> None:
    found = {p.relative_to(EXAMPLES).as_posix() for p in EXAMPLES.rglob("*.json")}
    assert found == set(MODELS)


@pytest.mark.parametrize("name", MODELS)
def test_api_example_matches_response_model(name: str) -> None:
    payload = json.loads((EXAMPLES / name).read_text(encoding="utf-8"))
    MODELS[name].validate_python(payload, strict=False)


def test_overview_zones_are_zero_or_four_and_ordered() -> None:
    for name in ("device.alarm.json", "device.offline_stale.json", "device.never_reported.json"):
        zones = json.loads((EXAMPLES / name).read_text(encoding="utf-8"))["zones"]
        assert len(zones) in (0, 4)
        assert [z["zone"] for z in zones] == sorted(z["zone"] for z in zones)


def test_command_fixtures_report_terminal_consistently() -> None:
    """`terminal` nas fixtures bate com a regra do backend (status final ou não)."""
    for name in ("command.forwarded.json", "command.confirmed.json", "command.refused.json",
                 "command.no_response.json"):
        raw = json.loads((EXAMPLES / "commands" / name).read_text(encoding="utf-8"))
        assert CommandOut.model_validate(raw).terminal is raw["terminal"], name
