"""As fixtures da API (usadas pelo painel) obedecem aos modelos de resposta do backend."""

import json
from pathlib import Path

import pytest
from pydantic import TypeAdapter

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
}


def test_every_api_example_is_covered() -> None:
    assert {p.name for p in EXAMPLES.glob("*.json")} == set(MODELS)


@pytest.mark.parametrize("name", MODELS)
def test_api_example_matches_response_model(name: str) -> None:
    payload = json.loads((EXAMPLES / name).read_text(encoding="utf-8"))
    MODELS[name].validate_python(payload, strict=False)


def test_overview_zones_are_zero_or_four_and_ordered() -> None:
    for name in ("device.alarm.json", "device.offline_stale.json", "device.never_reported.json"):
        zones = json.loads((EXAMPLES / name).read_text(encoding="utf-8"))["zones"]
        assert len(zones) in (0, 4)
        assert [z["zone"] for z in zones] == sorted(z["zone"] for z in zones)
