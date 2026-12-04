"""Garante que JSON Schema (fonte de verdade), exemplos e modelos Pydantic concordam."""

import json
from pathlib import Path

import pytest
from jsonschema import Draft202012Validator, FormatChecker
from pydantic import ValidationError

from app.contracts.mqtt_v1 import (
    CommandMessage,
    CommandResultMessage,
    DiagMessage,
    EventMessage,
    StateMessage,
    StatusMessage,
)

CONTRACTS = Path(__file__).resolve().parents[2] / "contracts" / "mqtt"
SCHEMA = json.loads((CONTRACTS / "schemas" / "mqtt-v1.schema.json").read_text(encoding="utf-8"))

EXAMPLES = {
    "event.zone_alarm.json": ("event", EventMessage),
    "event.central_disarmed.json": ("event", EventMessage),
    "state.json": ("state", StateMessage),
    "status.online.json": ("status", StatusMessage),
    "status.lwt.json": ("status", StatusMessage),
    "diag.json": ("diag", DiagMessage),
    "cmd.arm.json": ("cmd", CommandMessage),
    "cmd_result.received.json": ("cmd_result", CommandResultMessage),
}


def validator_for(definition: str) -> Draft202012Validator:
    return Draft202012Validator({"$ref": f"#/$defs/{definition}", "$defs": SCHEMA["$defs"]},
                                format_checker=FormatChecker())


def load(name: str) -> dict:
    return json.loads((CONTRACTS / "examples" / name).read_text(encoding="utf-8"))


def test_every_example_is_covered() -> None:
    assert {p.name for p in (CONTRACTS / "examples").glob("*.json")} == set(EXAMPLES)


@pytest.mark.parametrize("name", EXAMPLES)
def test_example_matches_schema_and_model(name: str) -> None:
    definition, model = EXAMPLES[name]
    payload = load(name)
    validator_for(definition).validate(payload)
    if model is not None:
        parsed = model.model_validate(payload)
        assert parsed.model_dump(mode="json", by_alias=True, exclude_none=True)["schema"] \
            == payload["schema"]


INVALID_EVENTS = {
    "zona fora do intervalo": {"zone": 5},
    "estado de zona desconhecido": {"zone_state": "ALARME"},
    "zone_state_changed sem zona": {"zone": None},
    "campo extra": {"extra": 1},
    "device_id com maiúsculas": {"device_id": "Central-01"},
    "seq zero": {"seq": 0},
    "versão de schema errada": {"schema": "perimeter.event/2"},
}


@pytest.mark.parametrize("change", INVALID_EVENTS.values(), ids=INVALID_EVENTS.keys())
def test_schema_and_model_reject_the_same_invalid_events(change: dict) -> None:
    payload = load("event.zone_alarm.json") | change
    payload = {k: v for k, v in payload.items() if v is not None}
    assert not validator_for("event").is_valid(payload)
    with pytest.raises(ValidationError):
        EventMessage.model_validate(payload)


def test_event_uid_follows_contract() -> None:
    event = EventMessage.model_validate(load("event.zone_alarm.json"))
    assert event.uid == "central-01:12:345"


def test_outgoing_command_payload_matches_schema() -> None:
    """O que o backend publica em `cmd` é válido pelo schema (inclusive o formato de horário)."""
    message = CommandMessage.model_validate(load("cmd.arm.json"))
    payload = json.loads(message.to_payload())
    validator_for("cmd").validate(payload)
    assert payload == load("cmd.arm.json")


def test_cmd_result_outcome_must_match_stage() -> None:
    payload = load("cmd_result.received.json") | {"outcome": "CONFIRMED"}  # RECEIVED não confirma
    assert not validator_for("cmd_result").is_valid(payload)
    with pytest.raises(ValidationError):
        CommandResultMessage.model_validate(payload)
