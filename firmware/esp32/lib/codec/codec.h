// Serialização das mensagens do contrato MQTT v1 (contracts/mqtt) em JSON.
//
// Toda função escreve em um buffer do chamador e devolve o tamanho escrito, ou 0 se a
// mensagem não coube (o chamador trata como erro). Nenhuma alocação persistente.
// Módulo puro: testável no PC.
#pragma once

#include <stddef.h>
#include <stdint.h>

#include "domain.h"
#include "report_diff.h"

// Envelope comum de event/state (contrato, seção 3).
struct MessageMeta {
  const char* device_id;
  uint32_t boot_id;
  uint32_t seq;
  const char* ts;  // ISO-8601 UTC, ou nullptr se o relógio não sincronizou (vira null)
  uint64_t uptime_ms;
  Origin origin;
  bool test;
};

struct DiagInfo {
  uint32_t free_heap;
  uint32_t min_free_heap;
  int8_t wifi_rssi;
  uint32_t outbox_depth;
  uint32_t outbox_dropped;
  uint32_t mqtt_reconnects;
};

// Código do evento `fault` de zona (contrato MQTT v1, FT-004): sinal F_Z da central.
constexpr const char* FAULT_CODE_ZONE = "zone_fault";

// `event` para uma mudança calculada por report_diff (zone_state_changed, central_state_changed
// ou fault).
size_t codec_encode_event(const MessageMeta& meta, const CentralReport& report, const Change& change,
                          const char* reason, char* out, size_t capacity);

size_t codec_encode_state(const MessageMeta& meta, const CentralReport& report, char* out,
                          size_t capacity);

// `status`. Campos opcionais com nullptr são omitidos (o LWT usa só os obrigatórios).
size_t codec_encode_status(const char* device_id, bool online, uint32_t boot_id,
                           const char* fw_version, const char* reset_reason, const char* ts,
                           char* out, size_t capacity);

// --- Comandos (FT-002) ------------------------------------------------------------------------

// Horário ISO-8601 UTC do contrato ("2026-12-03T14:20:15.000Z", milissegundos opcionais)
// para epoch em ms. Devolve false se o texto não estiver nesse formato.
bool codec_parse_iso8601_ms(const char* text, int64_t* out_ms);

enum class DecodeStatus : uint8_t { Ok, BadPayload };

// Lê um `perimeter.cmd/1`. Em BadPayload, `out->cmd_id` ainda vem preenchido se o campo existir
// (para responder INVALID ao comando certo); vazio caso contrário.
DecodeStatus codec_decode_command(const char* json, size_t length, DecodedCommand* out);

// `cmd_result` com o estágio derivado do resultado.
size_t codec_encode_cmd_result(const MessageMeta& meta, const CommandResult& result, char* out,
                               size_t capacity);

size_t codec_encode_diag(const char* device_id, uint32_t boot_id, uint64_t uptime_ms,
                         const char* ts, const DiagInfo& diag, char* out, size_t capacity);
