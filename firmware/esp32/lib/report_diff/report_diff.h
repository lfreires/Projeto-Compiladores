// Compara dois retratos da central e lista o que mudou.
//
// Cada mudança vira um `event` do contrato MQTT. Não há interpretação aqui: o gateway não
// sabe se uma mudança é "boa" ou "ruim", só que ela aconteceu (regra R1).
// Mudanças só de flags (al/deg/fault/sensores) ou de `degraded` não geram evento: aparecem
// no próximo `state`, que é publicado a cada novo retrato.
// Módulo puro: testável no PC.
#pragma once

#include <stddef.h>
#include <stdint.h>

#include "domain.h"

enum class ChangeKind : uint8_t { Central, Zone };

struct Change {
  ChangeKind kind;
  uint8_t zone;  // 1..4 quando kind == Zone; 0 caso contrário
};

// Uma mudança de central + uma por zona.
constexpr size_t REPORT_DIFF_MAX_CHANGES = 1 + ZONE_COUNT;

// Preenche `out` (central primeiro, depois zonas em ordem) e devolve quantas mudanças houve.
size_t report_diff_compute(const CentralReport& before, const CentralReport& after,
                           Change out[REPORT_DIFF_MAX_CHANGES]);
