// Tipos de domínio compartilhados por todos os módulos do gateway.
//
// Representam o que a central (Basys 3) reporta. O gateway nunca calcula esses valores:
// apenas os transporta (regra R1). Os nomes textuais seguem o contrato MQTT v1, seção 4.
// Módulo puro: sem Arduino nem FreeRTOS, testável no PC.
#pragma once

#include <stdint.h>

constexpr uint8_t ZONE_COUNT = 4;
constexpr uint8_t REASON_MAX_LEN = 24;
constexpr uint8_t CMD_ID_LEN = 36;  // UUID textual: 8-4-4-4-12

enum class ZoneState : uint8_t { Isolada, Monitora, Vigia, Confirma, AlNormal, AlDeg };
enum class CentralState : uint8_t { Desarmada, Armada, Atraso, Disparo };
enum class Origin : uint8_t { Debug, Fpga };

// Leitura qualificada de um sensor, quando a central a disponibiliza.
enum class SensorReading : int8_t { Unknown = -1, Inactive = 0, Active = 1 };

struct ZoneReport {
  ZoneState state;
  bool al;
  bool deg;
  bool fault;
  SensorReading sensor_a;
  SensorReading sensor_b;
};

// Retrato completo da central: a unidade de informação trocada entre origem e gateway.
struct CentralReport {
  CentralState central;
  bool degraded;  // sinal MODO_DEGRADADO
  ZoneReport zones[ZONE_COUNT];
};

// O que uma origem (Debug ou FPGA) entrega ao gateway.
struct SourceReport {
  CentralReport report;
  Origin origin;
  bool test;
  char reason[REASON_MAX_LEN];  // ex.: "debug_button"
};

// --- Comandos (FT-002) ------------------------------------------------------------------------
enum class CommandType : uint8_t { Arm, Disarm };
enum class CommandStage : uint8_t { Received, Completed };  // transporte x execução
enum class CommandOutcome : uint8_t {
  Forwarded, Expired, Duplicate, Invalid,  // estágio Received (decisão do gateway)
  Confirmed, Refused, NoResponse,          // estágio Completed (decisão da central)
};

// Comando já decodificado do MQTT, antes da validação do gateway.
struct DecodedCommand {
  char cmd_id[CMD_ID_LEN + 1];
  CommandType type;
  int64_t expires_at_ms;  // epoch UTC em milissegundos
};

// Pedido repassado pelo gateway à central (origem de eventos).
struct CommandRequest {
  char cmd_id[CMD_ID_LEN + 1];
  CommandType type;
};

// Resposta da central (ou do próprio gateway) a um comando.
struct CommandResult {
  char cmd_id[CMD_ID_LEN + 1];
  CommandOutcome outcome;
  bool has_central_state;
  CentralState central;
  char reason[REASON_MAX_LEN];
};

const char* command_type_name(CommandType type);
bool command_type_parse(const char* name, CommandType* out);
const char* command_outcome_name(CommandOutcome outcome);
CommandStage command_outcome_stage(CommandOutcome outcome);
const char* command_stage_name(CommandStage stage);

const char* zone_state_name(ZoneState state);
const char* central_state_name(CentralState state);
const char* origin_name(Origin origin);

// Conversão de texto (ex.: console serial). Devolvem false se o nome não existe.
bool zone_state_parse(const char* name, ZoneState* out);
bool central_state_parse(const char* name, CentralState* out);

bool zone_report_equal(const ZoneReport& a, const ZoneReport& b);
bool central_report_equal(const CentralReport& a, const CentralReport& b);
