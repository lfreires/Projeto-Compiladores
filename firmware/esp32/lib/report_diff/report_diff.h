// Compara dois retratos da central e lista o que mudou.
//
// Cada mudança vira um `event` do contrato MQTT. Não há interpretação aqui: o gateway não
// sabe se uma mudança é "boa" ou "ruim", só que ela aconteceu (regra R1).
// A falha de uma zona (`fault`) gera evento próprio (FT-004). As demais flags (al/deg/sensores)
// e `degraded` não geram evento: aparecem no próximo `state`, publicado a cada novo retrato.
// Módulo puro: testável no PC.
#pragma once

#include <stddef.h>
#include <stdint.h>

#include "domain.h"

enum class ChangeKind : uint8_t { Central, Zone, Fault };

struct Change {
  ChangeKind kind;
  uint8_t zone;  // 1..4 quando kind == Zone ou Fault; 0 caso contrário
  bool active;   // kind == Fault: a falha começou (true) ou terminou (false)
};

// Uma mudança de central + até duas por zona (estado e falha).
constexpr size_t REPORT_DIFF_MAX_CHANGES = 1 + 2 * ZONE_COUNT;

// Preenche `out` (central primeiro; depois, por zona em ordem, estado e falha) e devolve quantas
// mudanças houve.
size_t report_diff_compute(const CentralReport& before, const CentralReport& after,
                           Change out[REPORT_DIFF_MAX_CHANGES]);
