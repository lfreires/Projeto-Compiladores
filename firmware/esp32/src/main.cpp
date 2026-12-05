// Composição do gateway: inicializa os módulos na ordem certa e cria as tarefas.
// Nenhuma lógica de aplicação mora aqui (FIRMWARE.md §2).
#include <Arduino.h>

#include "device_info.h"
#include "event_source.h"
#include "gateway.h"
#include "watchdog.h"

#ifdef DEBUG_SOURCE
#include "debug_source.h"
#else
#include "fpga_source.h"
#endif

void setup() {
  Serial.begin(115200);
  device_info_init();  // boot_id e motivo do reset antes de qualquer mensagem
  watchdog_init();
  if (!event_source_init()) {
    // Sem a fila não há como receber retratos; o watchdog não ajudaria. Fica registrado.
    ESP_LOGE("main", "event_source init failed");
  }
  gateway_start();

#ifdef DEBUG_SOURCE
  debug_source_start();
#else
  fpga_source_start();  // build de produção: a central real na Basys 3 (FT-009)
#endif

  vTaskDelete(nullptr);  // encerra o loopTask do Arduino: tudo roda nas tarefas acima
}

void loop() {}
