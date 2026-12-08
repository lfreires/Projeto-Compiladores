#ifndef DEBUG_SOURCE

#include "fpga_source.h"

#include <Arduino.h>
#include <esp_log.h>
#include <string.h>

#include "app_config.h"
#include "domain.h"
#include "event_source.h"
#include "fpga_link.h"
#include "watchdog.h"

[[maybe_unused]] static const char* TAG = "fpga_source";

namespace {

constexpr TickType_t PUBLISH_WAIT = pdMS_TO_TICKS(100);

HardwareSerial& uart = Serial2;
FpgaParser parser;
FpgaCommandTable commands;

FpgaState last_state{};
bool have_state = false;     // já houve um retrato desde o boot (invariante 5 do contrato)
bool publish_pending = false;  // fila do gateway recusou o último retrato: reenviar
bool link_up = false;
uint32_t last_frame_ms = 0;
uint32_t last_request_ms = 0;
uint32_t last_toggle_ms = 0;
bool heartbeat_level = false;
uint32_t degraded_mismatch_since = 0;
bool degraded_mismatch_logged = false;

bool zones_equal(const ZoneReport& a, const ZoneReport& b) {
  return a.state == b.state && a.al == b.al && a.deg == b.deg && a.fault == b.fault &&
         a.sensor_a == b.sensor_a && a.sensor_b == b.sensor_b;
}

bool states_equal(const FpgaState& a, const FpgaState& b) {
  if (a.report.central != b.report.central || a.report.degraded != b.report.degraded ||
      a.test != b.test) {
    return false;
  }
  for (uint8_t i = 0; i < ZONE_COUNT; ++i) {
    if (!zones_equal(a.report.zones[i], b.report.zones[i])) return false;
  }
  return true;
}

void send(const uint8_t* bytes, size_t length) {
  if (length > 0) uart.write(bytes, length);
}

void publish_last_state() {
  SourceReport source{last_state.report, Origin::Fpga, last_state.test, {}};
  strncpy(source.reason, "fpga_state", REASON_MAX_LEN - 1);
  publish_pending = !event_source_publish(source, PUBLISH_WAIT);
  if (publish_pending) ESP_LOGW(TAG, "report refused by queue, will retry");
}

// O FPGA repete o retrato a cada 1 s: só retratos diferentes seguem para o gateway.
void handle_state(const FpgaFrame& frame) {
  FpgaState state;
  if (!fpga_decode_state(frame, &state)) {
    ESP_LOGW(TAG, "invalid STATE payload");
    return;
  }
  const bool changed = !have_state || !states_equal(state, last_state);
  last_state = state;
  if (!have_state) ESP_LOGI(TAG, "first STATE received seq=%u", state.seq);
  have_state = true;
  if (changed) publish_last_state();
}

void handle_result(const FpgaFrame& frame) {
  FpgaResult decoded;
  if (!fpga_decode_result(frame, &decoded)) {
    ESP_LOGW(TAG, "invalid CMD_RESULT payload");
    return;
  }
  CommandResult result{};
  if (!fpga_commands_finish(&commands, decoded.tag, result.cmd_id)) {
    return;  // resultado repetido ou de etiqueta já abandonada
  }
  result.outcome = decoded.outcome;
  result.has_central_state = true;
  result.central = decoded.central;
  strncpy(result.reason, decoded.reason, REASON_MAX_LEN - 1);
  if (!event_source_publish_result(result, PUBLISH_WAIT)) {
    ESP_LOGW(TAG, "result refused by queue cmd=%.8s", result.cmd_id);
  }
}

void handle_frame(const FpgaFrame& frame, uint32_t now) {
  last_frame_ms = now;
  if (!link_up) ESP_LOGI(TAG, "link up");
  link_up = true;
  uint8_t tag = 0;
  switch (static_cast<FpgaFrameType>(frame.type)) {
    case FpgaFrameType::State:
      handle_state(frame);
      break;
    case FpgaFrameType::CmdAck:
      if (fpga_decode_ack(frame, &tag)) fpga_commands_ack(&commands, tag);
      break;
    case FpgaFrameType::CmdResult:
      handle_result(frame);
      break;
    default:
      ESP_LOGW(TAG, "unexpected frame type 0x%02x", frame.type);
      break;
  }
}

void read_uart(uint32_t now) {
  while (uart.available() > 0) {
    if (fpga_parser_push(&parser, static_cast<uint8_t>(uart.read()))) {
      handle_frame(parser.frame, now);
    }
  }
}

void poll_commands(uint32_t now) {
  CommandRequest request;
  while (event_source_receive_command(&request, 0)) {
    // Sem etiqueta livre, o gateway responde NO_RESPONSE pelo próprio prazo.
    if (fpga_commands_start(&commands, request) == nullptr) {
      ESP_LOGW(TAG, "command table full cmd=%.8s", request.cmd_id);
    }
  }
  uint8_t frame[FPGA_MAX_FRAME_BYTES];
  const FpgaPending* due = nullptr;
  while ((due = fpga_commands_due(&commands, now)) != nullptr) {
    send(frame, fpga_encode_command(due->tag, due->type, frame, sizeof(frame)));
    ESP_LOGI(TAG, "command %s tag=%u try=%u", command_type_name(due->type), due->tag, due->tries);
  }
}

// Sem retrato ainda (boot) ou com o enlace parado, pede o retrato completo periodicamente.
// O último retrato conhecido não é alterado: a ESP32 nunca deduz estado.
void supervise_link(uint32_t now) {
  if (link_up && now - last_frame_ms >= FPGA_LINK_TIMEOUT_MS) {
    link_up = false;
    ESP_LOGW(TAG, "link down (no frame for %lu ms)", static_cast<unsigned long>(now - last_frame_ms));
  }
  if ((have_state && link_up) || now - last_request_ms < FPGA_STATE_REQUEST_PERIOD_MS) return;
  last_request_ms = now;
  uint8_t frame[FPGA_MAX_FRAME_BYTES];
  send(frame, fpga_encode_state_request(frame, sizeof(frame)));
}

void toggle_heartbeat(uint32_t now) {
  if (now - last_toggle_ms < FPGA_HEARTBEAT_TOGGLE_MS) return;
  last_toggle_ms = now;
  heartbeat_level = !heartbeat_level;
  digitalWrite(PIN_FPGA_HEARTBEAT, heartbeat_level ? HIGH : LOW);
}

// O pino MODO_DEGRADADO é um canal independente do protocolo; divergência só é registrada.
void check_degraded_pin(uint32_t now) {
  const bool pin = digitalRead(PIN_FPGA_DEGRADED) == HIGH;
  if (!have_state || pin == last_state.report.degraded) {
    degraded_mismatch_since = 0;
    degraded_mismatch_logged = false;
    return;
  }
  if (degraded_mismatch_since == 0) degraded_mismatch_since = now;
  if (!degraded_mismatch_logged && now - degraded_mismatch_since >= FPGA_DEGRADED_MISMATCH_MS) {
    ESP_LOGW(TAG, "MODO_DEGRADADO pin=%d differs from STATE=%d", pin,
             last_state.report.degraded);
    degraded_mismatch_logged = true;
  }
}

void fpga_task(void*) {
  watchdog_subscribe_current_task();
  for (;;) {
    const uint32_t now = millis();
    read_uart(now);
    if (publish_pending) publish_last_state();
    poll_commands(now);
    supervise_link(now);
    toggle_heartbeat(now);
    check_degraded_pin(now);
    watchdog_feed();
    vTaskDelay(pdMS_TO_TICKS(FPGA_POLL_PERIOD_MS));
  }
}

}  // namespace

void fpga_source_start() {
  pinMode(PIN_FPGA_HEARTBEAT, OUTPUT);
  pinMode(PIN_FPGA_DEGRADED, INPUT);  // GPIO 34: só entrada, sem pull-up; o FPGA dirige o nível
  uart.begin(FPGA_UART_BAUD, SERIAL_8N1, PIN_FPGA_UART_RX, PIN_FPGA_UART_TX);
  fpga_parser_reset(&parser);
  fpga_commands_init(&commands);
  xTaskCreatePinnedToCore(fpga_task, "fpga_source", FPGA_TASK_STACK_BYTES, nullptr,
                          FPGA_TASK_PRIORITY, nullptr, ARDUINO_RUNNING_CORE);
  ESP_LOGI(TAG, "started uart=%lu rx=%u tx=%u", static_cast<unsigned long>(FPGA_UART_BAUD),
           PIN_FPGA_UART_RX, PIN_FPGA_UART_TX);
}

#endif  // DEBUG_SOURCE
