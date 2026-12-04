"""Modelos Pydantic do contrato MQTT v1.

Espelham `contracts/mqtt/schemas/mqtt-v1.schema.json` (fonte de verdade). O teste
`tests/test_contract_examples.py` garante que ambos aceitam e recusam as mesmas mensagens.
"""

import json
from datetime import UTC, datetime
from enum import StrEnum
from typing import Annotated, Literal, Self
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

DeviceId = Annotated[str, StringConstraints(pattern=r"^[a-z0-9][a-z0-9-]{2,31}$")]
UInt32 = Annotated[int, Field(ge=0, le=0xFFFFFFFF)]
ZoneId = Annotated[int, Field(ge=1, le=4)]


class ZoneState(StrEnum):
    ISOLADA = "ISOLADA"
    MONITORA = "MONITORA"
    VIGIA = "VIGIA"
    CONFIRMA = "CONFIRMA"
    AL_NORMAL = "AL_NORMAL"
    AL_DEG = "AL_DEG"


ALARM_ZONE_STATES = frozenset({ZoneState.CONFIRMA, ZoneState.AL_NORMAL, ZoneState.AL_DEG})


class CentralState(StrEnum):
    DESARMADA = "DESARMADA"
    ARMADA = "ARMADA"
    ATRASO = "ATRASO"
    DISPARO = "DISPARO"


class Origin(StrEnum):
    DEBUG = "debug"
    FPGA = "fpga"


class EventType(StrEnum):
    ZONE_STATE_CHANGED = "zone_state_changed"
    CENTRAL_STATE_CHANGED = "central_state_changed"
    FAULT = "fault"


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", populate_by_name=True, frozen=True)


class Sensors(_Strict):
    a: bool | None = None
    b: bool | None = None


class _Envelope(_Strict):
    device_id: DeviceId
    boot_id: UInt32
    seq: Annotated[int, Field(ge=1, le=0xFFFFFFFF)]
    ts: datetime | None
    uptime_ms: Annotated[int, Field(ge=0)]
    origin: Origin
    test: bool

    @property
    def uid(self) -> str:
        """Identidade única da mensagem (contrato, seção 3)."""
        return f"{self.device_id}:{self.boot_id}:{self.seq}"


class EventMessage(_Envelope):
    schema_: Literal["perimeter.event/1"] = Field(alias="schema")
    type: EventType
    zone: ZoneId | None = None
    zone_state: ZoneState | None = None
    central_state: CentralState
    degraded: bool
    fault_code: Annotated[str, StringConstraints(pattern=r"^[a-z0-9_]{1,32}$")] | None = None
    fault_active: bool | None = None
    reason: Annotated[str, StringConstraints(max_length=64)] | None = None
    sensors: Sensors | None = None

    @model_validator(mode="after")
    def _required_by_type(self) -> Self:
        missing_zone = self.zone is None or self.zone_state is None
        if self.type is EventType.ZONE_STATE_CHANGED and missing_zone:
            raise ValueError("zone_state_changed exige zone e zone_state")
        if self.type is EventType.FAULT and (self.fault_code is None or self.fault_active is None):
            raise ValueError("fault exige fault_code e fault_active")
        return self


class ZoneSnapshot(_Strict):
    zone: ZoneId
    state: ZoneState
    al: bool
    deg: bool
    fault: bool
    sensors: Sensors | None = None


class StateMessage(_Envelope):
    schema_: Literal["perimeter.state/1"] = Field(alias="schema")
    central_state: CentralState
    degraded: bool
    zones: Annotated[list[ZoneSnapshot], Field(min_length=4, max_length=4)]


class StatusMessage(_Strict):
    schema_: Literal["perimeter.status/1"] = Field(alias="schema")
    device_id: DeviceId
    online: bool
    boot_id: UInt32
    fw_version: Annotated[str, StringConstraints(max_length=32)] | None = None
    reset_reason: Annotated[str, StringConstraints(max_length=32)] | None = None
    ts: datetime | None = None


class DiagMessage(_Strict):
    schema_: Literal["perimeter.diag/1"] = Field(alias="schema")
    device_id: DeviceId
    boot_id: UInt32
    uptime_ms: Annotated[int, Field(ge=0)]
    ts: datetime | None
    free_heap: Annotated[int, Field(ge=0)]
    min_free_heap: Annotated[int, Field(ge=0)]
    wifi_rssi: Annotated[int, Field(ge=-127, le=0)]
    outbox_depth: Annotated[int, Field(ge=0)]
    outbox_dropped: Annotated[int, Field(ge=0)]
    mqtt_reconnects: Annotated[int, Field(ge=0)]


class CommandType(StrEnum):
    ARM = "ARM"
    DISARM = "DISARM"


class CommandStage(StrEnum):
    RECEIVED = "RECEIVED"    # decisão do gateway (transporte)
    COMPLETED = "COMPLETED"  # decisão da central (execução)


class CommandOutcome(StrEnum):
    FORWARDED = "FORWARDED"
    EXPIRED = "EXPIRED"
    DUPLICATE = "DUPLICATE"
    INVALID = "INVALID"
    CONFIRMED = "CONFIRMED"
    REFUSED = "REFUSED"
    NO_RESPONSE = "NO_RESPONSE"


_OUTCOMES_BY_STAGE = {
    CommandStage.RECEIVED: {CommandOutcome.FORWARDED, CommandOutcome.EXPIRED,
                            CommandOutcome.DUPLICATE, CommandOutcome.INVALID},
    CommandStage.COMPLETED: {CommandOutcome.CONFIRMED, CommandOutcome.REFUSED,
                             CommandOutcome.NO_RESPONSE},
}


def iso_utc(moment: datetime) -> str:
    """Horário no formato do contrato: UTC, milissegundos e sufixo Z (o que o firmware lê)."""
    return moment.astimezone(UTC).isoformat(timespec="milliseconds").replace("+00:00", "Z")


class CommandMessage(_Strict):
    """Mensagem `cmd` publicada pelo backend (contrato, seção 5.5). Nunca retida."""

    schema_: Literal["perimeter.cmd/1"] = Field(default="perimeter.cmd/1", alias="schema")
    cmd_id: UUID
    type: CommandType
    issued_at: datetime
    expires_at: datetime
    requested_by: Annotated[str, StringConstraints(max_length=64)]

    def to_payload(self) -> str:
        return json.dumps({
            "schema": self.schema_, "cmd_id": str(self.cmd_id), "type": self.type.value,
            "issued_at": iso_utc(self.issued_at), "expires_at": iso_utc(self.expires_at),
            "requested_by": self.requested_by,
        })


class CommandResultMessage(_Envelope):
    schema_: Literal["perimeter.cmd_result/1"] = Field(alias="schema")
    cmd_id: UUID
    stage: CommandStage
    outcome: CommandOutcome
    central_state: CentralState | None = None
    reason: Annotated[str, StringConstraints(max_length=64)] | None = None

    @model_validator(mode="after")
    def _outcome_matches_stage(self) -> Self:
        if self.outcome not in _OUTCOMES_BY_STAGE[self.stage]:
            raise ValueError(f"outcome {self.outcome} não pertence ao estágio {self.stage}")
        return self


# Sufixo do tópico -> modelo das mensagens que chegam dos dispositivos.
INBOUND_MODELS: dict[str, type[_Strict]] = {
    "event": EventMessage,
    "state": StateMessage,
    "status": StatusMessage,
    "diag": DiagMessage,
    "cmd_result": CommandResultMessage,
}
