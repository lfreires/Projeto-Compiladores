"""Regras de incidente da FT-001 (CA-5 e CA-6)."""

import pytest

from app.contracts.mqtt_v1 import CentralState, EventType, ZoneState
from app.modules.incidents.rules import Action, EventFacts, decide, notifies

ARMED = CentralState.ARMADA


def zone(zone_id: int, state: ZoneState, central: CentralState = ARMED) -> EventFacts:
    return EventFacts(EventType.ZONE_STATE_CHANGED, zone_id, state, central)


def central(state: CentralState) -> EventFacts:
    return EventFacts(EventType.CENTRAL_STATE_CHANGED, None, None, state)


@pytest.mark.parametrize("state", [ZoneState.CONFIRMA, ZoneState.AL_NORMAL, ZoneState.AL_DEG])
def test_first_alarm_opens_incident_and_notifies(state: ZoneState) -> None:
    action = decide(None, zone(1, state))
    assert action is Action.OPEN
    assert notifies(action)


@pytest.mark.parametrize("state", [ZoneState.VIGIA, ZoneState.MONITORA, ZoneState.ISOLADA])
def test_non_alarm_states_do_nothing(state: ZoneState) -> None:
    assert decide(None, zone(1, state)) is Action.NONE
    assert decide(frozenset({1}), zone(2, state)) is Action.NONE


def test_second_zone_joins_same_incident_and_notifies() -> None:  # CA-5
    action = decide(frozenset({1}), zone(2, ZoneState.AL_NORMAL))
    assert action is Action.ADD_ZONE
    assert notifies(action)


def test_confirmation_by_second_sensor_is_not_a_new_trigger() -> None:  # CA-6
    action = decide(frozenset({1}), zone(1, ZoneState.AL_NORMAL))
    assert action is Action.UPDATE
    assert not notifies(action)


def test_disarm_closes_open_incident() -> None:
    assert decide(frozenset({1, 3}), central(CentralState.DESARMADA)) is Action.CLOSE


def test_disarm_without_incident_and_other_central_changes_do_nothing() -> None:
    assert decide(None, central(CentralState.DESARMADA)) is Action.NONE
    assert decide(frozenset({1}), central(CentralState.DISPARO)) is Action.NONE


def test_fault_event_does_not_open_incident() -> None:
    assert decide(None, EventFacts(EventType.FAULT, 2, None, ARMED)) is Action.NONE
