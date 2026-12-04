#include "gateway.h"

#include <Arduino.h>
#include <esp_log.h>
#include <string.h>

#include "app_config.h"
#include "codec.h"
#include "command_guard.h"
#include "device_info.h"
#include "event_source.h"
#include "net.h"
#include "event_outbox.h"
#include "report_diff.h"
#include "watchdog.h"

[[maybe_unused]] static const char* TAG = "gateway";

namespace {

SourceReport current{};
bool has_current = false;
bool state_dirty = false;    // há retrato novo a publicar (retido)
bool announce_online = false;  // sessão nova: publicar status online e retrato
uint32_t seq = 0;
uint32_t last_diag_ms = 0;
volatile bool hang_requested = false;

// Comandos repassados à central aguardando resposta (FT-002).
struct PendingCommand {
  bool used;
  char cmd_id[CMD_ID_LEN + 1];
  uint32_t deadline_ms;
};
PendingCommand pending[MAX_PENDING_COMMANDS];

// O LWT precisa existir enquanto o cliente MQTT existir.
char will_payload[SMALL_PAYLOAD_MAX_BYTES];

MessageMeta next_meta(char ts[ISO_TIMESTAMP_BYTES]) {
  return {DEVICE_ID,
          device_info_boot_id(),
          ++seq,
          clock_now_iso(ts) ? ts : nullptr,
          device_info_uptime_ms(),
          current.origin,
          current.test};
}

uint16_t publish_event(const char* topic, const char* payload, size_t length, void*) {
  return net_publish(topic, payload, length, 1, false);
}

void queue_event(const Change& change) {
  char ts[ISO_TIMESTAMP_BYTES];
  char payload[SMALL_PAYLOAD_MAX_BYTES];
  const MessageMeta meta = next_meta(ts);
  const size_t length =
      codec_encode_event(meta, current.report, change, current.reason, payload, sizeof(payload));
  if (length == 0 || !event_outbox_push(TOPIC_EVENT, payload, length)) {
    ESP_LOGE(TAG, "event dropped seq=%lu (encode/outbox)", static_cast<unsigned long>(meta.seq));
    return;
  }
  ESP_LOGI(TAG, "event queued seq=%lu zone=%u depth=%u", static_cast<unsigned long>(meta.seq),
           change.zone, static_cast<unsigned>(event_outbox_depth()));
}

CommandResult make_result(const char* cmd_id, CommandOutcome outcome, const char* reason) {
  CommandResult result{};
  strncpy(result.cmd_id, cmd_id, CMD_ID_LEN);
  result.outcome = outcome;
  if (reason != nullptr) strncpy(result.reason, reason, REASON_MAX_LEN - 1);
  return result;
}

// cmd_result vai pela outbox: entrega confirmada como os eventos.
void queue_cmd_result(const CommandResult& result) {
  char ts[ISO_TIMESTAMP_BYTES];
  char payload[SMALL_PAYLOAD_MAX_BYTES];
  const MessageMeta meta = next_meta(ts);
  const size_t length = codec_encode_cmd_result(meta, result, payload, sizeof(payload));
  if (length == 0 || !event_outbox_push(TOPIC_CMD_RESULT, payload, length)) {
    ESP_LOGE(TAG, "cmd_result dropped cmd=%s", result.cmd_id);
    return;
  }
  ESP_LOGI(TAG, "cmd_result cmd=%.8s %s/%s", result.cmd_id,
           command_stage_name(command_outcome_stage(result.outcome)),
           command_outcome_name(result.outcome));
}

void remember_pending(const char* cmd_id, uint32_t now) {
  for (PendingCommand& slot : pending) {
    if (!slot.used) {
      slot.used = true;
      strncpy(slot.cmd_id, cmd_id, CMD_ID_LEN);
      slot.cmd_id[CMD_ID_LEN] = '\0';
      slot.deadline_ms = now + CENTRAL_RESPONSE_TIMEOUT_MS;
      return;
    }
  }
  ESP_LOGW(TAG, "pending commands full cmd=%.8s", cmd_id);  // cairá no NO_RESPONSE da API
}

bool take_pending(const char* cmd_id) {
  for (PendingCommand& slot : pending) {
    if (slot.used && strcmp(slot.cmd_id, cmd_id) == 0) {
      slot.used = false;
      return true;
    }
  }
  return false;
}

// Chamado dentro de net_service(), portanto na própria tarefa gateway.
void on_command(const char* payload, size_t length) {
  DecodedCommand command;
  if (codec_decode_command(payload, length, &command) != DecodeStatus::Ok) {
    if (command.cmd_id[0] != '\0') {
      queue_cmd_result(make_result(command.cmd_id, CommandOutcome::Invalid, "bad_payload"));
    } else {
      ESP_LOGW(TAG, "command without valid cmd_id ignored");
    }
    return;
  }
  int64_t now_ms = 0;
  const bool clock_synced = clock_now_epoch_ms(&now_ms);
  const GuardVerdict verdict = command_guard_check(command, clock_synced, now_ms);
  queue_cmd_result(make_result(command.cmd_id, verdict.outcome, verdict.reason));
  if (verdict.outcome != CommandOutcome::Forwarded) return;

  CommandRequest request{};
  strncpy(request.cmd_id, command.cmd_id, CMD_ID_LEN);
  request.type = command.type;
  if (!event_source_submit_command(request)) ESP_LOGW(TAG, "command queue full");
  remember_pending(command.cmd_id, millis());
}

// Respostas da central e prazos vencidos (central em silêncio).
void service_command_results(uint32_t now) {
  CommandResult result;
  while (event_source_receive_result(&result, 0)) {
    if (take_pending(result.cmd_id)) {
      queue_cmd_result(result);
    } else {
      ESP_LOGW(TAG, "late central result ignored cmd=%.8s", result.cmd_id);
    }
  }
  for (PendingCommand& slot : pending) {
    if (slot.used && static_cast<int32_t>(now - slot.deadline_ms) >= 0) {
      slot.used = false;
      queue_cmd_result(make_result(slot.cmd_id, CommandOutcome::NoResponse, "central_silent"));
    }
  }
}

void handle_report(const SourceReport& incoming) {
  if (!has_current) {  // primeiro retrato após o boot: é a linha de base, não uma mudança
    current = incoming;
    has_current = true;
    state_dirty = true;
    ESP_LOGI(TAG, "baseline central=%s", central_state_name(current.report.central));
    return;
  }
  Change changes[REPORT_DIFF_MAX_CHANGES];
  const size_t count = report_diff_compute(current.report, incoming.report, changes);
  const bool changed = !central_report_equal(current.report, incoming.report);
  current = incoming;
  for (size_t i = 0; i < count; ++i) queue_event(changes[i]);
  state_dirty |= changed;
}

bool publish_status_online() {
  char ts[ISO_TIMESTAMP_BYTES];
  char payload[SMALL_PAYLOAD_MAX_BYTES];
  const size_t length = codec_encode_status(
      DEVICE_ID, true, device_info_boot_id(), FW_VERSION, device_info_reset_reason(),
      clock_now_iso(ts) ? ts : nullptr, payload, sizeof(payload));
  return length > 0 && net_publish(TOPIC_STATUS, payload, length, 1, true) != 0;
}

bool publish_state() {
  char ts[ISO_TIMESTAMP_BYTES];
  static char payload[STATE_PAYLOAD_MAX_BYTES];  // estático: não pesa na pilha da tarefa
  const size_t length = codec_encode_state(next_meta(ts), current.report, payload, sizeof(payload));
  if (length == 0) {
    ESP_LOGE(TAG, "state encode failed");
    return false;
  }
  return net_publish(TOPIC_STATE, payload, length, 1, true) != 0;
}

void publish_diag(uint32_t now) {
  if (now - last_diag_ms < DIAG_PERIOD_MS) return;
  last_diag_ms = now;
  const DiagInfo diag{ESP.getFreeHeap(),         ESP.getMinFreeHeap(), net_rssi(),
                      static_cast<uint32_t>(event_outbox_depth()), event_outbox_dropped(),
                      net_reconnect_count()};
  char ts[ISO_TIMESTAMP_BYTES];
  char payload[SMALL_PAYLOAD_MAX_BYTES];
  const size_t length =
      codec_encode_diag(DEVICE_ID, device_info_boot_id(), device_info_uptime_ms(),
                        clock_now_iso(ts) ? ts : nullptr, diag, payload, sizeof(payload));
  if (length > 0) net_publish(TOPIC_DIAG, payload, length, 0, false);
}

void update_led(uint32_t now) {
  const bool on = net_is_connected() || (now / LED_BLINK_PERIOD_MS) % 2 == 0;
  digitalWrite(PIN_STATUS_LED, on ? HIGH : LOW);
}

void on_connected() {
  announce_online = true;
  state_dirty = has_current;
  last_diag_ms = millis() - DIAG_PERIOD_MS;  // diag logo após conectar
}

void on_disconnected() { event_outbox_on_disconnect(); }

void gateway_task(void*) {
  watchdog_subscribe_current_task();
  SourceReport incoming;
  for (;;) {
    if (event_source_receive(&incoming, pdMS_TO_TICKS(GATEWAY_TICK_MS))) {
      do {
        handle_report(incoming);
      } while (event_source_receive(&incoming, 0));
    }

    net_service();
    const uint32_t now = millis();
    service_command_results(now);
    if (net_is_connected()) {
      if (announce_online && publish_status_online()) announce_online = false;
      if (!announce_online && state_dirty && has_current && publish_state()) state_dirty = false;
      event_outbox_flush(publish_event, nullptr, OUTBOX_FLUSH_BATCH);
      publish_diag(now);
    }
    update_led(now);

    if (hang_requested) {
      // Trava intencional: a tarefa segue viva, mas nunca mais alimenta o watchdog.
      ESP_LOGW(TAG, "hang: watchdog will reset in %lu s",
               static_cast<unsigned long>(WDT_TIMEOUT_S));
      for (;;) vTaskDelay(pdMS_TO_TICKS(1000));
    }
    watchdog_feed();  // só aqui: uma iteração completa é o "progresso verificado"
  }
}

}  // namespace

void gateway_start() {
  pinMode(PIN_STATUS_LED, OUTPUT);
  event_outbox_init();
  command_guard_init();
  codec_encode_status(DEVICE_ID, false, device_info_boot_id(), nullptr, nullptr, nullptr,
                      will_payload, sizeof(will_payload));
  net_init({on_connected, on_disconnected, event_outbox_on_ack, on_command}, will_payload);
  xTaskCreatePinnedToCore(gateway_task, "gateway", GATEWAY_TASK_STACK_BYTES, nullptr,
                          GATEWAY_TASK_PRIORITY, nullptr, ARDUINO_RUNNING_CORE);
}

GatewayStatus gateway_status() {
  return {net_is_connected(), device_info_boot_id(), seq, event_outbox_depth(), event_outbox_dropped(),
          net_reconnect_count()};
}

#ifdef DEBUG_SOURCE
void gateway_request_hang() { hang_requested = true; }
#endif
