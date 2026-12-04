"""Regras de agrupamento de eventos em incidentes (FT-001, "Regras do backend").

Funções puras, sem banco: fáceis de testar e de alterar durante a arguição.
Note que isto NÃO decide se houve intrusão — isso é papel da central (FPGA). Aqui só se
organiza o histórico do que a central já decidiu.
"""

from dataclasses import dataclass
from enum import StrEnum

from app.contracts.mqtt_v1 import ALARM_ZONE_STATES, CentralState, EventType, ZoneState


class Action(StrEnum):
    NONE = "none"
    OPEN = "open"          # primeira zona em alarme: novo disparo
    ADD_ZONE = "add_zone"  # outra zona entrou em alarme no mesmo disparo
    UPDATE = "update"      # mesma zona mudou entre estados de alarme (ex.: confirmação)
    CLOSE = "close"        # central desarmada


@dataclass(frozen=True, slots=True)
class EventFacts:
    type: EventType
    zone: int | None
    zone_state: ZoneState | None
    central_state: CentralState


def decide(open_zones: frozenset[int] | None, facts: EventFacts) -> Action:
    """`open_zones` são as zonas do incidente aberto, ou None se não há incidente aberto."""
    has_open = open_zones is not None

    if facts.type is EventType.CENTRAL_STATE_CHANGED:
        return Action.CLOSE if has_open and facts.central_state is CentralState.DESARMADA \
            else Action.NONE

    if facts.type is EventType.ZONE_STATE_CHANGED and facts.zone_state in ALARM_ZONE_STATES:
        if not has_open:
            return Action.OPEN
        return Action.UPDATE if facts.zone in open_zones else Action.ADD_ZONE

    return Action.NONE


def notifies(action: Action) -> bool:
    """Só um novo disparo ou uma nova zona violada geram alerta (evita alertas repetidos)."""
    return action in (Action.OPEN, Action.ADD_ZONE)
