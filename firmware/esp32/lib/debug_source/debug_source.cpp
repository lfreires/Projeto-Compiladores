#ifdef DEBUG_SOURCE

#include "debug_source.h"

#include <Arduino.h>
#include <esp_log.h>
#include <stdlib.h>
#include <string.h>

#include "app_config.h"
#include "domain.h"
#include "event_source.h"
#include "gateway.h"
#include "watchdog.h"

[[maybe_unused]] static const char* TAG = "debug_source";

namespace {

constexpr size_t CONSOLE_LINE_MAX = 64;
constexpr TickType_t PUBLISH_WAIT = pdMS_TO_TICKS(100);

struct Button {
  uint8_t pin;
  int stable_level;
  int last_raw;
  uint32_t last_change_ms;
};

CentralReport report{};  // retrato atualmente "reportado"; pertence a esta tarefa
Button buttons[ZONE_COUNT];
char line[CONSOLE_LINE_MAX];
size_t line_length = 0;

// Retrato que a fila recusou (gateway ocupado). É reenviado na próxima iteração: como cada
// retrato é completo, basta reenviar o mais recente para o gateway não perder a mudança.
bool publish_pending = false;
char pending_reason[REASON_MAX_LEN];

// Como a central simulada responde a comandos (D-017). Padrão: aceitar.
enum class ReplyMode : uint8_t { Accept, Refuse, Silent };
ReplyMode reply_mode = ReplyMode::Accept;

// Flags coerentes com o estado, só para o retrato ficar legível no painel. Não é regra de MEF:
// a central real informará os próprios valores.
ZoneReport fixture_zone(ZoneState state) {
  const bool alarm =
      state == ZoneState::Confirma || state == ZoneState::AlNormal || state == ZoneState::AlDeg;
  const bool degraded = state == ZoneState::AlDeg || state == ZoneState::Isolada;
  return {state, alarm, degraded, false, SensorReading::Unknown, SensorReading::Unknown};
}

void set_all_zones(ZoneState state) {
  for (ZoneReport& zone : report.zones) zone = fixture_zone(state);
}

void publish(const char* reason) {
  SourceReport source{report, Origin::Debug, true, {}};
  strncpy(source.reason, reason, REASON_MAX_LEN - 1);
  publish_pending = !event_source_publish(source, PUBLISH_WAIT);
  if (publish_pending) {
    strncpy(pending_reason, source.reason, REASON_MAX_LEN);
    ESP_LOGW(TAG, "report refused by queue, will retry reason=%s", source.reason);
  }
}

void retry_pending_publish() {
  if (publish_pending) publish(pending_reason);
}

void print_status() {
  Serial.printf("central=%s degraded=%d\n", central_state_name(report.central), report.degraded);
  for (uint8_t i = 0; i < ZONE_COUNT; ++i) {
    Serial.printf("  zona %u: %s%s\n", i + 1, zone_state_name(report.zones[i].state),
                  report.zones[i].fault ? " (falha)" : "");
  }
  const GatewayStatus gw = gateway_status();
  Serial.printf("mqtt=%s boot_id=%lu seq=%lu outbox=%u dropped=%lu reconnects=%lu\n",
                gw.connected ? "conectado" : "desconectado",
                static_cast<unsigned long>(gw.boot_id), static_cast<unsigned long>(gw.last_seq),
                static_cast<unsigned>(gw.outbox_depth),
                static_cast<unsigned long>(gw.outbox_dropped),
                static_cast<unsigned long>(gw.mqtt_reconnects));
}

void print_help() {
  Serial.println(
      "Comandos (retratos prontos, origin=debug, test=true):\n"
      "  press <1-4>            zona -> AL_NORMAL (igual ao botao)\n"
      "  zone <1-4> <ESTADO>    ISOLADA|MONITORA|VIGIA|CONFIRMA|AL_NORMAL|AL_DEG\n"
      "  central <ESTADO>       DESARMADA|ARMADA|ATRASO|DISPARO\n"
      "  arm                    central ARMADA, zonas VIGIA\n"
      "  disarm                 central DESARMADA, zonas MONITORA\n"
      "  degraded on|off        sinal MODO_DEGRADADO\n"
      "Cenarios (FT-004):\n"
      "  fault <1-4> on|off     falha da zona (gera evento fault)\n"
      "  isolate <1-4> [off]    zona ISOLADA (ou volta ao repouso)\n"
      "  scenario simultaneous  zonas 1 e 2 em AL_NORMAL no mesmo retrato\n"
      "  scenario degraded <z>  zona em AL_DEG (alarme degradado)\n"
      "  recover                sem falhas nem isolamentos, zonas em repouso\n"
      "  reply accept|refuse|silent  resposta da central simulada aos comandos\n"
      "  hang                   trava a tarefa gateway (teste do watchdog)\n"
      "  status | help");
}

bool parse_reply_mode(const char* text, ReplyMode* mode) {
  if (strcmp(text, "accept") == 0) {
    *mode = ReplyMode::Accept;
  } else if (strcmp(text, "refuse") == 0) {
    *mode = ReplyMode::Refuse;
  } else if (strcmp(text, "silent") == 0) {
    *mode = ReplyMode::Silent;
  } else {
    return false;
  }
  return true;
}

bool parse_zone(const char* text, uint8_t* zone) {
  const long value = text ? strtol(text, nullptr, 10) : 0;
  if (value < 1 || value > ZONE_COUNT) return false;
  *zone = static_cast<uint8_t>(value);
  return true;
}

bool parse_on_off(const char* text, bool* value) {
  if (text == nullptr) return false;
  if (strcmp(text, "on") == 0) {
    *value = true;
  } else if (strcmp(text, "off") == 0) {
    *value = false;
  } else {
    return false;
  }
  return true;
}

// Estado de repouso de uma zona para o estado atual da central (desarmada → MONITORA).
ZoneState resting_state() {
  return report.central == CentralState::Desarmada ? ZoneState::Monitora : ZoneState::Vigia;
}

// MODO_DEGRADADO simulado: alguma zona isolada, degradada ou em falha (FT-004).
void refresh_degraded() {
  bool degraded = false;
  for (const ZoneReport& zone : report.zones) {
    degraded = degraded || zone.deg || zone.fault || zone.state == ZoneState::Isolada;
  }
  report.degraded = degraded;
}

// Troca o estado da zona mantendo a falha, que é independente do estado (sinal F_Z).
void set_zone_keeping_fault(uint8_t zone, ZoneState state) {
  const bool fault = report.zones[zone - 1].fault;
  report.zones[zone - 1] = fixture_zone(state);
  report.zones[zone - 1].fault = fault;
}

// Cenários da FT-004 (D-026). Devolve false se a linha não for um cenário válido.
bool run_scenario(const char* cmd, const char* arg1, const char* arg2) {
  uint8_t zone = 0;
  bool on = true;
  if (strcmp(cmd, "fault") == 0 && parse_zone(arg1, &zone) && parse_on_off(arg2, &on)) {
    report.zones[zone - 1].fault = on;
  } else if (strcmp(cmd, "isolate") == 0 && parse_zone(arg1, &zone) &&
             (arg2 == nullptr || parse_on_off(arg2, &on))) {
    set_zone_keeping_fault(zone, on ? ZoneState::Isolada : resting_state());
  } else if (strcmp(cmd, "scenario") == 0 && arg1 != nullptr &&
             strcmp(arg1, "simultaneous") == 0) {
    set_zone_keeping_fault(1, ZoneState::AlNormal);
    set_zone_keeping_fault(2, ZoneState::AlNormal);
  } else if (strcmp(cmd, "scenario") == 0 && arg1 != nullptr && strcmp(arg1, "degraded") == 0 &&
             parse_zone(arg2, &zone)) {
    set_zone_keeping_fault(zone, ZoneState::AlDeg);
  } else if (strcmp(cmd, "recover") == 0) {
    set_all_zones(resting_state());
  } else {
    return false;
  }
  refresh_degraded();
  publish("debug_scenario");
  return true;
}

// Executa uma linha do console. Comandos mudam o retrato e o publicam inteiro.
void execute(char* text) {
  char* save = nullptr;
  const char* cmd = strtok_r(text, " ", &save);
  const char* arg1 = strtok_r(nullptr, " ", &save);
  const char* arg2 = strtok_r(nullptr, " ", &save);
  if (cmd == nullptr) return;

  uint8_t zone = 0;
  ZoneState zone_state;
  CentralState central_state;

  if (strcmp(cmd, "press") == 0 && parse_zone(arg1, &zone)) {
    report.zones[zone - 1] = fixture_zone(ZoneState::AlNormal);
    publish("debug_console");
  } else if (strcmp(cmd, "zone") == 0 && parse_zone(arg1, &zone) && arg2 &&
             zone_state_parse(arg2, &zone_state)) {
    report.zones[zone - 1] = fixture_zone(zone_state);
    publish("debug_console");
  } else if (strcmp(cmd, "central") == 0 && arg1 && central_state_parse(arg1, &central_state)) {
    report.central = central_state;
    publish("debug_console");
  } else if (strcmp(cmd, "arm") == 0) {
    report.central = CentralState::Armada;
    set_all_zones(ZoneState::Vigia);
    publish("debug_console");
  } else if (strcmp(cmd, "disarm") == 0) {
    report.central = CentralState::Desarmada;
    set_all_zones(ZoneState::Monitora);
    publish("debug_console");
  } else if (strcmp(cmd, "degraded") == 0 && arg1 &&
             (strcmp(arg1, "on") == 0 || strcmp(arg1, "off") == 0)) {
    report.degraded = strcmp(arg1, "on") == 0;
    publish("debug_console");
  } else if (strcmp(cmd, "reply") == 0 && arg1 && parse_reply_mode(arg1, &reply_mode)) {
    Serial.printf("central respondera: %s\n", arg1);
  } else if (strcmp(cmd, "hang") == 0) {
    gateway_request_hang();
  } else if (run_scenario(cmd, arg1, arg2)) {
    // cenário já publicou o retrato
  } else if (strcmp(cmd, "status") == 0) {
    print_status();
  } else if (strcmp(cmd, "help") == 0) {
    print_help();
  } else {
    Serial.println("comando invalido (digite help)");
  }
}

void poll_console() {
  while (Serial.available() > 0) {
    const char c = static_cast<char>(Serial.read());
    if (c == '\r') continue;
    if (c == '\n') {
      line[line_length] = '\0';
      execute(line);
      line_length = 0;
    } else if (line_length < CONSOLE_LINE_MAX - 1) {
      line[line_length++] = c;
    }
  }
}

// Debounce: o nível precisa ficar estável por BUTTON_DEBOUNCE_MS para valer.
void poll_buttons(uint32_t now) {
  for (uint8_t i = 0; i < ZONE_COUNT; ++i) {
    Button& button = buttons[i];
    const int raw = digitalRead(button.pin);
    if (raw != button.last_raw) {
      button.last_raw = raw;
      button.last_change_ms = now;
    }
    if (raw != button.stable_level && now - button.last_change_ms >= BUTTON_DEBOUNCE_MS) {
      button.stable_level = raw;
      if (raw == LOW) {  // pressionado (pull-up: botão leva o pino ao GND)
        ESP_LOGI(TAG, "button zone=%u", i + 1);
        report.zones[i] = fixture_zone(ZoneState::AlNormal);
        publish("debug_button");
      }
    }
  }
}

// Resposta simulada a um comando repassado pelo gateway. Aceitar aplica o MESMO retrato pronto
// dos comandos arm/disarm do console; nenhuma regra de autorização da central é reproduzida.
void answer_command(const CommandRequest& request) {
  ESP_LOGI(TAG, "command %s cmd=%.8s", command_type_name(request.type), request.cmd_id);
  if (reply_mode == ReplyMode::Silent) return;  // o gateway responderá NO_RESPONSE no prazo

  CommandResult result{};
  strncpy(result.cmd_id, request.cmd_id, CMD_ID_LEN);
  if (reply_mode == ReplyMode::Accept) {
    const bool arm = request.type == CommandType::Arm;
    report.central = arm ? CentralState::Armada : CentralState::Desarmada;
    set_all_zones(arm ? ZoneState::Vigia : ZoneState::Monitora);
    publish("debug_command");  // o novo retrato segue antes do resultado
    result.outcome = CommandOutcome::Confirmed;
  } else {
    result.outcome = CommandOutcome::Refused;
    strncpy(result.reason, "debug_refused", REASON_MAX_LEN - 1);
  }
  result.has_central_state = true;
  result.central = report.central;
  if (!event_source_publish_result(result, PUBLISH_WAIT)) {
    ESP_LOGW(TAG, "result refused by queue cmd=%.8s", request.cmd_id);
  }
}

void poll_commands() {
  CommandRequest request;
  while (event_source_receive_command(&request, 0)) answer_command(request);
}

void debug_task(void*) {
  watchdog_subscribe_current_task();
  for (;;) {
    poll_buttons(millis());
    poll_console();
    retry_pending_publish();
    poll_commands();
    watchdog_feed();
    vTaskDelay(pdMS_TO_TICKS(BUTTON_SCAN_PERIOD_MS));
  }
}

}  // namespace

void debug_source_start() {
  for (uint8_t i = 0; i < ZONE_COUNT; ++i) {
    pinMode(PIN_BUTTONS[i], INPUT_PULLUP);
    buttons[i] = {PIN_BUTTONS[i], HIGH, HIGH, 0};
  }
  // Retrato inicial: central armada vigiando as quatro zonas.
  report.central = CentralState::Armada;
  report.degraded = false;
  set_all_zones(ZoneState::Vigia);
  publish("debug_boot");

  xTaskCreatePinnedToCore(debug_task, "debug_source", DEBUG_TASK_STACK_BYTES, nullptr,
                          DEBUG_TASK_PRIORITY, nullptr, ARDUINO_RUNNING_CORE);
  ESP_LOGI(TAG, "started (digite help no monitor serial)");
}

#endif  // DEBUG_SOURCE
