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
