#include "gateway.h"

#include <Arduino.h>
#include <esp_log.h>

#include "app_config.h"
#include "codec.h"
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
  codec_encode_status(DEVICE_ID, false, device_info_boot_id(), nullptr, nullptr, nullptr,
                      will_payload, sizeof(will_payload));
  net_init({on_connected, on_disconnected, event_outbox_on_ack}, will_payload);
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
