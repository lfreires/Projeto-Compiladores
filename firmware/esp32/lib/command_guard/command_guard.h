// Validação de comandos pelo gateway antes de repassá-los à central (FT-002).
//
// Decide apenas o estágio RECEIVED do contrato (transporte): se o comando chegou íntegro, a tempo
// e uma única vez. Aceitar ou recusar a ordem continua sendo decisão da central (regra R1).
// Ordem das verificações: repetido → relógio → vencido → repassar.
// Memória fixa dos últimos COMMAND_GUARD_HISTORY cmd_id (apagada a cada boot: depois de um
// reinício, comandos antigos são barrados pela validade, já que o broker não guarda comandos).
// Módulo puro: testável no PC.
#pragma once

#include <stdint.h>

#include "domain.h"

#ifndef COMMAND_GUARD_HISTORY
#define COMMAND_GUARD_HISTORY 16
#endif

struct GuardVerdict {
  CommandOutcome outcome;  // Forwarded, Expired, Duplicate ou Invalid
  const char* reason;      // motivo padronizado do contrato, ou nullptr
};

void command_guard_init();

// `clock_synced` falso: o gateway não consegue conferir a validade (D-016).
GuardVerdict command_guard_check(const DecodedCommand& command, bool clock_synced, int64_t now_ms);
