// Configuração central do firmware: todos os pinos, tempos e tamanhos ficam aqui.
// Unidade sempre no nome (_MS, _S, _BYTES). Pinagem explicada em docs/hardware/ESP32_PINOUT.md.
#pragma once

#include <stddef.h>
#include <stdint.h>

#include "secrets.h"  // gerado por tools/dev_setup.py (fora do Git); modelo em secrets.example.h

// --- Identidade -----------------------------------------------------------------------------
#define FW_VERSION "0.1.0"

// --- Tópicos MQTT (contrato v1, seção 2) ---------------------------------------------------------
#define TOPIC_ROOT "perimeter/v1/" DEVICE_ID
#define TOPIC_EVENT TOPIC_ROOT "/event"
#define TOPIC_STATE TOPIC_ROOT "/state"
#define TOPIC_STATUS TOPIC_ROOT "/status"
#define TOPIC_DIAG TOPIC_ROOT "/diag"
#define TOPIC_CMD TOPIC_ROOT "/cmd"
#define TOPIC_CMD_RESULT TOPIC_ROOT "/cmd_result"

// --- Pinos ----------------------------------------------------------------------------------
constexpr uint8_t PIN_STATUS_LED = 2;
constexpr uint8_t PIN_BUTTONS[4] = {32, 33, 25, 26};  // zonas 1..4, botão para GND
// Interface com a Basys 3 (D-027, contracts/fpga/README.md). EN_RESET é ligação só de hardware.
constexpr uint8_t PIN_FPGA_UART_RX = 16;
constexpr uint8_t PIN_FPGA_UART_TX = 17;
constexpr uint8_t PIN_FPGA_HEARTBEAT = 4;   // saída: a ESP32 alterna; o FPGA supervisiona
constexpr uint8_t PIN_FPGA_DEGRADED = 34;   // entrada: MODO_DEGRADADO vindo do FPGA

// --- Tempos ---------------------------------------------------------------------------------
constexpr uint32_t BUTTON_SCAN_PERIOD_MS = 10;
constexpr uint32_t BUTTON_DEBOUNCE_MS = 30;
constexpr uint32_t GATEWAY_TICK_MS = 50;        // espera máxima por um retrato a cada iteração
constexpr uint32_t DIAG_PERIOD_MS = 30000;      // heartbeat de aplicação (backend: stale = 2,5x)
constexpr uint32_t BACKOFF_INITIAL_MS = 1000;   // Wi-Fi e MQTT: 1 s, 2 s, 4 s...
constexpr uint32_t BACKOFF_MAX_MS = 30000;
constexpr uint32_t WIFI_ATTEMPT_TIMEOUT_MS = 10000;  // tempo dado a cada tentativa de associação
constexpr uint16_t MQTT_KEEPALIVE_S = 15;
// Conectar ao broker bloqueia a tarefa gateway (API síncrona do WiFiClientSecure). Os padrões da
// biblioteca (30 s de TCP + 120 s de handshake) estourariam o watchdog com o broker fora do ar.
constexpr uint32_t TCP_CONNECT_TIMEOUT_S = 3;
constexpr uint32_t TLS_HANDSHAKE_TIMEOUT_S = 6;  // handshake medido na placa: ~2 a 4,5 s
// Maior bloqueio legítimo = TCP + TLS (9 s); o watchdog precisa de folga acima disso.
constexpr uint32_t WDT_TIMEOUT_S = 15;
static_assert(WDT_TIMEOUT_S > TCP_CONNECT_TIMEOUT_S + TLS_HANDSHAKE_TIMEOUT_S + 3,
              "o watchdog dispararia durante uma tentativa normal de conexão");
constexpr uint32_t CENTRAL_RESPONSE_TIMEOUT_MS = 3000;  // sem resposta da central: NO_RESPONSE
constexpr uint32_t LED_BLINK_PERIOD_MS = 500;   // piscando = sem conexão com o broker
constexpr uint32_t FPGA_UART_BAUD = 115200;
constexpr uint32_t FPGA_POLL_PERIOD_MS = 5;
constexpr uint32_t FPGA_HEARTBEAT_TOGGLE_MS = 250;   // o FPGA reinicia a ESP32 sem bordas por 2 s
constexpr uint32_t FPGA_LINK_TIMEOUT_MS = 3000;      // o FPGA manda STATE ao menos a cada 1 s
constexpr uint32_t FPGA_STATE_REQUEST_PERIOD_MS = 500;
constexpr uint32_t FPGA_DEGRADED_MISMATCH_MS = 1000;  // pino x quadro divergentes: só registra

// --- Tamanhos -------------------------------------------------------------------------------
constexpr uint8_t REPORT_QUEUE_LENGTH = 16;
constexpr uint8_t COMMAND_QUEUE_LENGTH = 4;   // gateway -> central e central -> gateway
constexpr uint8_t MAX_PENDING_COMMANDS = 4;   // aguardando resposta da central
constexpr uint32_t STATE_PAYLOAD_MAX_BYTES = 768;
constexpr uint32_t SMALL_PAYLOAD_MAX_BYTES = 384;  // status, diag, event
constexpr size_t OUTBOX_FLUSH_BATCH = 4;           // publicações da fila por iteração

// --- Tarefas (FreeRTOS) ------------------------------------------------------------------------
constexpr uint32_t GATEWAY_TASK_STACK_BYTES = 8192;  // TLS + JSON
constexpr uint8_t GATEWAY_TASK_PRIORITY = 3;
constexpr uint32_t DEBUG_TASK_STACK_BYTES = 4096;
constexpr uint8_t DEBUG_TASK_PRIORITY = 2;
constexpr uint32_t FPGA_TASK_STACK_BYTES = 4096;
constexpr uint8_t FPGA_TASK_PRIORITY = 2;

// --- Relógio --------------------------------------------------------------------------------
#define NTP_SERVER_1 "pool.ntp.org"
#define NTP_SERVER_2 "time.google.com"
constexpr int64_t CLOCK_VALID_AFTER_EPOCH_S = 1700000000;  // antes disso o relógio não sincronizou
