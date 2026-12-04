// Tarefa principal do gateway (FIRMWARE.md §4).
//
// Única dona de MQTT, outbox e retrato atual. A cada iteração: consome retratos da
// event_source, gera eventos pelas diferenças, atende a rede, esvazia a outbox, publica
// estado e diagnóstico e alimenta o watchdog.
#pragma once

#include <stddef.h>
#include <stdint.h>

void gateway_start();

// Fotografia de diagnóstico para o console. Leitura de outra tarefa: valores podem estar
// uma iteração defasados, o que é aceitável para exibição.
struct GatewayStatus {
  bool connected;
  uint32_t boot_id;
  uint32_t last_seq;
  size_t outbox_depth;
  uint32_t outbox_dropped;
  uint32_t mqtt_reconnects;
};
GatewayStatus gateway_status();

#ifdef DEBUG_SOURCE
// Somente debug: faz a tarefa gateway parar de alimentar o watchdog (demonstração do reset).
void gateway_request_hang();
#endif
