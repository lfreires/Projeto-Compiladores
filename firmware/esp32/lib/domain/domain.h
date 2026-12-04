// Tipos de domínio compartilhados por todos os módulos do gateway.
//
// Representam o que a central (Basys 3) reporta. O gateway nunca calcula esses valores:
// apenas os transporta (regra R1). Os nomes textuais seguem o contrato MQTT v1, seção 4.
// Módulo puro: sem Arduino nem FreeRTOS, testável no PC.
#pragma once

#include <stdint.h>

constexpr uint8_t ZONE_COUNT = 4;
constexpr uint8_t REASON_MAX_LEN = 24;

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

const char* zone_state_name(ZoneState state);
const char* central_state_name(CentralState state);
const char* origin_name(Origin origin);

// Conversão de texto (ex.: console serial). Devolvem false se o nome não existe.
bool zone_state_parse(const char* name, ZoneState* out);
bool central_state_parse(const char* name, CentralState* out);

bool zone_report_equal(const ZoneReport& a, const ZoneReport& b);
bool central_report_equal(const CentralReport& a, const CentralReport& b);
