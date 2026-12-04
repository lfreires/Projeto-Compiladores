"""Ciclo de vida do comando (FT-002, contrato da API v0.2)."""

import pytest

from app.contracts.mqtt_v1 import CommandOutcome as O
from app.contracts.mqtt_v1 import CommandStage as S
from app.modules.commands.rules import TERMINAL, CommandStatus, apply_result

C = CommandStatus


@pytest.mark.parametrize(("current", "stage", "outcome", "expected"), [
    (C.PENDING, S.RECEIVED, O.FORWARDED, C.FORWARDED),
    (C.PENDING, S.RECEIVED, O.EXPIRED, C.EXPIRED),
    (C.PENDING, S.RECEIVED, O.INVALID, C.INVALID),
    (C.FORWARDED, S.COMPLETED, O.CONFIRMED, C.CONFIRMED),
    (C.FORWARDED, S.COMPLETED, O.REFUSED, C.REFUSED),
    (C.FORWARDED, S.COMPLETED, O.NO_RESPONSE, C.NO_RESPONSE),
    # Resultado final antes do "recebido" (reentrega fora de ordem): vale o resultado.
    (C.PENDING, S.COMPLETED, O.CONFIRMED, C.CONFIRMED),
])
def test_transitions(current, stage, outcome, expected) -> None:
    transition = apply_result(current, stage, outcome)
    assert transition is not None
    assert transition.status is expected
    assert transition.completed == (expected in TERMINAL)
    assert transition.forwarded == (stage is S.RECEIVED)


def test_duplicate_changes_nothing() -> None:
    assert apply_result(C.FORWARDED, S.RECEIVED, O.DUPLICATE) is None


@pytest.mark.parametrize("terminal", sorted(TERMINAL))
def test_terminal_status_never_changes(terminal) -> None:
    # Ex.: FORWARDED atrasado depois de o backend já ter marcado NO_RESPONSE.
    for stage, outcome in [(S.RECEIVED, O.FORWARDED), (S.COMPLETED, O.CONFIRMED)]:
        assert apply_result(terminal, stage, outcome) is None


def test_repeated_forwarded_is_not_a_change() -> None:
    assert apply_result(C.FORWARDED, S.RECEIVED, O.FORWARDED) is None
