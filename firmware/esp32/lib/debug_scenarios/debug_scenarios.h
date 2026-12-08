// Retratos prontos e cenários de manutenção da Debug Source (FT-001, FT-004, D-026).
//
// Só transforma um CentralReport: nada de console, fila ou FreeRTOS, para poder ser testado no PC.
// As flags derivadas (al/deg e MODO_DEGRADADO) servem apenas para o retrato ficar legível no painel;
// não reproduzem nenhuma regra da central real (regra R1).
// Compilado no build `debug` e nos testes nativos; nunca no `release` (RF-15).
#pragma once

#include <stdint.h>

#include "domain.h"

// Zona com flags coerentes com o estado (alarme em CONFIRMA/AL_NORMAL/AL_DEG; degradada em
// AL_DEG/ISOLADA), sem falha e sem leitura de sensores.
ZoneReport debug_fixture_zone(ZoneState state);
void debug_set_all_zones(CentralReport* report, ZoneState state);

// "1".."4" → 1..4; falso para qualquer outra coisa (inclusive nulo).
bool debug_parse_zone(const char* text, uint8_t* zone);

// Aplica um cenário da FT-004 ao retrato:
//   fault <1-4> on|off · isolate <1-4> [off] · scenario simultaneous · scenario degraded <1-4> · recover
// Devolve false (retrato intacto) se a linha não for um cenário válido, para o console tentar os
// outros comandos ou avisar "comando invalido". Depois de aplicar, recalcula `degraded`.
bool debug_apply_scenario(CentralReport* report, const char* cmd, const char* arg1,
                          const char* arg2);
