"""Formato das estatísticas na API (FT-005, contrato v0.4)."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

STATS_TIMEZONE = "America/Sao_Paulo"  # D-025: fronteiras de hora e dia no fuso de São Paulo


class ZoneStats(BaseModel):
    zone: int = Field(ge=1, le=4)
    triggers: int = Field(description="Disparos (incidentes) que incluíram a zona")
    degraded_triggers: int = Field(description="Desses, quantos foram degradados")
    fault_s: int = Field(description="Segundos com a zona em falha no período")


class StatsBucket(BaseModel):
    start: datetime = Field(description="Início do intervalo (hora ou dia no fuso de São Paulo)")
    triggers: int
    degraded_triggers: int


class StatsOut(BaseModel):
    device_id: str
    zone: int | None = Field(description="Zona filtrada, ou null para todas")
    start: datetime
    end: datetime
    include_test: bool
    bucket: Literal["hour", "day"] = Field(description="hour até 48 h de período; day acima")
    timezone: str = Field(description="Fuso das fronteiras dos intervalos")
    triggers: int = Field(description="Disparos: incidentes abertos no período (D-023)")
    degraded_triggers: int
    degraded_ratio: float | None = Field(
        description="degraded_triggers / triggers; null sem disparos")
    degraded_s: int = Field(description="Segundos com a central em modo degradado (ignora zone)")
    offline_s: int = Field(
        description="Segundos com a central offline (ignora zone e include_test)")
    by_zone: list[ZoneStats] = Field(description="Quatro zonas, ou só a filtrada")
    top_zones: list[int] = Field(description="Zonas com disparos, da mais frequente; empate: menor")
    series: list[StatsBucket] = Field(
        description="Todos os intervalos do período, inclusive zerados")
    hidden_test_triggers: int = Field(
        description="Disparos de teste deixados de fora (0 quando include_test=true)")
