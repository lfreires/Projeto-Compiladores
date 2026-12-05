// Protocolo UART entre a Basys 3 e a ESP32 (contracts/fpga/README.md, D-027, FT-009).
//
// Quadro: SYNC(0xA5) TIPO TAMANHO DADOS... CRC-8/SMBUS(TIPO..DADOS). O FPGA manda o retrato
// completo (STATE) a cada mudança e a cada 1 s; a ESP32 manda comandos com uma etiqueta de 1 byte,
// que o FPGA confirma (CMD_ACK) e depois responde (CMD_RESULT). O gateway nunca interpreta o
// retrato (regra R1): aqui só se traduz bits para os tipos de domínio.
// Módulo puro: sem Arduino nem FreeRTOS, testável no PC.
#pragma once

#include <stddef.h>
#include <stdint.h>

#include "domain.h"

constexpr uint8_t FPGA_SYNC = 0xA5;
constexpr uint8_t FPGA_MAX_PAYLOAD = 16;
constexpr size_t FPGA_MAX_FRAME_BYTES = 4 + FPGA_MAX_PAYLOAD;  // sync, tipo, tamanho, crc
constexpr uint8_t FPGA_PROTOCOL_VERSION = 1;
constexpr uint8_t FPGA_STATE_PAYLOAD_BYTES = 9;

enum class FpgaFrameType : uint8_t {
  State = 0x01,      // FPGA → ESP: retrato completo
  CmdAck = 0x02,     // FPGA → ESP: comando recebido (etiqueta)
  CmdResult = 0x03,  // FPGA → ESP: resultado do comando
  Command = 0x81,    // ESP → FPGA: armar/desarmar
  StateRequest = 0x82,  // ESP → FPGA: pedido de retrato (após boot ou perda do enlace)
};

struct FpgaFrame {
  uint8_t type;
  uint8_t length;
  uint8_t payload[FPGA_MAX_PAYLOAD];
};

// --- Recepção byte a byte ---------------------------------------------------------------------
// Depois de um quadro inválido, volta a procurar SYNC no byte seguinte; o retrato periódico e a
// retransmissão de comandos cobrem a perda.
struct FpgaParser {
  uint8_t step;  // 0 = procurando SYNC; 1 = tipo; 2 = tamanho; 3 = dados; 4 = CRC
  uint8_t received;
  FpgaFrame frame;
  uint32_t crc_errors;
  uint32_t length_errors;
};

void fpga_parser_reset(FpgaParser* parser);
// Devolve true quando `parser->frame` acabou de receber um quadro íntegro.
bool fpga_parser_push(FpgaParser* parser, uint8_t byte);

// --- Montagem de quadros ----------------------------------------------------------------------
uint8_t fpga_crc8(const uint8_t* data, size_t length);
// Devolve o tamanho escrito em `out`, ou 0 se não couber.
size_t fpga_encode_frame(FpgaFrameType type, const uint8_t* payload, uint8_t length, uint8_t* out,
                         size_t capacity);
size_t fpga_encode_command(uint8_t tag, CommandType type, uint8_t* out, size_t capacity);
size_t fpga_encode_state_request(uint8_t* out, size_t capacity);

// --- Leitura dos quadros do FPGA ---------------------------------------------------------------
struct FpgaState {
  CentralReport report;
  bool test;    // modo de teste/injeção de falha ativo na central
  uint8_t seq;  // contador de quadros do FPGA (informativo)
};

struct FpgaResult {
  uint8_t tag;
  CommandOutcome outcome;  // Confirmed ou Refused
  CentralState central;    // estado efetivo depois do comando
  const char* reason;      // texto do contrato MQTT, ou "" sem motivo
};

// Falso se a versão, o tamanho ou algum código estiver fora do protocolo.
bool fpga_decode_state(const FpgaFrame& frame, FpgaState* out);
bool fpga_decode_ack(const FpgaFrame& frame, uint8_t* tag);
bool fpga_decode_result(const FpgaFrame& frame, FpgaResult* out);

// --- Comandos pendentes: etiqueta, confirmação e retransmissão -----------------------------------
constexpr uint8_t FPGA_PENDING_COMMANDS = 4;
constexpr uint8_t FPGA_COMMAND_TRIES = 3;
constexpr uint32_t FPGA_ACK_TIMEOUT_MS = 200;  // 3 tentativas cabem nos 3 s de resposta da central

struct FpgaPending {
  bool used;
  bool acked;
  uint8_t tag;
  uint8_t tries;
  uint32_t sent_ms;
  CommandType type;
  char cmd_id[CMD_ID_LEN + 1];
};

struct FpgaCommandTable {
  FpgaPending slots[FPGA_PENDING_COMMANDS];
  uint8_t last_tag;  // etiquetas 1..255 em rodízio; 0 não é usada
};

void fpga_commands_init(FpgaCommandTable* table);
// Reserva uma etiqueta para o comando; nullptr se a tabela estiver cheia.
const FpgaPending* fpga_commands_start(FpgaCommandTable* table, const CommandRequest& request);
// Próximo comando a (re)enviar agora, já contando a tentativa; nullptr se nenhum.
// Sem confirmação após FPGA_COMMAND_TRIES envios, o comando é abandonado (o gateway responde
// NO_RESPONSE pelo próprio prazo).
const FpgaPending* fpga_commands_due(FpgaCommandTable* table, uint32_t now_ms);
void fpga_commands_ack(FpgaCommandTable* table, uint8_t tag);
// Libera a etiqueta e devolve o cmd_id correspondente; false se a etiqueta não está pendente.
bool fpga_commands_finish(FpgaCommandTable* table, uint8_t tag, char cmd_id[CMD_ID_LEN + 1]);
