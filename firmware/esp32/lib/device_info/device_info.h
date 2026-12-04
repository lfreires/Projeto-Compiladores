// Identidade do boot, motivo do último reset e relógio (FIRMWARE.md §6).
//
// `boot_id` é persistido na NVS e incrementado a cada boot; junto com `seq` forma a identidade
// única de cada mensagem (contrato MQTT, seção 3). O relógio vem do SNTP; até sincronizar,
// os horários são enviados como null e só o uptime vale.
#pragma once

#include <stddef.h>
#include <stdint.h>

constexpr size_t ISO_TIMESTAMP_BYTES = 25;  // "2026-12-03T14:05:12.345Z" + '\0'

// Lê e incrementa o boot_id e registra o motivo do reset. Chamar uma vez, no início do setup().
void device_info_init();

uint32_t device_info_boot_id();
const char* device_info_reset_reason();  // ex.: "POWERON", "TASK_WDT", "PANIC"
uint64_t device_info_uptime_ms();

// Inicia o SNTP (não bloqueia). Chamar depois que o Wi-Fi conectar.
void clock_start();

// Escreve o horário atual em ISO-8601 UTC. Devolve false se o relógio ainda não sincronizou.
bool clock_now_iso(char out[ISO_TIMESTAMP_BYTES]);

// Horário atual em ms desde a época (UTC). Devolve false se o relógio ainda não sincronizou.
bool clock_now_epoch_ms(int64_t* out_ms);
