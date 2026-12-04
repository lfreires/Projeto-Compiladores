// Contrato interno entre as origens de eventos e o gateway (FIRMWARE.md §3).
//
// Qualquer origem — Debug Source hoje, FPGA na FT-009 — entrega retratos completos da
// central por esta fila. O gateway não sabe nem precisa saber quem enviou.
#pragma once

#include <freertos/FreeRTOS.h>

#include "domain.h"

bool event_source_init();

// Usado pelas origens. Devolve false se a fila continuar cheia após `wait`.
bool event_source_publish(const SourceReport& report, TickType_t wait);

// Usado pelo gateway. Devolve false se nenhum retrato chegou dentro de `wait`.
bool event_source_receive(SourceReport* report, TickType_t wait);

// --- Comandos (FT-002): o mesmo canal, no sentido contrário -------------------------------------
// Gateway entrega à origem um comando já validado; a origem devolve o resultado da central.
bool event_source_submit_command(const CommandRequest& request);
bool event_source_receive_command(CommandRequest* request, TickType_t wait);
bool event_source_publish_result(const CommandResult& result, TickType_t wait);
bool event_source_receive_result(CommandResult* result, TickType_t wait);
