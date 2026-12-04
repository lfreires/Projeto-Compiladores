"""Ciclo de vida do comando (contrato da API v0.2, seção Comandos). Funções puras."""

from dataclasses import dataclass
from enum import StrEnum

from app.contracts.mqtt_v1 import CommandOutcome, CommandStage


class CommandStatus(StrEnum):
    PENDING = "PENDING"
    FORWARDED = "FORWARDED"
    CONFIRMED = "CONFIRMED"
    REFUSED = "REFUSED"
    EXPIRED = "EXPIRED"
    INVALID = "INVALID"
    NO_RESPONSE = "NO_RESPONSE"


TERMINAL = frozenset({CommandStatus.CONFIRMED, CommandStatus.REFUSED, CommandStatus.EXPIRED,
                      CommandStatus.INVALID, CommandStatus.NO_RESPONSE})

# Resposta do gateway/central -> novo status. DUPLICATE não muda nada: o backend nunca reenvia
# um cmd_id, então só confirma que nada foi executado de novo.
_TRANSITIONS = {
    (CommandStage.RECEIVED, CommandOutcome.FORWARDED): CommandStatus.FORWARDED,
    (CommandStage.RECEIVED, CommandOutcome.EXPIRED): CommandStatus.EXPIRED,
    (CommandStage.RECEIVED, CommandOutcome.INVALID): CommandStatus.INVALID,
    (CommandStage.COMPLETED, CommandOutcome.CONFIRMED): CommandStatus.CONFIRMED,
    (CommandStage.COMPLETED, CommandOutcome.REFUSED): CommandStatus.REFUSED,
    (CommandStage.COMPLETED, CommandOutcome.NO_RESPONSE): CommandStatus.NO_RESPONSE,
}

# Motivo usado quando o próprio backend encerra o comando por falta de resposta (D-015).
GATEWAY_SILENT = "gateway_silent"


@dataclass(frozen=True, slots=True)
class Transition:
    status: CommandStatus
    forwarded: bool   # registrar forwarded_at
    completed: bool   # registrar completed_at


def apply_result(current: CommandStatus, stage: CommandStage,
                 outcome: CommandOutcome) -> Transition | None:
    """Novo status para uma resposta recebida, ou None se nada deve mudar.

    Respostas que chegam depois de um status terminal (por exemplo, um FORWARDED atrasado após
    o backend já ter marcado NO_RESPONSE) são ignoradas: o primeiro resultado final vale.
    """
    if current in TERMINAL:
        return None
    new = _TRANSITIONS.get((stage, outcome))
    if new is None or new == current:
        return None
    return Transition(new, forwarded=stage is CommandStage.RECEIVED, completed=new in TERMINAL)
